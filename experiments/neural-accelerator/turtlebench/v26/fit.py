"""Supervise semantic labels and region boundaries separately on the same token representation."""
import json
import sys
import torch
import numpy as np
from torch.nn import functional as F

from ..v8.corpus import digest
from ..v9.slots import words
from .policy import Reader, windows
from .language import FILES, load, CACHE, exclusions, h, norm

# partitions, radius, width, updates, neighbor masking, region weight, sampling
RECIPES = {
    26:(1,2,80,2000,.07,.65,"uniform"),
    27:(2,3,96,2700,.10,.65,"roles"),
    28:(3,3,112,3000,.10,.60,"operators"),
    29:(4,3,112,3200,.08,.60,"roles"),
    30:(5,3,112,3600,.08,.65,"operators"),
    31:(5,4,112,3600,.08,.65,"roles"),
    32:(5,2,96,3600,.10,.70,"edges"),
    33:(5,4,80,3600,.08,.65,"roles"),
}


def checkpoint(v):
    return CACHE/f"v{v}.npz"


def train(v):
    n,radius,width,steps,drop,weight,sampling=RECIPES[v]
    files=FILES[:n]
    data=[row for f in files for row in load(f)]
    hashes={h(norm(row["goal"])) for row in data}
    assert len(hashes)==len(data) and not hashes.intersection(exclusions()[2])
    records=[(row,words(row["goal"])) for row in data]
    lex={w:i+2 for i,w in enumerate(sorted({w for _,seq in records for w in seq}))}
    tags=sorted({t for row in data for t in row["tags"]})
    codes={t:i for i,t in enumerate(tags)}
    x=torch.cat([windows(lex,seq,radius) for _,seq in records])
    y=torch.tensor([codes[t] for row in data for t in row["tags"]])
    z=torch.tensor([t for row in data for t in row["regions"]])
    assert len(x)==len(y)==len(z)
    key=(y!=codes["_"]) if sampling=="roles" else ((z!=z.roll(1))|(z!=z.roll(-1)))
    if sampling=="operators":
        key=torch.isin(y,torch.tensor([i for i,k in enumerate(tags) if k.startswith("m.") or k in ("sep","unsupported")]))
    focus=key.nonzero().flatten()
    torch.manual_seed(2601)
    reader=Reader(len(lex)+2,width,len(tags),radius)
    rng=torch.Generator().manual_seed(2602)
    opt=torch.optim.AdamW(reader.parameters(),lr=.005)
    curve=[]
    for i in range(steps):
        if i==3*steps//4:
            opt.param_groups[0]["lr"]=.001
        idx=torch.randint(len(x),(640,),generator=rng)
        if sampling!="uniform":
            idx[:192]=focus[torch.randint(len(focus),(192,),generator=rng)]
        batch=x[idx]
        remove=torch.rand(batch.shape,generator=rng)<drop
        remove[:,radius]=False
        batch[remove & (batch!=0)]=1
        logits=reader(batch)
        roles,labels=logits[:,:4],logits[:,4:]
        role_loss=F.cross_entropy(roles,z[idx])
        label_loss=F.cross_entropy(labels,y[idx])
        loss=role_loss*weight+label_loss
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if (i+1)%300==0 or i+1==steps:
            curve.append(dict(step=i+1,loss=loss.item(),boundary_loss=role_loss.item(),
                              tag_loss=label_loss.item(),region_accuracy=(roles.argmax(1)==z[idx]).float().mean().item(),
                              tag_accuracy=(labels.argmax(1)==y[idx]).float().mean().item()))
    print(v,curve[-1],flush=True)
    arrays={"reader."+name:t.numpy() for name,t in reader.state_dict().items()}
    path=checkpoint(v)
    np.savez_compressed(path,**arrays,vocab=json.dumps(lex,sort_keys=True),width=width,radius=radius,tags=tags,mode=f"v{v}")
    meta=dict(version=v,sha256=digest(path),training={f.name:digest(f) for f in files},examples=len(records),
              tokens=len(x),classes=len(tags),vocabulary=len(lex),parameters=sum(x.size for x in arrays.values()),
              radius=radius,width=width,steps=steps,mask_probability=drop,boundary_weight=weight,
              sampling=sampling,curve=curve)
    path.with_suffix(".json").write_text(json.dumps(meta,sort_keys=True,indent=2)+"\n")
    print(v,meta["sha256"],curve[-1],flush=True)


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    CACHE.mkdir(exist_ok=True)
    for version in sys.argv[1:]:
        train(int(version))
