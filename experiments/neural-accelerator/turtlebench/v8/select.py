"""Choose solely from independent simulated development, then freeze the winner."""
import argparse
from collections import Counter
import json

import numpy as np
import torch

from ..v7.common import legacy, steps
from ..world import ACTIONS, World, compact
from .corpus import CACHE, DATA, HERE, digest, read, rows
from .net import language
from .policy import Policy
from .spatial import commit_state
from .train import CHOICE, MOTOR, PARENT, SEEDS, WIDTHS, checkpoint, setup, sources


def stats(hits):
    return dict(n=len(hits),passed=int(sum(hits)))


def run(model,goal,f,initial,teacher,oracle=None):
    w=World(f)
    seen=set()
    for i in range(f["budget"]):
        obs=w.observe()
        key=compact(obs)
        if key in seen:return False
        seen.add(key)
        if oracle is None:
            scores=model.logits([(goal,obs)])
        else:
            state=commit_state(oracle,initial,obs)
            scores=model.motor(torch.from_numpy(state)[None])
        if not steps(w,ACTIONS[int(scores.argmax())]):return False
        if w.stopped:
            return w.state()==teacher.state() and Counter(w.edits)==Counter(teacher.edits)
    return False


def check_model(width,seed):
    path=checkpoint(width,seed)
    report=read(path.with_suffix(".json"))
    assert report["sha256"]==digest(path)
    assert report["source"]==sources()
    assert report["cache"]==digest(CACHE/"training.npz")
    return report


@torch.inference_mode()
def evaluate(width,seed):
    report=check_model(width,seed)
    model=Policy(checkpoint(width,seed))
    goals=[c["goal"] for _,_,c,_ in legacy("dev")]
    general=[]
    for i in range(0,len(goals),64):
        parts=model.choice.parse(language(goals[i:i+64]))
        prob=parts["route"].softmax(1)
        general.extend(((prob.argmax(1)==0)|((prob.argmax(1)==1)&(prob[:,1]<.97))).tolist())
    metrics={k:[] for k in ("direct","conditional","paired","choice","execution","branch",
                            "alternatives","simple","mixed","conditional_route","direct_route")}
    metrics["general"]=general
    for group in rows("dev"):
        stage=group["stage"]
        for choice in group["choices"]:
            pair=[]
            for i,f in enumerate(group["worlds"]):
                goal=choice["goal"]
                teacher=World(f)
                initial=teacher.observe()
                for a in choice["plans"][i]:
                    assert teacher.step(a)
                model.reset()
                selected=model.commit(goal,initial)
                ok=run(model,goal,f,initial,teacher)
                if stage==0:
                    metrics["direct"].append(ok)
                    metrics["direct_route"].append(model.details["route"]=="direct")
                else:
                    from .spatial import JOBS
                    target=i^choice["inverted"]
                    job=choice["options"][target]
                    metrics["conditional"].append(ok)
                    metrics["simple" if stage==1 else "mixed"].append(ok)
                    metrics["choice"].append(selected==job)
                    metrics["branch"].append(model.details["branch"]==target)
                    metrics["alternatives"].append(model.details["alternatives"]==[
                        JOBS[j] for j in choice["options"]])
                    metrics["conditional_route"].append(model.details["route"]=="conditional")
                    metrics["execution"].append(run(model,goal,f,initial,teacher,oracle=job))
                    pair.append(ok)
            if stage:
                metrics["paired"].append(all(pair))
    report["development"]={key:stats(v) for key,v in metrics.items()}
    report["screen_code"]=digest(HERE/"select.py")
    report["policy_code"]=digest(HERE/"policy.py")
    dest=CACHE/f"dev-{width}-{seed}.json"
    dest.write_text(json.dumps(report,sort_keys=True)+"\n")
    print(width,seed,{k:v["passed"] for k,v in report["development"].items()},flush=True)


def freeze(check):
    rows=[]
    for width in WIDTHS:
        for seed in SEEDS:
            original=check_model(width,seed)
            r=read(CACHE/f"dev-{width}-{seed}.json")
            assert all(r[k]==v for k,v in original.items())
            assert r["screen_code"]==digest(HERE/"select.py")
            assert r["policy_code"]==digest(HERE/"policy.py")
            def rate(k):
                entry=r["development"][k]
                return entry["passed"]/entry["n"]
            r["score"]=sum(map(rate,("direct","paired","general")))/3
            r["retention"]=rate("general")
            rows.append(r)
    eligible=[r for r in rows if r["retention"]>=.98]
    best=max(eligible or rows,key=lambda r:(1 if eligible else r["retention"],r["score"],
                                            -r["parameters"],-r["seed"]))
    width,seed=best["width"],best["seed"]
    data=read(DATA/"manifest.json")
    for name,expected in data["files"].items():
        assert digest(DATA/name)==expected
    assert data["new_seal"]==digest(HERE/"sealed/manifest.json")
    assert digest(HERE.parent/"v6/policy.npz")==PARENT
    meta=dict(parent=PARENT,selected_width=width,selected_seed=seed,checkpoint_sha256=best["sha256"],
              trainable=best["parameters"],checkpoint_bytes=best["bytes"],data=data,
              qualified=len(eligible),screen=rows,controller_updates=MOTOR,decision_updates=CHOICE,
              widths=WIDTHS,seeds=SEEDS,protocol=digest(HERE/"PROTOCOL.md"))
    for path,blob in (("policy.npz",checkpoint(width,seed).read_bytes()),
                      ("training.json",(json.dumps(meta,sort_keys=True,indent=2)+"\n").encode())):
        output=HERE/path
        if check or output.exists():
            assert output.read_bytes()==blob,path
        else:
            output.write_bytes(blob)
    print("FROZEN",width,seed,best["sha256"],"qualifying",len(eligible),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["screen","freeze","check"])
    p.add_argument("width",nargs="?",type=int,choices=WIDTHS)
    p.add_argument("seed",nargs="?",type=int,choices=SEEDS)
    args=p.parse_args()
    setup()
    if args.mode=="screen":
        evaluate(args.width,args.seed)
    else:
        freeze(args.mode=="check")
