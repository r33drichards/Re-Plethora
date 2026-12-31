"""Post-selection development-only audit of single-job requests and routing."""
from collections import Counter
import argparse
import json

import torch

from ..world import World
from .corpus import HERE, rows, read
from .net import language
from .policy import Policy
from .select import run


@torch.inference_mode()
def decompose():
    """Keep the controller and language tagger fixed. Bypass routing on known direct jobs."""
    model=Policy()
    counts=Counter()
    for group in rows("dev"):
        if group["stage"]:continue
        f=group["worlds"][0]
        for task in group["choices"]:
            goal=task["goal"]
            teacher=World(f)
            opening=teacher.observe()
            for command in task["plans"][0]:
                assert teacher.step(command)
            model.reset()
            model.commit(goal,opening)
            route=model.details["route"]
            parts=model.choice.parse(language([goal]))
            logits=parts["verb"][0]
            strongest=(torch.logsumexp(logits[:,1:],1)-logits[:,0]).argmax()
            job=int(logits[strongest,1:].argmax()*6+parts["direction"][0,strongest].argmax())
            if route=="direct":
                assert model.job==job
            counts["tasks"]+=1
            counts[route]+=1
            counts["highest_route_direct"]+=int(parts["route"].argmax(1)[0])==1
            counts["correct_tag"]+=job==task["options"][0]
            counts["tag_only_passed"]+=run(model,goal,f,opening,teacher,oracle=job)
            counts["given_job_passed"]+=run(model,goal,f,opening,teacher,oracle=task["options"][0])
    meta=read(HERE/"training.json")
    best=next(row for row in meta["screen"] if row["sha256"]==meta["checkpoint_sha256"])
    results=best["development"]
    assert counts["tasks"]==results["direct"]["n"] and counts["direct"]==results["direct_route"]["passed"]
    return dict(checkpoint_sha256=best["sha256"],autonomous=results["direct"]["passed"],**counts,
                method="Synthetic development requests after checkpoint selection. The tag-only audit "
                       "assumes a direct request, asks the span model for one job and executes it. "
                       "The given-job audit supplies the correct job. Neither privileged diagnostic "
                       "changes a checkpoint or counts as a benchmark success.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    path=HERE/"direct.json"
    data=decompose()
    if args.check:
        assert read(path)==data
    else:
        path.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print({k:v for k,v in data.items() if type(v) is int})
