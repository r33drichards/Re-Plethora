"""Supervised, closed-loop action policy on a frozen TACT instruction encoder and typed sensor readings."""
import json
from pathlib import Path
from collections import Counter
import numpy as np
import torch
import torch.nn as nn
from .world import World, block_id, ACTIONS, DIRECTIONS, HEADINGS, add
from .tact_engine import TactEngine

HERE=Path(__file__).parent
WEIGHTS=HERE/'models/adapter.npz'
CATEGORIES=['air','ore','rock','log','leaves','chest','barrier','plant','seed','fuel','marker','other']
def category(name):
    base=block_id(name)
    if base.endswith('_ore'):return 'ore'
    if base.endswith('_log'):return 'log'
    if base.endswith('_leaves'):return 'leaves'
    if base in ['bedrock','obsidian','barrel']:return 'barrier'
    if base in ['wheat','carrots']:return 'plant'
    if base in ['wheat_seeds','carrot']:return 'seed'
    if base in ['coal','charcoal']:return 'fuel'
    if base=='gold_block':return 'marker'
    if base in ['air','chest']:return base
    return 'rock' if base in ['stone','cobblestone','dirt','grass_block'] else 'other'

def remaining(obs):
    """Number of visible spaces before a bedrock end marker on the heading ray."""
    front=DIRECTIONS[HEADINGS.index(obs['facing'])]
    grid={(x,y,z):block_id(n) for x,y,z,n in obs['blocks']}
    for i in range(1,25):
        if grid.get(tuple(k*i for k in front))=='bedrock':return i-1
    return 0

def features(obs,range_aware=False):
    # No world identifier, oracle action, remaining budget, target, or score is an input.
    v=[]
    one=lambda values,key: v.extend(float(t==key) for t in values)
    items={s:(name,count) for s,name,count in obs['items']}
    blocks={(x,y,z):n for x,y,z,n in obs['blocks']}
    front=DIRECTIONS[HEADINGS.index(obs['facing'])]
    above=(0,1,0)
    under=(0,-1,0)
    blocks[under]=obs['floor']
    for p in (front,above,under,add(front,above),add(front,under)):
        b=blocks.get(p,'air')
        one(CATEGORIES,category(b))
        v.extend(['age=7' in b,b=='air'])
    for s in (1,2):
        name,count=items.get(s,('air',0))
        one(CATEGORIES,category(name))
        v.extend([count>0,count==1,count>1])
    v.extend([obs['slot']==1,obs['slot']==2,len(items)==0,obs['pos'][1]==0,obs['pos'][1]>0])
    v.extend([obs['fuel']==0,obs['fuel']<80,obs['fuel']>=80])
    # Relative rays, independent of absolute heading or workspace coordinates.
    for j in [0,1,3,2]:
        direction=DIRECTIONS[(HEADINGS.index(obs['facing'])+j)%4]
        ray=[blocks.get(tuple(k*c for c in direction),'air') for k in range(1,25)]
        v.extend(['gold_block' in ray,ray[0]=='gold_block'])
    loose={tuple(row[:3]) for row in obs['entities']}
    v.extend([front in loose,under in loose,not loose])
    chest=obs.get('fuel_chest')
    # Measurable reserve after the shortest horizontal trip to a fuel chest.
    # This is an explicit feature. It does not choose the action or force a detour.
    distance=sum(abs(chest[k]) for k in (0,2)) if chest else 0
    margin=obs['fuel']-distance
    cutoff=remaining(obs) if range_aware else 40
    v.extend([bool(chest),bool(chest and distance==0),bool(chest and margin<=1),
              bool(chest and margin>1),bool(chest and obs['fuel']<cutoff),bool(chest and obs['fuel']>=cutoff)])
    one(['start']+ACTIONS,obs['previous'])
    return v

def network(n):
    return nn.Sequential(nn.Linear(n,128),nn.ReLU(),nn.Linear(128,80),nn.ReLU(),nn.Linear(80,len(ACTIONS)))

def normalize(v,mean):
    v=v-mean
    return v*3.5/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-7)

