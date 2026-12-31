"""Audit a one-token span error after the live trials. Never issue commands."""
import json
import sys

import torch

from ...unified_port.check import bare
from ...v8.port.audit import lines
from ...v8.spatial import JOBS
from ...v9.slots import words
from ...v10.spatial import evaluate
from ...v11.policy import Policy as Baseline
from ..frame import compile_frame, TEST
from ..jobs import CHALLENGER, V14_HASH, frozen
from ..policy import Policy, PARENT
from .export import HERE, WEIGHTS, CHALLENGER_WEIGHTS, digest, evidence, specification, read


def summary(p,observations):
    result = dict(span=p.get("span"), operands=p["operands"], relation=p["relation"],
                  true_job=JOBS[p["true_job"]], false_job=JOBS[p["false_job"]], decisions=[])
    for obs in observations:
        truth,values,_=evaluate(p,obs)
        result["decisions"].append(dict(values=values,job=result["true_job" if truth else "false_job"]))
    return result


@torch.inference_mode()
def inspect():
    frozen()
    assert digest(PARENT)==V14_HASH
    result=dict(note="Offline analysis. V14 re-reads the two opening snapshots. The intervention "
                     "supplies a privileged label for one known word and keeps every other label intact.",
                models={})
    records=[]
    for challenger in (False,True):
        steps=[]
        for case in ("boundary2","boundary3"):
            log = lines(evidence(challenger)/case/"onboard.jsonl")
            assert log[1]["goal"]==specification(case)["goal"]
            steps.append(log[3])
        records.append(steps)
    goal=specification("boundary2")["goal"]
    tokens=words(goal)
    assert tokens[29]=="right" and tokens[30]=="."
    observations=[bare(s["obs"]) for s in records[0]]
    assert observations==[bare(s["obs"]) for s in records[1]]
    result.update(goal=goal,tokens=tokens,intervention=dict(index=29,word="right",role="test"))
    v14=Baseline(weights=PARENT)
    v14.commit(goal,observations[0])
    base=v14.details
    if base["method"] in ("bound","spatial"):
        result["models"]["v14"]=dict(method=base["method"],native=summary(base["program"],observations))
    else:
        result["models"]["v14"]=dict(method=base["method"])
    for n,(name,path) in enumerate((("v17", WEIGHTS),(CHALLENGER,CHALLENGER_WEIGHTS))):
        model=Policy(weights=path)
        tags,roles=model.annotate(tokens)
        p=model.program17(goal)
        row=dict(method=records[n][0]["commit"].get("method","v8"),roles=roles,semantic_tags=tags)
        if p:
            row["native"]=summary(p,observations)
            for s,choice in zip(records[n],row["native"]["decisions"],strict=True):
                actual=s["commit"]
                assert actual["span"]==p["span"] and actual["operands"]==p["operands"]
                assert actual["values"]==choice["values"] and JOBS[actual["job"]]==choice["job"]
        changed=roles.copy()
        changed[29]=TEST
        q=compile_frame(tags,tokens,changed,model.slot17)
        if q:
            row["with_known_label"]=summary(q,observations)
        result["models"][name]=row
    return result


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    torch.set_num_threads(1)
    result=inspect()
    path=HERE/"pair.json"
    if "--check" in sys.argv:
        assert read(path)==result
    else:
        with path.open("x") as stream:
            stream.write(json.dumps(result,indent=2,sort_keys=True)+"\n")
    for name,v in result["models"].items():
        print(name,{k:x for k,x in v.items() if k not in ("semantic_tags","roles")})
