"""Post-freeze counterfactuals on real opening scans. No new actions or training."""
from collections import Counter, defaultdict
import json
import sys

import torch

from ..v8.spatial import JOBS
from ..v9.slots import words, windows
from ..v10.spatial import bind, evaluate
from ..v10.policy import Policy as Parent
from .binding import scoped
from .jobs import HERE, CHALLENGER, PROFILES, frozen, read
from .policy import Policy


def programs(model,goal):
    """Change one component at a time. Never change the candidate or motor."""
    tokens=words(goal)
    batch=windows(model.lex,tokens)
    tags=[model.labels[i] if w!=1 else "_" for i,w in zip(
        model.tagger(batch).argmax(1).tolist(),batch[:,2].tolist(),strict=True)]
    normalized=scoped(tags,tokens)
    # Isolate the spatial and action argument repairs from the truth cue repairs.
    no_scope=[u if u.startswith(("s.","d.")) or t.startswith(("s.","d.")) else t
              for u,t in zip(tags,normalized,strict=True)]
    variants={
        "full":bind(normalized,tokens,model.bound_slot),
        "without_scope_repair":bind(no_scope,tokens,model.bound_slot),
        "without_role_repair":bind(tags,tokens,model.bound_slot),
        "old_slot_head":bind(normalized,tokens,model.slot),
    }
    assert variants["full"]==model.program11(goal)
    return variants


def choice(model,p,goal,obs):
    if p:
        truth,*_=evaluate(p,obs)
        return JOBS[p["true_job" if truth else "false_job"]]
    model.reset()
    Parent.commit(model,goal,obs)
    return model.details["job"]


def assess(rows,model):
    caches={}
    trials=defaultdict(list)
    for row in rows:
        goal=row["fixture"]["goal"]
        if goal not in caches:
            caches[goal]=programs(model,goal)
        first=row["trace"][0]
        obs=first["obs"]
        expected=JOBS[row["job"]]
        for name,p in caches[goal].items():
            job=choice(model,p,goal,obs)
            if name=="full":
                assert job==first["routing"]["job"]
                assert (p is not None)==(first["routing"]["method"]=="bound")
            trials[name].append(dict(id=row["id"],job=job,correct=job==expected,primary=p is not None))
    assert len(caches)==128 and len(rows)==256
    result={}
    for name,items in trials.items():
        quads=defaultdict(list)
        for e,row in zip(items,rows,strict=True):
            quads[row["pair"],row["assignment"]].append(e["correct"])
        assert len(quads)==64 and all(len(g)==4 for g in quads.values())
        result[name]=dict(correct=sum(x["correct"] for x in items),
                          complete=sum(map(all,quads.values())),
                          native=sum(x["primary"] for x in items),
                          changes=[dict(id=x["id"],full=y["job"],variant=x["job"])
                                   for x,y in zip(items,trials["full"],strict=True) if x["job"]!=y["job"]])
    return result


@torch.inference_mode()
def run():
    torch.set_num_threads(1)
    frozen()
    out={}
    for name in ("v11",CHALLENGER):
        model=Policy(weights=HERE.parent/PROFILES[name])
        for suite in ("grammar","spatial"):
            path=HERE/"results/v11live"/suite/name/"combined.json"
            report=assess(read(path)["cases"],model)
            out.setdefault(suite,{})[name]=report
            print(suite,name,{k:(v["correct"],v["complete"]) for k,v in report.items()})
    return dict(unit="Correct opening job only, without executing new commands. Four per assignment.",
                suites=out)


if __name__=="__main__":
    target=HERE/"components.json"
    data=run()
    if "--check" in sys.argv:
        assert read(target)==data
    else:
        with target.open("x") as stream:
            stream.write(json.dumps(data,indent=2,sort_keys=True)+"\n")
