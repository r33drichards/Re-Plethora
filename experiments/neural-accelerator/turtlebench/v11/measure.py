"""Score the frozen candidate on the two development screens, including primitive rollouts."""
from collections import Counter
import json
import sys

import torch

from ..v7.common import legacy
from ..v8.corpus import digest, norm, h, read
from ..v10.select import measure
from ..v10.policy import Policy as Parent
from .development import exclusions
from .fit import checkpoint
from .language import HERE, CACHE, DEV, load
from .policy import Policy
from .port.export import charged, CAPACITY, candidate


@torch.inference_mode()
def score(version):
    torch.set_num_threads(1)
    data = load(DEV)
    if version==10:
        model=Parent()
        path=HERE.parent/"v10/policy.npz"
    else:
        path=checkpoint(version)
        model=Policy(weights=path)
    stats,logs=measure(model,data)
    stats["cues"]=dict(Counter(d["cue"] for d,group in zip(data,logs,strict=True)
                               if all(x["passed"] for x in group)))
    print(version,stats,flush=True)
    old,oldlogs=measure(model,load(HERE.parent/"v10/development.jsonl.gz"))
    stat=dict(version=version,dev=stats,earlier=old,weights=digest(path))
    if version>10:
        deny=exclusions()[2]
        general=[g["goal"] for _,_,g,_ in legacy("dev") if h(norm(g["goal"])) not in deny]
        retained=sum(model.program11(g) is None for g in general)
        size=charged(candidate(path))
        training=read(path.with_suffix(".json"))
        assert training["sha256"]==stat["weights"]
        for f,value in training["training"].items():
            assert digest(HERE/f)==value
        stat.update(training=training,legacy=len(general),retained=retained,bytes=size,
                    eligible=retained>=.98*len(general) and size<=CAPACITY)
    print("Earlier",old,"eligible",stat.get("eligible"),"size",stat.get("bytes"),flush=True)
    (CACHE/f"eval-{version}.json").write_text(json.dumps(dict(summary=stat,dev=logs,earlier=oldlogs)))


if __name__=="__main__":
    for v in sys.argv[1:]:
        score(int(v))
