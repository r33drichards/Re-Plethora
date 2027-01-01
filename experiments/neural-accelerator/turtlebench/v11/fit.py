"""Train paired token and action-binding classifiers. All versions use one decoder."""
import argparse
from .curriculum import EXTRA
import json
from random import Random

import numpy as np
import torch
from torch.nn import functional as F

from ..lab.reader import Reader
from ..v8.corpus import digest
from ..v9.slots import head, structure, features, windows, words
from .language import FILES, CACHE, load
from .binding import scoped


# Data partitions, width, token updates, neighbor dropout, head augmentation.
RECIPES = {
    11: (1,96,2300,.12,"gold"),
    12: (2,96,2700,.12,"gold"),
    13: (3,96,3200,.14,"corrupt"),
    14: (4,96,3600,.12,"gold"),
    15: (4,128,3800,.12,"predicted"),
    16: (4,128,4200,.16,"balanced"),
}


def checkpoint(version):
    return CACHE/f"v{version}.npz"


def slot_rows(records,inputs,mode,reader,tags):
    rng = Random(11265)
    xx, yy = [], []
    offset = 0
    preds = []
    if mode in ("predicted","balanced"):
        with torch.no_grad():
            for block in inputs.split(4096):
                preds.extend(reader(block).argmax(1).tolist())
    for row,tokens in records:
        start,offset = offset,offset+len(tokens)
        if row["blocked"]:
            continue
        stream = structure(scoped(row["tags"],tokens),tokens)
        variants = [stream, [s for s in stream if s not in ("stop","comma")]]
        if mode!="gold":
            # Mimic omissions and inserted conditional markers in a noisy local parse.
            noisy=[]
            for t in stream:
                if t in ("c.yes","c.no") and rng.random()<.4:
                    noisy.append("c.if")
                if t in ("c.if","comma","stop") and rng.random()<.35:
                    continue
                if t in ("c.yes","c.no") and rng.random()<.1:
                    continue
                noisy.append(t)
            variants.append(noisy)
        if preds:
            ts = scoped([tags[t] for t in preds[start:offset]],tokens)
            seq = structure(ts,tokens)
            if seq.count("action")==2:
                variants.append(seq)
        for variant in variants:
            xx.append(features(variant))
            yy.append(row["slots"])
    return torch.tensor(xx),torch.tensor(yy)


def fit(v):
    parts,width,steps,maskprob,mode=RECIPES[v]
    paths = (*FILES,EXTRA)[:parts]
    rows = [r for f in paths for r in load(f)]
    records = [(r,words(r["goal"])) for r in rows]
    vocab = {w:i+2 for i,w in enumerate(sorted({w for _,seq in records for w in seq}))}
    tags = sorted({t for r in rows for t in r["tags"]})
    codes = {t:i for i,t in enumerate(tags)}
    x = torch.cat([windows(vocab,seq) for _,seq in records])
    y = torch.tensor([codes[t] for r in rows for t in r["tags"]])
    assert len(x)==len(y)
    torch.manual_seed(11027)
    reader = Reader(len(vocab)+2,width,len(tags))
    slot = head()
    opt = torch.optim.AdamW(reader.parameters(),lr=.005)
    rng = torch.Generator().manual_seed(11331)
    keyidx = (y!=codes["_"]).nonzero().flatten()
    curve = []
    for i in range(steps):
        if i==3*steps//4:
            opt.param_groups[0]["lr"]=.001
        idx = torch.randint(len(x),(768,),generator=rng)
        if mode=="balanced":
            idx[:256]=keyidx[torch.randint(len(keyidx),(256,),generator=rng)]
        sample,gold=x[idx],y[idx]
        mask = torch.rand(sample.shape,generator=rng)<maskprob
        mask[:,2]=False
        sample[mask & (sample!=0)] = 1
        out=reader(sample)
        loss=F.cross_entropy(out,gold)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if (i+1)%250==0 or i==steps-1:
            curve.append(["token",i+1,loss.item(),(out.argmax(1)==gold).float().mean().item()])
    print("V",v,"token",curve[-1],flush=True)
    a,b = slot_rows(records,x,mode,reader,tags)
    opt = torch.optim.AdamW(slot.parameters(),lr=.005)
    for i in range(900):
        idx=torch.randint(len(a),(256,),generator=rng)
        logits=slot(a[idx])
        targets=b[idx]
        joint=logits[:,0,:]+logits[:,1,:].flip(1)
        loss=F.cross_entropy(logits.flatten(0,1),targets.flatten())+F.cross_entropy(joint,targets[:,0])
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if (i+1)%150==0:
            curve.append(["slot",i+1,loss.item(),(joint.argmax(1)==targets[:,0]).float().mean().item()])
    arrays = {prefix+"."+k:t.numpy() for prefix,net in (("reader",reader),("slot",slot))
              for k,t in net.state_dict().items()}
    path = checkpoint(v)
    np.savez_compressed(path,**arrays,width=width,mode=f"v{v}",tags=tags,vocab=json.dumps(vocab,sort_keys=True))
    result = dict(version=v,sha256=digest(path),training={p.name:digest(p) for p in paths},
                  width=width,steps=steps,slot_examples=len(a),head=mode,mask_probability=maskprob,
                  tokens=len(x),examples=len(rows),classes=len(tags),vocabulary=len(vocab),curve=curve,
                  parameters=sum(t.size for t in arrays.values()))
    path.with_suffix(".json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("V",v,curve[-1],digest(path),flush=True)


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    CACHE.mkdir(exist_ok=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("version",type=int,nargs="+")
    for v in parser.parse_args().version:
        fit(v)
