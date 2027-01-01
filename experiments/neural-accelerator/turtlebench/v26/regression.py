"""Which older V23 decisions did a new reader actually replace?"""
from collections import Counter
import json
import sys

from .jobs import HERE, BENCH, PROFILES, read, frozen
from .ablation import markers
from .policy import Policy
from .comparison import OLD

ROOT=HERE/"results/v26live"


def index(folder,suite,name):
    return {r["id"]:r for r in read(folder/suite/name/"combined.json")["cases"]}


def actions(row):
    return [s["action"] for s in row["trace"]]


def analyze():
    frozen()
    results={}
    totals={m:Counter() for m in PROFILES if m!="v23"}
    readers={m:Policy(weights=BENCH/PROFILES[m]) for m in totals}
    for suite,n in OLD.items():
        v23=index(ROOT,suite,"v23")
        prior=index(HERE.parent/"v17/results/v17live",suite,"v23")
        assert len(v23)==n and v23.keys()==prior.keys()
        replay=Counter()
        for key,r in v23.items():
            old=prior[key]
            assert r["fixture"]==old["fixture"]
            replay["opening_differences"]+=r["trace"][0]["obs"]!=old["trace"][0]["obs"]
            replay["path_differences"]+=actions(r)!=actions(old)
            replay["outcome_differences"]+=r["success"]!=old["success"]
        stats=results[suite]=dict(n=n,repeat_v23=dict(replay))
        for m,total in totals.items():
            counts=Counter()
            changes=[]
            candidate=index(ROOT,suite,m)
            assert candidate.keys()==v23.keys()
            for key,before in v23.items():
                after=candidate[key]
                start=after["trace"][0]
                assert start["obs"]==before["trace"][0]["obs"]
                route=start["routing"]
                method=route["method"]
                new=method if method in ("abstain","math") else "fallback"
                counts[new]+=1
                changed=actions(after)!=actions(before)
                counts["path_differences"]+=changed
                if new=="fallback":
                    assert route==before["trace"][0]["routing"]
                    counts["fallback_path_differences"]+=changed
                if after["success"]!=before["success"]:
                    kind="wins" if after["success"] else "losses"
                    counts[kind]+=1
                    counts[new+"_"+kind]+=1
                if changed or new!="fallback" or after["success"]!=before["success"]:
                    warning=markers(readers[m],start["request"]) if route.get("reason")=="unsupported" else []
                    changes.append(dict(id=key,method=method,reason=route.get("reason"),markers=warning,
                                        baseline=before["success"],candidate=after["success"],
                                        before=actions(before),after=actions(after)))
            total.update(counts)
            stats[m]=dict(counts=dict(counts),changes=changes)
    return dict(suites=results,totals={m:dict(c) for m,c in totals.items()})


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    data=analyze()
    dest=HERE/"regression.json"
    if "--check" in sys.argv:
        assert data==read(dest)
    else:
        with dest.open("x") as stream:
            stream.write(json.dumps(data,sort_keys=True,indent=2)+"\n")
    print(data["totals"])
    print({s:v["repeat_v23"] for s,v in data["suites"].items() if any(v["repeat_v23"].values())})
