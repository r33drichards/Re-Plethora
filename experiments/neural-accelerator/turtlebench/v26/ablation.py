"""Replay only the first decision with the unavailable-evidence tag masked.

This diagnostic never changes the models or adds Minecraft trials. A first
stop can be observed without assuming anything about the later trajectory.
"""
import json
import sys

import torch

from ..world import ACTIONS
from ..v9.slots import words
from ..v17.frame import interval
from .jobs import HERE, BENCH, PROFILES, read, frozen
from .policy import Policy

ROOT = HERE/"results/v26live"


class Masked(Policy):
    outside_only=False

    def annotate26(self, tokens):
        tags, regions = super().annotate26(tokens)
        a,b=interval(regions) or (0,0)
        return ["_" if t=="unsupported" and (not self.outside_only or not a<=i<b) else t
                for i,t in enumerate(tags)], regions


def markers(model, goal):
    tokens=words(goal)
    tags,regions=model.annotate26(tokens)
    a,b=interval(regions) or (0,0)
    return [dict(index=i,token=tokens[i],inside=a<=i<b) for i,t in enumerate(tags)
            if t=="unsupported" and (regions[i]==1 or a<=i<b)]


def first(model, step):
    model.reset()
    scores = model.logits([(step["request"],step["obs"])])
    return ACTIONS[scores.argmax().item()], model.details


@torch.inference_mode()
def replay(name):
    rows = read(ROOT/"math"/name/"combined.json")["cases"]
    kwargs = dict(weights=BENCH/PROFILES[name])
    original, masked = Policy(**kwargs), Masked(**kwargs)
    results = []
    for row in rows:
        step = row["trace"][0]
        actual,route = first(original,step)
        assert step["action"]==actual and route.get("method")==step["routing"].get("method")
        triggers=markers(original,step["request"])
        masked.outside_only=False
        alt,other = first(masked,step)
        outside=any(not x["inside"] for x in triggers)
        if outside:
            masked.outside_only=True
            local,_=first(masked,step)
        else:
            local=actual
        if route.get("reason")!="unsupported":
            assert actual==alt and other.get("reason")==route.get("reason")
        results.append(dict(id=row["id"],group=row["group"],actual=actual,masked=alt,
                            reason=route.get("reason"),masked_reason=other.get("reason"),
                            markers=triggers,outside_masked=local))
    groups = {}
    for key in ("supported","unsupported"):
        group = [r for r in results if (r["group"]=="unsupported")==(key=="unsupported")]
        groups[key] = dict(n=len(group),changed=sum(r["actual"]!=r["masked"] for r in group),
            actual_stops=sum(r["actual"]=="stop" for r in group),
            masked_stops=sum(r["masked"]=="stop" for r in group),
            outside_only_act=sum(r["actual"]=="stop" and r["outside_masked"]!="stop" for r in group),
            outside_only_trigger=sum(r["reason"]=="unsupported" and bool(r["markers"]) and
                                     not any(t["inside"] for t in r["markers"]) for r in group),
            masked_rejected=sum(bool(r["masked_reason"]) for r in group),
            would_act=[r["id"] for r in group if r["actual"]=="stop" and r["masked"]!="stop"])
    return dict(groups=groups,episodes=results)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    torch.set_num_threads(1)
    frozen()
    report={m:replay(m) for m in PROFILES if m!="v23"}
    dest=HERE/"ablation.json"
    if "--check" in sys.argv:
        assert read(dest)==report
    else:
        with dest.open("x") as out:
            out.write(json.dumps(report,indent=2,sort_keys=True)+"\n")
    for m,r in report.items():
        print(m,{k:{a:b for a,b in v.items() if a!="would_act"} for k,v in r["groups"].items()})
