"""Development rollouts for a fixed assignment paired across both clause orders and scenes."""
from collections import Counter
import sys
import json
import torch

from ..v7.common import legacy
from ..v8.corpus import digest
from ..v10.select import measure
from ..v17.policy import Policy as V23
from .policy import Policy, PARENT
from .language import CACHE, DEV, HERE, load, norm, read, h, exclusions, words
from .fit import checkpoint
from .port.export import candidate,charged,CAPACITY


@torch.inference_mode()
def score(v):
    model=V23(weights=PARENT) if v==23 else Policy(weights=checkpoint(v))
    data=load(DEV)
    stats,logs=measure(model,data)
    stats["conflicts"]=sum(all(t["passed"] for t in a+b) for a,b in zip(logs[::2],logs[1::2],strict=True))
    stats["test_last"]=sum(d["test_last"] and all(c["passed"] for c in batch)
                             for d,batch in zip(data,logs,strict=True))
    stats["unsafe"]=sum(d["reject"] and c["method"]!="abstain" for d,g in zip(data,logs) for c in g)
    stats["false_alarm"]=sum(not d["reject"] and c["method"]=="abstain" for d,g in zip(data,logs) for c in g)
    print(v,stats,flush=True)
    earlier,old=measure(model,load(HERE.parent/"v17/development.jsonl.gz"))
    result=dict(version=v,dev=stats,earlier=earlier,weights=digest(PARENT if v==23 else checkpoint(v)))
    if v!=23:
        general=[f["goal"] for _,_,f,_ in legacy("dev") if h(norm(f["goal"])) not in exclusions()[2]]
        retained=sum(model.program26(g)==(None,None) for g in general)
        size=charged(candidate(checkpoint(v)))
        training=read(checkpoint(v).with_suffix(".json"))
        assert training["sha256"]==result["weights"]
        spans=Counter()
        for row in data:
            for text in row["goals"]:
                program,reason=model.program26(text)
                if reason:spans["abstain"]+=1
                if program:
                    spans["compiled"]+=1
                    start,end=program["span"]
                    spans["exact"]+=words(text)[start:end]==words(row["condition"])
                    spans["bound"]+=[program["true_job"],program["false_job"]]==row["jobs"]
        result.update(legacy=len(general),retained=retained,bytes=size,training=training,
                      eligible=retained>=.98*len(general) and size<=CAPACITY,boundaries=dict(spans))
    print(v,"earlier",earlier["complete"],"eligible",result.get("eligible"),result.get("boundaries"),flush=True)
    (CACHE/f"eval-{v}.json").write_text(json.dumps(dict(summary=result,dev=logs,earlier=old),sort_keys=True))


if __name__=="__main__":
    torch.set_num_threads(1)
    for v in sys.argv[1:]:
        score(int(v))
