"""Independently replay every released GRPO trajectory from the training fixtures."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from random import Random

from ..world import ACTIONS, World
from .common import DATA, HERE, digest, new_cases, read, steps
from .rules import verify


def outcome(f,c,commands):
    assert 0<len(commands)<=min(64,f["budget"])
    w=World(f)
    for i,j in enumerate(commands):
        assert type(j) is int and 0<=j<len(ACTIONS)
        ok=steps(w,ACTIONS[j])
        if not ok or w.stopped:
            assert i==len(commands)-1
            if not ok:
                return "invalid"
            return "pass" if verify(f,c,w) else "wrong_stop"
    assert len(commands)==min(64,f["budget"])
    return "limit"


def audit(meta,record):
    seed=record["seed"]
    params=meta["grpo"]
    rng=Random(seed+10000)
    rows=list(new_cases("train"))
    rng.shuffle(rows)
    path=HERE/f"rollouts-{seed}.jsonl.gz"
    assert digest(path)==record["rollouts_sha256"]
    by_rule=defaultdict(Counter)
    mixed=sampled=0
    order=iter(rows)
    assert len(record["curve"])==params["updates"]
    with gzip.open(path,"rt") as stream:
        for update,stats in enumerate(record["curve"]):
            counts=Counter()
            varying=length=0
            for group in range(params["groups"]):
                site,f,c,_=next(order)
                text=rng.choice([c["goal"],*c["rewrites"]])
                row=json.loads(next(stream))
                assert (update,group,site,c["rule"],text)==tuple(
                    row[k] for k in ("update","group","site","rule","goal"))
                results=[outcome(f,c,commands) for commands in row["actions"]]
                assert len(results)==params["draws"] and results==row["outcomes"]
                varying+=0<results.count("pass")<params["draws"]
                length+=sum(map(len,row["actions"]))
                counts.update(results)
                by_rule[c["rule"]].update(results)
            assert counts==stats["counts"] and counts["pass"]/sum(counts.values())==stats["reward"]
            assert length==stats["sampled_commands_including_stop"] and varying==stats["mixed"]
            sampled+=length
            mixed+=varying
        assert not stream.readline()
    total=sum(by_rule.values(),Counter())
    return dict(seed=seed,groups=params["groups"]*params["updates"],mixed=mixed,
                commands=sampled,trajectories=sum(total.values()),outcomes=total,by_rule=by_rule)


def report():
    if not __debug__:
        raise RuntimeError("Keep verification assertions enabled")
    meta=read(HERE/"training.json")
    assert digest(DATA/"train.jsonl")==meta["data"]["files"]["train.jsonl"]
    records=[r for r in meta["screen"] if r["stage"]=="grpo"]
    assert [r["seed"] for r in records]==meta["seeds"]
    results=[audit(meta,r) for r in records]
    return dict(actions=ACTIONS,synthetic_training=True,
                total={k:sum(row[k] for row in results) for k in ("trajectories","commands","groups","mixed")},
                seeds=results)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=report()
    output=HERE/"rewards.json"
    if args.check:
        assert data==read(output)
    else:
        output.write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    print(data["total"])
