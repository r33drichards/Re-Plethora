"""Equal-budget screens for the new controller. No benchmark cases or metrics."""
import argparse
import json

import numpy as np
import torch
from torch.nn import functional as F

from ..unified import WEIGHTS
from ..v5.train import invalid_cost
from ..world import ACTIONS
from .demos import CACHE, HERE, digest, paths, read, simulator
from .policy import Controller, features
from .prepare import sources

SEEDS = (6101,6102,6103)
# paired data / explicit supervision / richer observations / lexical residual
ARMS = {"plain":(0,0,0,0), "pairs":(1,0,0,0), "aux":(0,1,0,0), "both":(1,1,0,0),
        "sensors":(1,1,1,0), "words":(1,1,0,1), "full":(1,1,1,1)}
EPOCHS, BATCH, UPDATES = 18, 640, 80
LR = .0023


def development(meta):
    for part in ("validation","replay"):
        for site,f,family,goals,plan,_ in paths(part):
            g = goals[0] if part=="validation" else meta["retention_probes"][family]
            yield site,f,family,g,plan


def cache():
    meta = read(CACHE/"data.json")
    assert __debug__ and sources()==meta["sources"]
    assert digest(CACHE/"table.npz")==meta["table.npz"]
    return meta


def validation():
    meta = cache()
    with np.load(CACHE/"table.npz") as table:
        lookup = {g:i for i,g in enumerate(table["names"])}
    x,y,requests,starts = [],[],[],[]
    for _,f,family,g,plan in development(meta):
        w = simulator(f,family)
        starts.append(len(x))
        for a in plan:
            requests.append(lookup[g])
            x.append(features(w.observe()))
            y.append(ACTIONS.index(a))
            assert w.step(a)
    np.savez(CACHE/"dev.npz",x=np.array(x,np.float32),y=y,requests=requests,starts=starts,
             source=meta["table.npz"])


def tensors():
    meta = cache()
    with np.load(CACHE/"table.npz") as z:
        table = {k:torch.from_numpy(z[k]) for k in z.files if k!="names"}
    with np.load(CACHE/"dev.npz") as z:
        assert z["source"] == meta["table.npz"]
        dev = {k:torch.from_numpy(z[k]) for k in z.files if k!="source"}
    return meta,table,dev


@torch.inference_mode()
def check(net, dev, text, novel, epoch):
    x = torch.cat((text[dev["requests"]],dev["x"]),1)
    logits = torch.cat([net(batch)[0] for batch in x.split(2048)])
    right = (logits.argmax(-1)==dev["y"]).numpy()
    starts = dev["starts"].numpy()
    cut = len(novel)
    paths = np.logical_and.reduceat(right,starts)
    return dict(epoch=epoch,dev_actions=float(right[:starts[cut]].mean()),
                dev_path=float(paths[:cut].mean()),novel_path=float(paths[:cut][novel].mean()),
                retention_path=float(paths[cut:].mean()))


def start_net():
    """Embed V4 in the wider head. Retain trainable new units for context."""
    net = Controller()
    with np.load(WEIGHTS) as prior, torch.no_grad():
        for layer,index in [(net.in_layer,0),(net.mid,2),(net.choice,4)]:
            w,b = (torch.from_numpy(prior[str(index)+"."+key]) for key in ("weight","bias"))
            layer.weight[:len(b),:w.shape[1]] = w
            layer.bias[:len(b)] = b
    return net


def batch_loss(net, data, idx, text, phrases, paired, aux):
    rows = data["episode"][idx]
    choices = phrases[rows]
    width = (choices>=0).sum(1)
    first = (torch.rand(len(idx))*width).long()
    second = (first+1+(torch.rand(len(idx))*(width-1)).long())%width
    picks = torch.where(torch.arange(len(idx))%2==0,first,second)
    if paired:
        # Same state, two distinct expressions. Include the original whenever possible.
        picks[1::2] = second[::2]
    phrase = choices.gather(1,picks[:,None])[:,0]
    goal = text[phrase]
    scores,done,permit,pending = net(torch.cat((goal,data["x"][idx]),1))
    loss = F.cross_entropy(scores,data["y"][idx],reduction="none")
    loss += .55*invalid_cost(scores,data["allowed"][idx])
    if aux:
        loss += .26*F.binary_cross_entropy_with_logits(done,data["done"][idx].float(),reduction="none")
        for pred, label, scale in [(permit,"edits",.50),(pending,"todo",.30)]:
            loss += scale*F.binary_cross_entropy_with_logits(pred,data[label][idx].float(),
                                                             reduction="none").mean(-1)
    if paired:
        other = scores.masked_fill(~data["wrong"][idx], -1e3).amax(1)
        good = scores.gather(1,data["y"][idx,None])[:,0]
        loss += .32*F.relu(1.5+other-good)
        # Jensen-Shannon divergence on the action distribution under the two wordings.
        probs = scores.softmax(1)
        middle = probs.view(-1,2,20).mean(1).repeat_interleave(2,0)
        loss += .32*(probs*(scores.log_softmax(1)-middle.clamp_min(1e-15).log())).sum(1)
        loss *= data["importance"][idx]
    return loss.mean()


def train(arm,seed):
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(seed)
    paired,aux,sensors,lexical = ARMS[arm]
    meta,data,dev = tensors()
    if not sensors:
        for part in (data,dev):
            part["x"][:,197:]=0
    old = data["old"]
    new = ~old
    if not paired:
        new[meta["teacher_rows"]:] = False
    text = data["lexical" if lexical else "tact"]
    phrases = data["extended" if paired else "base"]
    net = start_net()
    opt = torch.optim.AdamW(net.parameters(),lr=LR,weight_decay=.003)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt,EPOCHS,eta_min=.00038)
    history = []
    for epoch in range(1,EPOCHS+1):
        net.train()
        n = BATCH*UPDATES//(2 if paired else 1)
        idx = torch.cat([torch.multinomial(data["weight"]*mask,size,True)
                         for mask,size in [(old,n//4),(new,n-n//4)]])
        idx = idx[torch.randperm(n)]
        if paired:
            idx = idx.repeat_interleave(2)
        for b in idx.split(BATCH):
            opt.zero_grad(set_to_none=True)
            loss = batch_loss(net,data,b,text,phrases,paired,aux)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),3)
            opt.step()
        schedule.step()
        net.eval()
        row = check(net,dev,text,data["novel"].numpy(),epoch)
        history.append(row)
        if epoch in (1,6,12,EPOCHS):
            print(arm,seed,epoch,"dev path",round(row["dev_path"],4),
                  "new text",round(row["novel_path"],4),"old",round(row["retention_path"],4),flush=True)
    out = CACHE/f"{arm}-{seed}"
    np.savez_compressed(out.with_suffix(".npz"),**{k:v.numpy() for k,v in net.state_dict().items()})
    report = dict(arm=arm,seed=seed,history=history,table=meta["table.npz"],source=digest(HERE/"train.py"),
                  sha256=digest(out.with_suffix(".npz")))
    out.with_suffix(".json").write_text(json.dumps(report)+"\n")


if __name__=="__main__":
    torch.set_num_threads(1)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation",action="store_true")
    parser.add_argument("--seed",type=int,choices=SEEDS)
    parser.add_argument("--arms",nargs="+",choices=ARMS,default=list(reversed(ARMS)))
    args = parser.parse_args()
    if args.validation:
        validation()
    if args.seed:
        for arm in args.arms:
            train(arm,args.seed)
