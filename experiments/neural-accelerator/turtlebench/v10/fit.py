"""Fit the new reader only. V9's slot head and controller are unchanged."""
import json
import numpy as np
import torch
from torch.nn import functional as F

from ..lab.reader import Reader
from ..v8.corpus import digest
from ..v9.slots import words, windows
from .language import CACHE, TRAIN, load

SEEDS = (10201,10202)
STEPS = 2800
WIDTH = 96


def inputs():
    examples = load(TRAIN)
    texts = [words(x["goal"]) for x in examples]
    tags = sorted({tag for row in examples for tag in row["tags"]})
    codes = {t:i for i,t in enumerate(tags)}
    vocab = {t:i+2 for i,t in enumerate(sorted({w for seq in texts for w in seq}))}
    x = torch.cat([windows(vocab,seq) for seq in texts])
    y = torch.tensor([codes[t] for row in examples for t in row["tags"]])
    assert len(x)==len(y)
    return x,y,tags,vocab


def checkpoint(seed):
    return CACHE/f"spatial-{seed}.npz"


def fit(data,seed):
    x,y,tags,vocab = data
    torch.manual_seed(seed)
    reader = Reader(len(vocab)+2,WIDTH,len(tags))
    opt = torch.optim.AdamW(reader.parameters(),lr=.005)
    rng = torch.Generator().manual_seed(10503)
    curve = []
    for step in range(1,STEPS+1):
        if step==2101:
            opt.param_groups[0]["lr"] = .001
        idx = torch.randint(len(x),(768,),generator=rng)
        tokens, gold = x[idx],y[idx]
        # Occlude neighbors. Preserve the labeled token at the center.
        mask = torch.rand(tokens.shape,generator=rng)<.13
        mask[:,2] = False
        tokens[mask & (tokens!=0)] = 1
        logits = reader(tokens)
        loss = F.cross_entropy(logits,gold)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if step%200==0:
            curve.append(dict(step=step, loss=loss.item(), token_accuracy=(logits.argmax(1)==gold).float().mean().item()))
    weights = {"reader."+k:v.numpy() for k,v in reader.state_dict().items()}
    file = checkpoint(seed)
    np.savez_compressed(file,**weights,width=WIDTH,tags=tags,vocab=json.dumps(vocab,sort_keys=True),mode="ignore")
    report = dict(curve=curve,seed=seed,steps=STEPS,training_sha256=digest(TRAIN),
                  tokens=len(x),words=len(vocab),labels=len(tags),width=WIDTH,
                  parameters=sum(a.size for a in weights.values()),sha256=digest(file))
    file.with_suffix(".json").write_text(json.dumps(report,sort_keys=True)+"\n")
    print(seed,curve[-1],report["parameters"],report["sha256"],flush=True)


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    CACHE.mkdir(exist_ok=True)
    data = inputs()
    for seed in SEEDS:
        fit(data,seed)