class Policy:
    def __init__(self,engine=None,weights=WEIGHTS):
        self.engine=engine or TactEngine(ACTIONS)
        self.cache={}
        with np.load(weights,allow_pickle=False) as d:
            self.mean=d['mean']
            assert list(d['actions'])==ACTIONS
            self.head=network(d['0.weight'].shape[1])
            self.head.load_state_dict({k:torch.tensor(d[k]) for k in self.head.state_dict()})
        self.head.eval()
    def encode(self,goals):
        missing=sorted(set(goals)-self.cache.keys())
        if missing:self.cache.update(zip(missing,normalize(self.engine.goals(missing),self.mean)))
        return np.stack([self.cache[g] for g in goals])
    @torch.inference_mode()
    def decide(self,data,blank=False,range_aware=False):
        X=self.encode([g for g,obs in data])
        if blank:X=np.zeros_like(X)
        obs=np.array([features(o,range_aware) for g,o in data],dtype=np.float32)
        prob=self.head(torch.tensor(np.concatenate((X,obs),axis=1))).softmax(-1)
        return [(ACTIONS[i],float(row[i])) for row,i in zip(prob,prob.argmax(-1).tolist())]

def train(augment=False):
    from .scenes import dataset, GOALS
    torch.manual_seed(1256)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    engine=TactEngine(ACTIONS)
    # The third wording of every family is reserved for the evaluation set.
    words={k:list(group[:2]) for k,group in GOALS.items()}
    training=list(dataset('train'))
    weights_path=WEIGHTS
    if augment:
        from .augment import wordings,trajectories
        training=list(trajectories())
        words=wordings()
        weights_path=WEIGHTS.with_name('robust.npz')
    goals=sorted({g for group in words.values() for g in group})
    codes=engine.goals(goals)
    mean=codes.mean(0)
    table=dict(zip(goals,normalize(codes,mean)))
    print("Bound",len(goals),"train instructions",flush=True)
    def pack(split):
        x,y,ids=[],[],[]
        for c in (training if split=='train' else dataset(split)):
            w=World(c['fixture'])
            for a in c['plan']:
                vec=features(w.observe(),range_aware=augment)
                for g in (words[c['family']] if split=='train' else [c['fixture']['goal']]):
                    x.append(np.r_[table[g],np.asarray(vec,np.float32)])
                    y.append(ACTIONS.index(a));ids.append(c['id'])
                assert w.step(a)
        return torch.tensor(np.array(x)),torch.tensor(y),ids
    x,y,_=pack('train')
    vx,vy,ids=pack('dev')
    net=network(x.shape[1])
    opt=torch.optim.AdamW(net.parameters(),lr=.005,weight_decay=.003)
    weights=(torch.bincount(y,minlength=len(ACTIONS)).float().clamp_min(1)**-.45)
    best=-1
    history=[]
    for epoch in range(1,46):
        net.train()
        for sub in torch.randperm(len(x)).split(256):
            opt.zero_grad(set_to_none=True)
            batch=x[sub]
            if augment:
                # Occasionally omit the goal during training and jitter every
                # other wording. Discourage memorization of instruction IDs.
                context=batch[:,:512]
                perturbed=context+torch.randn_like(context)*.095
                context.copy_(perturbed*(torch.rand((len(sub),1))>.18))
            loss=nn.functional.cross_entropy(net(batch),y[sub],weight=weights)
            loss.backward()
            opt.step()
        with torch.no_grad():
            net.eval()
            dev=(net(vx).argmax(1)==vy)
            failures=sorted({k for k,correct in zip(ids,dev.tolist()) if not correct})
            score=len(set(ids))-len(failures)
            summary=dict(epoch=epoch,train_correct=int((net(x).argmax(1)==y).sum()),dev_correct=int(dev.sum()),dev_solved=score)
            history.append(summary)
            if score>=best:
                best=score
                selected=summary
                params={k:v.numpy().copy() for k,v in net.state_dict().items()}
                missing=failures
            if epoch%10==0:print(summary,flush=True)
    WEIGHTS.parent.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(weights_path,mean=mean,actions=ACTIONS,**params)
    scorecard=dict(seed=1256,architecture='Frozen 512-wide TACT encoder mean pooled, centered and normalized, typed sensors, 128 and 80 ReLU units, 20 actions',features=x.shape[1]-512,
             train_episodes=len(training),teacher_steps=len(y)//len(next(iter(words.values()))),examples=len(y),dev_episodes=len(set(ids)),dev_steps=len(vy),
             class_counts=Counter(ACTIONS[i] for i in y.tolist()),parameters=sum(p.numel() for p in net.parameters()),
             selected_by='most complete dev episodes, latest epoch breaks ties',selected=selected,dev_failures=missing,history=history)
    weights_path.with_suffix('.json').write_text(json.dumps(scorecard,indent=2)+'\n')
    print('selected',selected,'dev failures',missing,flush=True)
if __name__=='__main__':
    import sys
    train('--augment' in sys.argv)
