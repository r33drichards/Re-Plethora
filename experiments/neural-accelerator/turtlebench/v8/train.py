"""Two independent networks. A direct-control curriculum and language-grounding curriculum."""
import argparse
import json
import numpy as np
import torch
from torch.nn import functional as F

from .corpus import CACHE, HERE, digest
from .net import Controller, Decision

WIDTHS=(24,64)
SEEDS=(8101,8102)
MOTOR=(160,640)
CHOICE=(200,400,480)
PARENT="edf983a90e07084f49c907d1ee63954b934970f69cb9f4b54c307822cd0d5a47"


def setup():
    if not __debug__:raise ValueError("Use Python without -O")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    assert digest(HERE.parent/"v6/policy.npz")==PARENT
    CACHE.mkdir(exist_ok=True)


def sources():
    files=("PROTOCOL.md","spatial.py","net.py","prepare.py","train.py","corpus.py","data/manifest.json")
    return {f:digest(HERE/f) for f in files}


def checkpoint(width,seed):
    return CACHE/f"w{width}-{seed}.npz"


def update(loss,model,optimizer):
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(),2.)
    optimizer.step()


def store_curve(log,stage,i,losses,hits):
    if i%40==0:
        row=dict(stage=stage,update=i,loss=float(np.mean(losses)),accuracy=float(np.mean(hits)))
        log.append(row)
        losses.clear()
        hits.clear()
        print(stage,i,round(row["loss"],4),round(row["accuracy"],4),flush=True)


def motor_training(net,data,gen,log):
    x,y=data["values"],data["y"]
    opt=torch.optim.AdamW(net.parameters(),lr=.008,weight_decay=.001)
    for level,n in enumerate(MOTOR):
        pool=torch.where(data["level"]<=level)[0]
        losses,hits=[],[]
        for i in range(1,n+1):
            if level and i==481:opt.param_groups[0]["lr"]=.002
            b=pool[torch.randint(len(pool),(256,),generator=gen)]
            score=net(x[b])
            loss=F.cross_entropy(score,y[b])
            update(loss,net,opt)
            losses.append(float(loss.detach()))
            hits.append(float((score.detach().argmax(1)==y[b]).float().mean()))
            store_curve(log,("short","complete")[level],i,losses,hits)


def sample(groups,stage,gen):
    def draw(g,n):
        return g[torch.randint(len(g),(n,),generator=gen)]
    # Counterfactual examples always occur together. Keep direct and general replay.
    sizes=((32,64,0,0),(24,16,56,0),(20,12,20,44))[stage]
    indices=[]
    for level,(group,n) in enumerate(zip(groups,sizes)):
        if n and level>=2:
            left=draw(group[::2],n//2)
            indices.extend([left,left+1])
        elif n:
            indices.append(draw(group,n))
    return torch.cat(indices)


def objective(net,data,indices):
    stage,scene,first,second,rel,invert,branch,p1,p2,j1,j2=data["info"][indices].T
    ids=data["text"][indices]
    parts=net.parse(ids)
    cost=F.cross_entropy(parts["route"],stage.clamp_max(2))
    positive=stage>0
    conditional=stage>=2
    # Class zero means that a token is not the start of a requested action.
    target=torch.zeros_like(ids)
    dest=torch.zeros_like(ids)
    loc=torch.arange(len(ids))
    for p,j in ((p1,j1),(p2,j2)):
        target[loc,p]=1+j//6
        dest[loc,p]=j%6
    valid=positive[:,None] & (ids!=0)
    starts=valid & (target>0)
    blank=valid & ~starts
    cost=cost+F.cross_entropy(parts["verb"][starts],target[starts])
    cost=cost+.85*F.cross_entropy(parts["verb"][blank],target[blank])
    cost=cost+F.cross_entropy(parts["direction"][starts],dest[starts])
    if not conditional.any():
        hits=(parts["direction"].argmax(2)[starts]==dest[starts])
    else:
        c=conditional
        info={k:t[c] for k,t in parts.items() if k not in ("direction","verb","route")}
        tokens=data["objects"][scene[c]]
        facts=data["counts"][scene[c]]
        z,tests,_=net.reason(info,tokens,facts)
        # Auxiliary concept labels are synthetic supervision. No such input is needed at runtime.
        cost=cost+F.cross_entropy(info["operands"][:,0],first[c])
        cost=cost+F.cross_entropy(info["operands"][:,1],second[c])
        cost=cost+.8*F.cross_entropy(info["relation"],rel[c])
        cost=cost+.6*F.cross_entropy(info["inverse"],invert[c])
        cost=cost+F.binary_cross_entropy_with_logits(z,1-branch[c].float())
        # Train the shared comparator on teacher operands, including off-boundary differences.
        d=(facts.gather(1,first[c,None])-facts.gather(1,second[c,None])).squeeze(1)
        extra=torch.arange(-10,11,dtype=torch.float)
        delta=torch.cat([d,extra])
        teacher=torch.stack([delta,delta.abs(),torch.full_like(delta,1.2)],1)
        truth=torch.stack([delta>0,delta<0,delta==0],1)
        cost=cost+.7*F.binary_cross_entropy_with_logits(net.test(teacher),truth.float())
        hits=(z<0)==branch[c].bool()
    return cost,float(hits.float().mean())


def choice_training(net,data,gen,log):
    opt=torch.optim.AdamW(net.parameters(),lr=.006,weight_decay=.001)
    groups=[torch.where(data["info"][:,0]==i)[0] for i in range(4)]
    for level,n in enumerate(CHOICE):
        losses,hits=[],[]
        for i in range(1,n+1):
            if level==2 and i==361:opt.param_groups[0]["lr"]=.0015
            loss,accuracy=objective(net,data,sample(groups,level,gen))
            update(loss,net,opt)
            losses.append(float(loss.detach()))
            hits.append(accuracy)
            store_curve(log,("direct","simple","mixed")[level],i,losses,hits)


def fit(width,seed):
    setup()
    torch.manual_seed(seed)
    source=sources()
    with np.load(CACHE/"training.npz") as a:
        data={k:torch.from_numpy(a[k]) for k in a.files}
    data["text"]=data["text"].long()
    data["info"]=data["info"].long()
    motor=Controller(width)
    choice=Decision(width)
    log=[]
    # Identical sample streams across model sizes at a given seed.
    motor_training(motor,data,torch.Generator().manual_seed(seed+10),log)
    choice_training(choice,data,torch.Generator().manual_seed(seed+20),log)
    arrays=dict(width=np.asarray(width),parent=np.asarray(PARENT))
    capacity={}
    for name,net in (("motor",motor),("choice",choice)):
        arrays.update({name+"."+k:v.detach().numpy() for k,v in net.state_dict().items()})
        capacity[name]=sum(p.numel() for p in net.parameters())
    path=checkpoint(width,seed)
    np.savez_compressed(path,**arrays)
    assert sources()==source
    meta=dict(width=width,seed=seed,parameters=sum(capacity.values()),components=capacity,
              bytes=path.stat().st_size,curve=log,sha256=digest(path),source=source,
              cache=digest(CACHE/"training.npz"))
    path.with_suffix(".json").write_text(json.dumps(meta,sort_keys=True)+"\n")
    print(width,seed,capacity,digest(path),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("width",type=int,choices=WIDTHS)
    p.add_argument("seed",type=int,choices=SEEDS)
    args=p.parse_args()
    fit(args.width,args.seed)
