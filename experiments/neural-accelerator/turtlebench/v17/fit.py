"""Supervise semantic labels and region boundaries separately on the same token representation."""
import json
import sys
import torch
import numpy as np
from torch.nn import functional as F

from ..v8.corpus import digest
from ..v9.slots import head, words
from ..v11.fit import slot_rows
from .policy import Reader, windows
from .language import FILES, load, CACHE, exclusions, h, norm

# partitions, radius, width, updates, neighbor masking, region weight, slot augmentation, sampling
RECIPES = {
    17:(1,2,80,2100,.10, .65,"gold","uniform"),
    18:(2,3,96,2800,.12, .75,"gold","uniform"),
    19:(3,3,96,3200,.12, .85,"corrupt","uniform"),
    20:(3,4,96,3300,.15,1.15,"gold","edges"),
    21:(4,3,96,3400,.12, .85,"corrupt","uniform"),
    22:(4,4,96,3600,.12,1.10,"corrupt","edges"),
    23:(4,3,112,3500,.08,.60,"gold","roles"),
    24:(4,4,112,3800,.08,.75,"corrupt","uniform"),
    25:(4,2,96,3100,.14,1.0,"gold","edges"),
}


def checkpoint(v):
    return CACHE/f"v{v}.npz"


def train(v):
    n,radius,width,steps,drop,weight,noise,sampling=RECIPES[v]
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
    focus=key.nonzero().flatten()
    torch.manual_seed(1701)
    reader=Reader(len(lex)+2,width,len(tags),radius)
    slot=head()
    rng=torch.Generator().manual_seed(1702)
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
    a,b=slot_rows(records,x,noise,reader,tags)
    opt=torch.optim.AdamW(slot.parameters(),lr=.005)
    for i in range(800):
        idx=torch.randint(len(a),(256,),generator=rng)
        logits=slot(a[idx])
        targets=b[idx]
        joint=logits[:,0,:]+logits[:,1,:].flip(1)
        loss=F.cross_entropy(logits.flatten(0,1),targets.flatten())+F.cross_entropy(joint,targets[:,0])
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if (i+1)%200==0:
            curve.append(dict(slot_step=i+1,loss=loss.item(),
                              slot_accuracy=(joint.argmax(1)==targets[:,0]).float().mean().item()))
    arrays={pre+"."+name:t.numpy() for pre,net in (("reader",reader),("slot",slot)) for name,t in net.state_dict().items()}
    path=checkpoint(v)
    np.savez_compressed(path,**arrays,vocab=json.dumps(lex,sort_keys=True),width=width,radius=radius,tags=tags,mode=f"v{v}")
    meta=dict(version=v,sha256=digest(path),training={f.name:digest(f) for f in files},examples=len(records),
              tokens=len(x),classes=len(tags),vocabulary=len(lex),slot_examples=len(a),parameters=sum(x.size for x in arrays.values()),
              radius=radius,width=width,steps=steps,mask_probability=drop,boundary_weight=weight,
              sampling=sampling,head=noise,curve=curve)
    path.with_suffix(".json").write_text(json.dumps(meta,sort_keys=True,indent=2)+"\n")
    print(v,meta["sha256"],curve[-1],flush=True)


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    CACHE.mkdir(exist_ok=True)
    for version in sys.argv[1:]:
        train(int(version))
