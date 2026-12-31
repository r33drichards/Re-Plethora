"""Post-freeze interventions using the recorded opening observation only."""
from collections import defaultdict,Counter
import json
import sys
import torch

from ..v8.spatial import JOBS
from ..v9.slots import words
from ..v10.spatial import evaluate
from ..v11.policy import Policy as V14
from .frame import compile_frame
from .policy import Policy
from .jobs import HERE, PROFILES, CHALLENGER, frozen, read

FOLDER=HERE/"results/v17live"


def programs(model,text):
    tokens=words(text)
    tags,regions=model.annotate(tokens)
    variants=dict(
        full=compile_frame(tags,tokens,regions,model.slot17),
        without_mask=compile_frame(tags,tokens,regions,model.slot17,use_boundaries=False),
        old_slot=compile_frame(tags,tokens,regions,model.bound_slot))
    if variants["full"]:
        # A control that forces the first-mentioned command into the positive branch.
        program=variants["full"]
        a,b=map(JOBS.index,program["text_order"])
        variants["surface_order"]=dict(program,true_job=a,false_job=b)
    else:
        variants["surface_order"]=None
    return variants


def summarize(items):
    groups=defaultdict(list)
    for row in items:
        groups[row["pair"],row["assignment"]].append(row)
    assert len(groups)==64 and all(len(g)==4 for g in groups.values())
    return dict(correct=sum(r["correct"] for r in items),
                complete=sum(all(r["correct"] for r in g) for g in groups.values()),
                native=sum(r["native"] for r in items),
                gained=sum(r["correct"] and not r["baseline"] for r in items),
                lost=sum(not r["correct"] and r["baseline"] for r in items),
                changes=[r for r in items if r["choice"]!=r["full"]])


def intervention(rows,model):
    cache={}
    groups=defaultdict(list)
    for r in rows:
        text=r["fixture"]["goal"]
        first=r["trace"][0]
        actual=first["routing"]
        obs=first["obs"]
        target=JOBS[r["job"]]
        if text not in cache:
            cache[text]=programs(model,text)
        parent=None
        for name,p in cache[text].items():
            if p:
                truth,*_=evaluate(p,obs)
                choice=JOBS[p["true_job" if truth else "false_job"]]
            else:
                if parent is None:
                    model.reset()
                    V14.commit(model,text,obs)
                    parent=model.details
                choice=parent["job"]
            if name=="full":
                assert choice==actual["job"] and bool(p)==(actual["method"]=="framed")
                if p:
                    assert p==actual["program"]
            groups[name].append(dict(id=r["id"],pair=r["pair"],assignment=r["assignment"],choice=choice,
                                     target=target,full=actual["job"],native=bool(p),
                                     baseline=actual["job"]==target,correct=choice==target))
    assert len(cache)==128
    return {name:summarize(rows) for name,rows in groups.items()}


def contrast(rows):
    """Two required goals, the two word orders, and both displays must all pass."""
    groups=defaultdict(list)
    for r in rows:
        groups[r["pair"]].append(r)
    assert len(groups)==32 and all(len(block)==8 for block in groups.values())
    result={}
    for binding in ("inverse","disjoint"):
        blocks=[block for block in groups.values() if block[0]["binding"]==binding]
        assert len(blocks)==16
        scenes=defaultdict(list)
        for block in blocks:
            for row in block:
                scenes[row["site"],row["order"]].append(row)
        assert len(scenes)==64
        distinct=both=0
        for a,b in scenes.values():
            assert a["job"]!=b["job"] and a["assignment"]!=b["assignment"]
            distinct+=a["trace"][0]["routing"]["job"]!=b["trace"][0]["routing"]["job"]
            both+=a["success"] and b["success"]
        result[binding]=dict(distinct=distinct,both=both,scene_orders=64,pairs=16,
            all_eight=sum(all(row["success"] for row in block) for block in blocks))
    return result


@torch.inference_mode()
def run():
    torch.set_num_threads(1)
    frozen()
    output={}
    for name in PROFILES:
        model=None if name=="v14" else Policy(weights=HERE.parent/PROFILES[name])
        for suite in ("boundary","grammar","order","spatial"):
            rows=read(FOLDER/suite/name/"combined.json")["cases"]
            result=dict(live=contrast(rows))
            if model:
                result["jobs"]=intervention(rows,model)
                print(suite,name,{k:(x["correct"],x["complete"]) for k,x in result["jobs"].items()},flush=True)
            output.setdefault(suite,{})[name]=result
    return dict(suites=output,unit="Live means verified game outcomes. Jobs are offline opening choices only.")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    target=HERE/"components.json"
    report=run()
    if "--check" in sys.argv:
        assert read(target)==report
    else:
        with target.open("x") as out:
            out.write(json.dumps(report,sort_keys=True,indent=2)+"\n")
