"""V7 autonomous development runs. Select once from three GRPO endpoints."""
import argparse
from collections import Counter, defaultdict
import json

import torch

from ..world import ACTIONS, compact
from ..v6.demos import target
from . import train, grpo
from .common import (Agent, CACHE, DATA, Vocabulary, digest, environment, legacy,
                     new_cases, read, setup, steps)
from .policy import BASE, HERE, features
from .rules import verify


def grade(w,f,c):
    if "rule" in c:
        return verify(f,c,w)
    teacher=target(f,c["family"],c["plan"])
    return (not w.errors and w.state()==teacher.state()
            and not (Counter(w.edits)-Counter(teacher.edits)))


@torch.inference_mode()
def evaluate(agent,vocab):
    rows=[*legacy("dev"),*new_cases("layout"),*new_cases("rule")]
    ids=vocab.encode([c["goal"] for _,_,c,_ in rows])
    worlds=[environment(f,c) for _,f,c,_ in rows]
    active=list(range(len(rows)))
    seen=[set() for _ in rows]
    status=["budget"]*len(rows)
    for _ in range(64):
        if not active:
            break
        obs=[worlds[i].observe() for i in active]
        state=torch.tensor([features(o) for o in obs],dtype=torch.float32)
        pred=vocab.run(agent,ids[active],state)[0].argmax(1).tolist()
        carry=[]
        for i,o,j in zip(active,obs,pred):
            _,f,c,_=rows[i]
            w=worlds[i]
            snapshot=compact(o)
            if snapshot in seen[i]:
                status[i]="cycle"
                continue
            seen[i].add(snapshot)
            if not steps(w,ACTIONS[j]):
                status[i]="invalid"
            elif w.stopped:
                status[i]="pass" if grade(w,f,c) else "wrong_stop"
            else:
                carry.append(i)
        active=carry
    counts=defaultdict(Counter)
    rules=defaultdict(Counter)
    for (_,_,c,part),result in zip(rows,status):
        key={"validation":"legacy","replay":"retention"}.get(part,part)
        counts[key][result]+=1
        if "rule" in c:
            rules[c["rule"]][result]+=1
    def report(groups):
        return {name:dict(passed=v["pass"],n=sum(v.values()),status=v) for name,v in groups.items()}
    dev=report(counts)
    assert {k:v["n"] for k,v in dev.items()}==dict(legacy=1584,retention=1238,layout=820,rule=800)
    return dev,report(rules)


def screen(stage,seed):
    key="v6" if seed is None else f"{stage}-{seed}"
    agent=Agent()
    if seed is None:
        info=dict(stage="v6",seed=None,sha256=BASE)
    else:
        path=CACHE/(key+".npz")
        info=read(path.with_suffix(".json"))
        assert info["stage"]==stage and info["seed"]==seed and digest(path)==info["sha256"]
        agent.load(path)
    dev,by_rule=evaluate(agent,Vocabulary())
    info.update(development=dev,by_rule=by_rule,selection_code=digest(HERE/"select.py"))
    print(key,{k:v["passed"] for k,v in dev.items()},flush=True)
    (CACHE/(key+"-dev.json")).write_text(json.dumps(info,sort_keys=True)+"\n")


def freeze(check):
    agent=Agent()
    records=[read(CACHE/"v6-dev.json")]
    assert records[0]["sha256"]==BASE
    endpoints=[]
    files={}
    for stage in ("sft","grpo"):
        for seed in train.SEEDS:
            key=f"{stage}-{seed}"
            row=read(CACHE/(key+"-dev.json"))
            assert row["stage"]==stage and row["seed"]==seed
            assert row["sha256"]==digest(CACHE/(key+".npz"))
            if stage=="sft":
                assert row["source"]==train.sources()
                for k,h in row["table"].items():
                    assert digest(CACHE/k)==h
            else:
                assert row["sft"]==digest(CACHE/f"sft-{seed}.npz")
                assert row["source"]==digest(HERE/"grpo.py")
                trace=f"rollouts-{seed}.jsonl.gz"
                assert digest(CACHE/trace)==row["rollouts_sha256"]
                files[trace]=(CACHE/trace).read_bytes()
                endpoints.append(row)
            records.append(row)
    for row in records:
        assert row["selection_code"]==digest(HERE/"select.py")
        d=row["development"]
        row["score"]=sum(d[k]["passed"]/d[k]["n"] for k in ("legacy","layout","rule"))/3
        row["retained"]=d["retention"]["passed"]
    eligible=[r for r in endpoints if r["retained"]>=1010]
    winner=max(eligible or endpoints,key=lambda r:(
        r["score"] if eligible else 0,r["retained"],-r["seed"]))
    seed=winner["seed"]
    files["policy.npz"]=(CACHE/f"grpo-{seed}.npz").read_bytes()
    frozen=list(agent.model.head.parameters())+list(agent.model.net.pending.parameters())
    meta=dict(checkpoint_sha256=winner["sha256"],selected_seed=seed,seeds=train.SEEDS,
              parent=BASE,eligible=[r["seed"] for r in eligible],screen=records,
              trainable=sum(p.numel() for p in agent.parameters),frozen=sum(p.numel() for p in frozen),
              data=read(DATA/"manifest.json"),sft=dict(epochs=train.EPOCHS,updates_per_epoch=train.UPDATES,
                                                       batch=train.BATCH,lr=train.LR),
              grpo=dict(groups=grpo.GROUPS,draws=grpo.DRAWS,updates=grpo.UPDATES,
                        temperature=grpo.TEMPERATURE,anchor=grpo.ANCHOR,lr=grpo.LR,
                        passes=grpo.PASSES,clip=grpo.CLIP))
    files["training.json"]=(json.dumps(meta,indent=2,sort_keys=True)+"\n").encode()
    for name,data in files.items():
        path=HERE/name
        if check or path.exists():
            assert path.read_bytes()==data, name
        else:
            path.write_bytes(data)
    print("Eligible",meta["eligible"],"Selected",seed,winner["sha256"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("task",choices=["v6","freeze","check",*map(str,train.SEEDS)])
    task=p.parse_args().task
    setup()
    if task in ("freeze","check"):
        freeze(task=="check")
    elif task=="v6":
        screen("v6",None)
    else:
        for stage in ("sft","grpo"):
            screen(stage,int(task))
