"""Stage one. Supervised continuation of V6 with rule examples and replay."""
import argparse
import json

import numpy as np
import torch
from torch.nn import functional as F

from ..v5.train import invalid_cost
from .common import Agent, CACHE, DATA, Vocabulary, digest, read, setup
from .policy import HERE

SEEDS = (7101,7102,7103)
EPOCHS = 10
BATCH = 640
UPDATES = 108
LR = .00125


def sources():
    return {k:digest(HERE/k) for k in ("data/manifest.json","policy.py","common.py","rules.py",
                                        "prepare.py","train.py","PROTOCOL.md")}


class Table:
    def __init__(self,vocab):
        self.vocab = vocab
        data = []
        requests = []
        for part in ("rules","legacy"):
            with np.load(CACHE/(part+".npz")) as raw:
                d = {k:torch.from_numpy(raw[k]) for k in raw.files}
            d["episode"] += len(requests)
            requests.extend(read(CACHE/(part+".json")))
            data.append(d)
        self.data = {k:torch.cat([d[k] for d in data]) for k in data[0]}
        self.data["x"] = self.data["x"].float()
        self.data["n"] = torch.tensor([len(row) for row in requests])
        width = int(self.data["n"].max())
        self.ids = torch.tensor([[vocab.lookup[g] for g in row] + [0]*(width-len(row))
                                 for row in requests])
        self.weights = [self.data["weight"]*(self.data["stratum"]==i) for i in range(3)]
        assert not any((w<0).any() for w in self.weights)
        assert self.data["legal"].gather(1,self.data["y"][:,None]).all()

    def sample(self,n):
        counts = [n*55//100,n*30//100]
        counts.append(n-sum(counts))
        indices = torch.cat([torch.multinomial(w,count,replacement=True)
                             for w,count in zip(self.weights,counts,strict=True)])
        return indices[torch.randperm(n)]

    def loss(self,agent,b):
        d = self.data
        ep = d["episode"][b]
        index = (torch.rand(len(b))*d["n"][ep]).long()
        goals = self.ids[ep,index]
        y = d["y"][b]
        score,done,permit = self.vocab.run(agent,goals,d["x"][b])
        cost = F.cross_entropy(score,y)
        cost += .35*invalid_cost(score,d["legal"][b]).mean()
        cost += .14*F.binary_cross_entropy_with_logits(done,(y==19).float())
        # Required edit is a positive. Other possible actions are not negative
        # labels because multiple continuations may serve a goal.
        edit = y.ge(6) & y.lt(12)
        if edit.any():
            cost += .025*F.softplus(-permit[edit,y[edit]-6]).mean()
        return cost,score.detach().argmax(1)==y


def fit(seed):
    setup()
    torch.manual_seed(seed)
    meta = read(DATA/"manifest.json")
    assert digest(HERE/"rules.py")==meta["generator"]
    for k,h in meta["files"].items():
        assert digest(DATA/k)==h
    vocab = Vocabulary()
    data = Table(vocab)
    model = Agent()
    optimizer = torch.optim.AdamW(model.parameters,lr=LR,weight_decay=.002)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,EPOCHS,eta_min=.00025)
    curve = []
    for epoch in range(1,EPOCHS+1):
        hit,total,loss = 0,0,0.
        for b in data.sample(BATCH*UPDATES).split(BATCH):
            optimizer.zero_grad(set_to_none=True)
            cost, correct = data.loss(model,b)
            loss += float(cost.detach())
            hit += int(correct.sum())
            total += len(b)
            cost.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters,2.)
            optimizer.step()
        scheduler.step()
        curve.append(dict(epoch=epoch,loss=loss/UPDATES,training_action=hit/total))
        print(seed,epoch,round(loss/UPDATES,4),round(hit/total,4),flush=True)
    path=CACHE/f"sft-{seed}.npz"
    model.save(path)
    record = dict(seed=seed,stage="sft",sha256=digest(path),curve=curve,source=sources(),
                  table={n:digest(CACHE/n) for n in ("rules.npz","legacy.npz","rules.json","legacy.json",
                                                       "vocab.npz")})
    path.with_suffix(".json").write_text(json.dumps(record,sort_keys=True)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed",type=int,choices=SEEDS)
    fit(parser.parse_args().seed)
