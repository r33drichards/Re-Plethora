"""Continue training V2 with near-empty, just-sufficient, and surplus fuel demonstrations."""
import json
from pathlib import Path
from collections import Counter
import numpy as np
import torch
from .adapter import Policy, WEIGHTS, features
from .world import World, ACTIONS, HEADINGS, DIRECTIONS
from .augment import trajectories, wordings

DEST=WEIGHTS.with_name('calibrated.npz')

def seam(face,d,n,fuel,material='iron_ore'):
    h=HEADINGS.index(face)
    x,_,z=DIRECTIONS[h]
    chest=[-x*d,-1,-z*d]
    blocks=[chest+['chest']]+[[x*i,0,z*i,material] for i in range(1,n+1)]+[[x*(n+1),0,z*(n+1),'bedrock']]
    f=dict(fuel=fuel,blocks=blocks,facing=face,items=[],drops=[],budget=80,fuelChest=chest+['coal',1])
    # Start work, bank enough movement for a return, fetch fuel only if short.
    # Zero remaining fuel at the chest is legal. Coal is in the block below.
    advance=min(n,(fuel-d)//2) if fuel<n else n
    actions=['dig','forward']*advance
    if fuel<n:
        if not advance:actions+=['dig']
        actions+=['back']*(d+advance)+['select2','suckDown','refuel','select1']+['forward']*(d+advance)
        if not advance:actions+=['forward'];advance=1
        actions+=['dig','forward']*(n-advance)
    return dict(family='fuel-return',fixture=f,plan=actions+['stop'])

def near_empty():
    for d in range(2,7):
        for n in [d+3,d+5]:
            for j,fuel in enumerate(sorted({d,d+1,d+2,d+3,n-1,n,n+1,n+8,76})):
                yield seam(('south','west')[j%2],d,n,fuel)

def main():
    torch.manual_seed(712)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    p=Policy(weights=WEIGHTS.with_name('robust.npz'))
    phrases=wordings()
    p.encode([s for ss in phrases.values() for s in ss])
    data=list(trajectories())
    new=list(near_empty())
    # Iterating through each full trace keeps observations synchronized.
    X=[]; labels=[]
    for row in data+new:
        w=World(row['fixture'])
        for a in row['plan']:
            obs=np.asarray(features(w.observe(),range_aware=True),dtype=np.float32)
            for g in phrases[row['family']]:
                X.append(np.concatenate([p.cache[g],obs]))
                labels.append(ACTIONS.index(a))
            assert w.step(a)
        assert w.stopped
    X=torch.tensor(np.stack(X))
    y=torch.tensor(labels)
    net=p.head.train()
    opt=torch.optim.AdamW(net.parameters(),lr=.00085,weight_decay=.002)
    weights=torch.bincount(y,minlength=len(ACTIONS)).float().clamp_min(1)**-.4
    history=[]
    for epoch in range(1,11):
        for sub in torch.randperm(len(X)).split(256):
            batch=X[sub]
            g=batch[:,:512]
            g.copy_((g+.075*torch.randn_like(g))*(torch.rand((len(g),1))>.1))
            opt.zero_grad(set_to_none=True)
            loss=torch.nn.functional.cross_entropy(net(batch),y[sub],weight=weights)
            loss.backward()
            opt.step()
        with torch.no_grad():
            history.append(dict(epoch=epoch,correct=int((net(X).argmax(1)==y).sum())))
        print(history[-1],flush=True)
    np.savez_compressed(DEST,mean=p.mean,actions=ACTIONS,**{k:t.numpy() for k,t in net.state_dict().items()})
    DEST.with_suffix('.json').write_text(json.dumps(dict(parent='robust.npz',seed=712,replay=len(data),new=len(new),
        examples=len(X),teacher_steps=len(X)//6,parameters=sum(t.numel() for t in net.parameters()),history=history,
        selected_by='fixed ten epochs'),indent=2)+'\n')
    from .portable.export import export,TARGET
    export(DEST,TARGET.with_name('calibrated.f32'))
if __name__=='__main__':main()
