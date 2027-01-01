"""Recheck earlier V6 outcomes on identical tasks and separate timings by tick target."""
import argparse
import json

from ..v6.repeats import compare, digest, read, times
from .jobs import RESULTS


def evaluate(folder):
    repeats,timing={},{}
    for profile in ("v6","v7"):
        rows=[]
        for suite in ("original","contrast","sealed","rules"):
            record=read(folder/suite/profile/"combined.json")
            rows.extend(record["cases"])
            if profile=="v6" and suite!="rules":
                path=RESULTS.parents[1]/"v6/results/v6live"/suite/profile/"combined.json"
                repeats[suite]=dict(previous_archive=digest(path),**compare(read(path),record))
        normal=[r for r in rows if r["archive"]=="world-0"]
        fast=[r for r in rows if r["archive"]!="world-0"]
        assert len(normal)==9 and len(fast)==1070
        timing[profile]=dict(normal=times(normal),accelerated=times(fast))
    return dict(repeats=repeats,timing=timing,
                note="Compare the same V6 checkpoint in v6live and this run. Times include inference "
                     "and turtle calls. Setup and settling are reported separately. Server targets "
                     "are 50 ms for normal and 5 ms for accelerated runs. Timing depends on concurrency, "
                     "host load, caching, stopping and failures. These are not matched speed tests.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("run",nargs="?",default="v7live")
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    folder=RESULTS/args.run
    result=evaluate(folder)
    dest=folder/"repeats.json"
    if args.check:
        assert result==read(dest)
    else:
        dest.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print({k:r["changed"] for k,r in result["repeats"].items()})
