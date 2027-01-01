"""Outcome-only reinforcement after imitation, using the same single-call policy.

For every training prompt, branch from an identical initial state. A reward is
given only to completed legal trajectories satisfying the complete contract.
"""
import argparse
from collections import Counter
import gzip
import json
from random import Random

import torch

from ..world import ACTIONS, World, compact
from .common import Agent, CACHE, Vocabulary, digest, new_cases, read, setup, steps
from .policy import HERE, features
from .rules import verify
from .train import SEEDS, Table, sources

GROUPS, DRAWS, UPDATES = 16, 16, 48
TEMPERATURE, CLIP, LR, ANCHOR = 1.25, .2, .00016, .20
PASSES = 2


def advantages(rewards):
    grouped = rewards.reshape(-1,DRAWS)
    delta = grouped-grouped.mean(1,keepdim=True)
    std = grouped.std(1,unbiased=False,keepdim=True)
    return (delta/std.clamp_min(1e-6)).flatten()


def categorical(logits, action):
    return (logits/TEMPERATURE).log_softmax(-1).gather(1,action[:,None])[:,0]


def objective(scores,batch):
    # Clipped policy ratio per token, length-normalized within each trajectory.
    new = categorical(scores,batch["action"])
    ratio = (new-batch["log_old"]).exp()
    a = batch["advantage"]
    gain = torch.minimum(ratio*a,ratio.clamp(1-CLIP,1+CLIP)*a)
    return -(gain*batch["weight"]).sum()/batch["sequences"]


@torch.no_grad()
def collect(agent,vocab,prompts,draws=DRAWS):
    assert draws==DRAWS
    n = len(prompts)*draws
    requests = vocab.encode([g for _,_,_,g in prompts]).repeat_interleave(draws)
    worlds = [World(f) for _,f,_,_ in prompts for _ in range(draws)]
    histories = [[] for _ in range(n)]
    outcomes = ["limit"]*n
    live = list(range(n))
    scores, snapshots, choices, mapping = [], [], [], []
    for t in range(64):
        if not live:
            break
        bits = torch.tensor([features(worlds[k].observe()) for k in live],dtype=torch.float32)
        row = torch.tensor(live)
        z = vocab.run(agent,requests[row],bits)[0]
        action = torch.multinomial((z/TEMPERATURE).softmax(-1),1)[:,0]
        mapping.append(row)
        scores.append(categorical(z,action))
        snapshots.append(bits)
        choices.append(action)
        rest=[]
        for k,j in zip(live,action.tolist(),strict=True):
            world = worlds[k]
            histories[k].append(j)
            _,f,c,_ = prompts[k//draws]
            if not steps(world,ACTIONS[j]):
                outcomes[k]="invalid"
            elif world.stopped:
                outcomes[k]="pass" if verify(f,c,world) else "wrong_stop"
            elif t+1<f["budget"]:
                rest.append(k)
        live=rest
    rewards = torch.tensor([float(v=="pass") for v in outcomes])
    idx = torch.cat(mapping)
    length = torch.bincount(idx,minlength=n).float()
    groups = rewards.view(-1,draws).sum(1)
    batch = dict(bits=torch.cat(snapshots),ids=requests[idx],log_old=torch.cat(scores),
                 action=torch.cat(choices),weight=length[idx].reciprocal(),
                 advantage=advantages(rewards)[idx],sequences=n)
    logs = []
    for i,(site,f,c,g) in enumerate(prompts):
        r = slice(i*draws,(i+1)*draws)
        logs.append(dict(site=site,rule=c["rule"],goal=g,actions=histories[r],outcomes=outcomes[r]))
    report=dict(counts=dict(Counter(outcomes)),mixed=int(((groups>0)&(groups<draws)).sum()),
                sampled_commands_including_stop=int(length.sum()),reward=float(rewards.mean()))
    return batch,logs,report


def fit(seed):
    setup()
    torch.manual_seed(seed+10000)
    rng = Random(seed+10000)
    previous = CACHE/f"sft-{seed}.npz"
    report=read(previous.with_suffix(".json"))
    assert report["source"]==sources() and report["sha256"]==digest(previous)
    for k,h in report["table"].items():
        assert digest(CACHE/k)==h
    model=Agent()
    model.load(previous)
    vocab=Vocabulary()
    table=Table(vocab)
    opt=torch.optim.AdamW(model.parameters,lr=LR,weight_decay=.001)
    rows=list(new_cases("train"))
    rng.shuffle(rows)
    curve,trace=[],[]
    assert len(rows)>=GROUPS*UPDATES
    for j in range(UPDATES):
        prompts = [(site,f,c,rng.choice([c["goal"],*c["rewrites"]]))
                   for site,f,c,_ in rows[j*GROUPS:(j+1)*GROUPS]]
        batch,logs,stats=collect(model,vocab,prompts)
        trace.extend(compact(dict(update=j,group=i,**row))+"\n" for i,row in enumerate(logs))
        loss_history=[]
        if stats["mixed"]:
            for _ in range(PASSES):
                opt.zero_grad(set_to_none=True)
                z = vocab.run(model,batch["ids"],batch["bits"])[0]
                loss = objective(z,batch)
                imitation,_ = table.loss(model,table.sample(384))
                loss_history.append(float(loss.detach()))
                (loss+ANCHOR*imitation).backward()
                torch.nn.utils.clip_grad_norm_(model.parameters,1.)
                opt.step()
        curve.append(dict(update=j,policy_loss=loss_history,**stats))
        if (j+1)%8==0:
            recent=curve[-8:]
            print("GRPO",seed,j+1,round(sum(r["reward"] for r in recent)/8,4),
                  "mixed prompt groups",sum(r["mixed"] for r in recent),flush=True)
    assert sum(r["mixed"] for r in curve)>0
    output=CACHE/f"grpo-{seed}.npz"
    model.save(output)
    raw=CACHE/f"rollouts-{seed}.jsonl.gz"
    raw.write_bytes(gzip.compress("".join(trace).encode(),mtime=0))
    record=dict(stage="grpo",seed=seed,sha256=digest(output),curve=curve,source=digest(HERE/"grpo.py"),
                sft=report["sha256"],rollouts_sha256=digest(raw))
    output.with_suffix(".json").write_text(json.dumps(record,sort_keys=True)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("seed",type=int,choices=SEEDS)
    fit(p.parse_args().seed)
