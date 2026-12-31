"""Frozen-model analysis of how two sensor pathways affect the first choice.

Swapping a channel with its twin while holding the other fixed is a diagnostic
intervention. Such hybrids can be inconsistent and are never scored as game runs.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json

import numpy as np
import torch

from .jobs import RESULTS, read, digest
from .net import classify, language, sensors, ROUTES
from .policy import Policy, WEIGHTS
from .spatial import scene, JOBS


@torch.inference_mode()
def intervene(model,goal,obs,alternate):
    """Use each text twice, even for the same-text suite, once per opening reading."""
    ids=language([goal])
    parsed=model.choice.parse(ids)
    x,a=scene(obs)
    y,b=scene(alternate)
    def decide(tokens,facts):
        objects,counts=sensors([(tokens,facts)])
        z,_,_=model.choice.reason(parsed,objects,counts)
        route,selected,_,branch=classify(parsed,z,ids)
        return dict(job=JOBS[int(selected[0])] if int(route[0]) else None,
                    route=ROUTES[int(route[0])],branch=int(branch[0]) if int(route[0])==2 else None,
                    p=float(z[0].sigmoid()) if int(route[0])==2 else None)
    original=decide(x,a)
    probes=dict(tokens=decide(y,a),counts=decide(x,b),both=decide(y,b))
    return original,probes


def analyze(model,records):
    pairs=defaultdict(list)
    for row in records:
        pairs[row["pair"],row["slot"]].append(row)
    stats=Counter()
    by_channel={name:Counter() for name in ("tokens","counts","both")}
    details={}
    for rows in pairs.values():
        assert len(rows)==2 and rows[0]["truth"]!=rows[1]["truth"]
        for i in range(2):
            row=rows[i]
            first=row["trace"][0]
            other=rows[1-i]["trace"][0]
            goal=first["request"]
            original,probes=intervene(model,goal,first["obs"],other["obs"])
            original_route=first["routing"]
            assert all(original[k]==original_route[k] for k in ("job","route","branch"))
            if original["route"]=="conditional":
                assert original["p"]==original_route["probability"]
                stats["conditional"]+=1
            if goal==other["request"]:
                stats["identical_prompt"]+=1
                assert probes["both"]["job"]==other["routing"]["job"]
            for name,r in probes.items():
                c=by_channel[name]
                c["job_changed"]+=r["job"]!=original["job"]
                c["branch_changed"]+=r["branch"]!=original["branch"]
                if original["route"]=="conditional":
                    c["total_probability_shift"]+=abs(r["p"]-original["p"])
            stats["n"]+=1
            details[row["id"]]=dict(original=original,**probes)
    for row in by_channel.values():
        row["mean_absolute_shift"]=row.pop("total_probability_shift",0)/max(stats["conditional"],1)
    return dict(**stats,swap=by_channel,cases=details)


def run(folder):
    model=Policy()
    results={}
    for suite in ("rules","transfer"):
        archive=read(folder/suite/"v8/combined.json")
        assert archive["checkpoint_sha256"]==digest(WEIGHTS)
        results[suite]=analyze(model,archive["cases"])
    return dict(
        checkpoint_sha256=digest(WEIGHTS),suites=results,
        method="Offline first-choice replay. Hold the prompt fixed and swap object tokens, "
               "inventory and spatial count channels, or both, with the matched scene. "
               "The first two swaps create synthetic, potentially inconsistent inputs. "
               "Probability shift is an absolute change in the first-branch soft score on "
               "conditional routes only. Changes are not necessarily correct decisions.")


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Keep verification assertions enabled")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,default=RESULTS/"v8live")
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    result=run(args.archive)
    path=args.archive/"interventions.json"
    if args.check:
        assert result==read(path)
    else:
        path.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    for k,summary in result["suites"].items():
        print(k,summary.get("conditional",0),summary["swap"])
