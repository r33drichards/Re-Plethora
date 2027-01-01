"""Diagnose endpoint errors from the two live arms and witness on the rule suite."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from .jobs import RESULTS, RULES, digest, read
from .sealed.verifier import satisfies


def observed(after):
    def material(b):
        name=b["name"].removeprefix("minecraft:")
        if name in ("wheat","carrots"):
            name+="[age="+re.search(r"age=(\d+)",b["state"])[1]+"]"
        return name

    blocks=[[b["x"],b["y"],b["z"],material(b)] for b in after["blocks"]]
    assert not any("chest" in b[-1] for b in blocks)
    items=[[r["slot"],r["name"].removeprefix("minecraft:"),r["count"]]
           for r in after["inventory"]]
    # World.state and the benchmark endpoints represent item drops. Mining also creates XP orbs.
    drops=[e for e in after["entities"] if e["name"]!="minecraft:experience_orb"]
    return dict(pos=after["pos"],facing=after["facing"],slot=after["slot"],fuel=after["fuel"],
                blocks=blocks,items=items,chests=[],entities=drops)


def classify(spec,row):
    assert spec["id"]==row["id"] and spec["fixture"]==row["fixture"]
    obs,end=row["trace"][0]["obs"],observed(row["after"])
    # A constant pair selects that endpoint regardless of the truth of the condition.
    matches=[i for i in range(4) if satisfies(spec["rule"],spec["group"],[i,i],obs,end)]
    assert len(matches)<=1
    a,b=spec["alternatives"]
    if not spec["truth"]:
        a,b=b,a
    if row["success"]:
        assert matches==[a],row["id"]
        return "pass"
    if not matches:
        return "no_complete_option"
    if matches==[a]:
        return "requested_endpoint_but_failed_grader"
    return "opposite_endpoint" if matches==[b] else "unmentioned_endpoint"


def report(archive):
    cases=read(RULES)["cases"]
    result=dict(benchmark_sha256=digest(RULES),models={},
                method="Descriptive cross-check from the actual final world. The official grader also "
                       "checks legal actions, protected edits and stopping. An endpoint alone does not "
                       "establish the intended action or count as success.")
    for name in ("v6","v7","reference"):
        data=read(archive/"rules"/name/"combined.json")
        assert data["benchmark_sha256"]==result["benchmark_sha256"]
        groups=defaultdict(Counter)
        labels={}
        for spec,row in zip(cases,data["cases"],strict=True):
            label=classify(spec,row)
            groups[spec["group"]][label]+=1
            labels[row["id"]]=label
        assert len(labels)==160
        result["models"][name]=dict(total=Counter(labels.values()),domains=groups,cases=labels)
    return result


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep verification assertions enabled")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,default=RESULTS/"v7live")
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    output=args.archive/"endpoints.json"
    data=report(args.archive)
    if args.check:
        assert read(output)==data
    else:
        output.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print({k:v["total"] for k,v in data["models"].items()})
