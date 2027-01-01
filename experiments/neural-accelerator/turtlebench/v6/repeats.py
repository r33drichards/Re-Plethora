"""Separate repeat disagreement from model differences. Summarize wall times by tick target."""
import argparse
import json
from pathlib import Path
from statistics import median

from ..mc_harbor.v4 import BENCH, digest, read

HERE = Path(__file__).resolve().parent
ARCHIVES = dict(original=BENCH/"generalization/full/results/full319/v4/combined.json",
                contrast=BENCH/"contrast/results/contrast480/v4/combined.json")


def historical(suite, name):
    if name == "v4":
        return ARCHIVES[suite]
    if name == "v5":
        return BENCH/"v5/results/post799"/suite/"combined.json"
    raise ValueError("No previous benchmark for "+name)


def compare(prior, now):
    assert prior["checkpoint_sha256"] == now["checkpoint_sha256"]
    assert prior["actions"] == now["actions"] and prior["profile"] == now["profile"]
    assert prior.get("benchmark_sha256") == now.get("benchmark_sha256")
    a,b = prior["cases"], now["cases"]
    result = dict(n=len(a), before=sum(r["success"] for r in a), after=sum(r["success"] for r in b))
    changed = {k:[] for k in ("first_observation","first_bits","commands","verdict","gained","lost")}
    for old,new in zip(a,b,strict=True):
        assert all(old.get(k)==new.get(k) for k in ("id","site","fixture","family","group"))
        t,u = old["trace"],new["trace"]
        def mark(field):
            changed[field].append(old["id"])
        if t[0]["obs"] != u[0]["obs"]:
            mark("first_observation")
        if t[0]["features"] != u[0]["features"]:
            mark("first_bits")
        if [e["action"] for e in t] != [e["action"] for e in u]:
            mark("commands")
        if old["success"] != new["success"]:
            mark("verdict")
            mark("gained" if new["success"] else "lost")
    assert result["after"]-result["before"] == len(changed["gained"])-len(changed["lost"])
    return dict(**result,changed={k:len(v) for k,v in changed.items()},ids=changed)


def times(rows):
    decisions = [e for r in rows for e in r["trace"]]
    return dict(n=len(rows), decisions=len(decisions), calls=sum(r["calls"] for r in rows),
                setup_ms=sum(r["setup_ms"] for r in rows),
                active_ms=sum(r["elapsed_ms"] for r in rows),
                settle_ms=sum(r["settling_ms"] for r in rows),
                median_episode_ms=median(r["elapsed_ms"] for r in rows),
                median_decision_ms=median(e["inference_ms"] for e in decisions),
                mean_decision_ms=round(sum(e["inference_ms"] for e in decisions)/len(decisions),3))


def evaluate(folder):
    repeated, timing = {},{}
    for profile in ("v4","v5","v6"):
        runs={}
        for suite in ("original","contrast","sealed"):
            record = read(folder/suite/profile/"combined.json")
            runs[suite] = record["cases"]
            if suite in ARCHIVES and profile != "v6":
                path = historical(suite,profile)
                repeated[profile+"_"+suite] = dict(previous_archive=digest(path),**compare(read(path),record))
        allrows = sum(runs.values(),[])
        normal = [r for r in allrows if r["archive"]=="world-0"]
        fast = [r for r in allrows if r["archive"]!="world-0"]
        assert len(normal)==9 and len(fast)==910
        timing[profile]=dict(normal=times(normal),accelerated=times(fast))
    return dict(repeats=repeated,timing=timing,
                note="Fresh versus earlier Minecraft runs, matched by checkpoint, task and fixture. "
                     "Two observations per legacy case do not identify the variance of a new layout or seed. "
                     "Active time includes inference and turtle calls. Setup and settling are separate. "
                     "Tick targets are 50 ms for normal and 5 ms for accelerated. Timings depend on host load, "
                     "caching, failures and number of actions. These are not matched speed tests.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",nargs="?",default="v6live")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    folder=HERE/"results"/args.run
    report=evaluate(folder)
    dest=folder/"repeats.json"
    if args.check:
        assert report==read(dest)
    else:
        dest.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print({k:r["changed"] for k,r in report["repeats"].items()})
