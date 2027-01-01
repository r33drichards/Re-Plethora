"""One score vector from the request and live readings. No task ID, target, budget or verifier."""
import hashlib
import re
from pathlib import Path
from functools import lru_cache

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from .. import adapter, unified
from ..world import ACTIONS, DIRECTIONS, HEADINGS, block_id

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE / "policy.npz"
EDITS = tuple(i for i, name in enumerate(ACTIONS) if name.startswith(("dig", "place")))
assert EDITS == (6, 7, 8, 9, 10, 11) and ACTIONS[-1] == "stop"


def features(obs):
    """Keep the original 197 bits for replay compatibility, then add local facts."""
    bits = list(unified.features(obs))
    cells = {tuple(b[:3]): b[3] for b in obs["blocks"]}
    cells[(0,-1,0)] = obs["floor"]
    face = HEADINGS.index(obs["facing"])
    around = [cells.get(DIRECTIONS[(face+k)%4], "air") for k in range(4)]
    bits.extend(n != "air" for n in around)
    for name in around + [cells.get((0,1,0),"air"),obs["floor"]]:
        group = adapter.category(name)
        bits.extend(group == c for c in adapter.CATEGORIES)
        bits.extend(("age=7" in name,block_id(name)=="farmland",block_id(name)=="bedrock",
                     block_id(name)=="wheat",block_id(name)=="carrots"))
    bits.extend(face==i for i in range(4))
    count = {s:n for s,_,n in obs["items"]}
    for slot in (1,2):
        bits.extend(count.get(slot,0)>=k for k in (2,3,4,5,6,8,9))
    bits.extend(obs["fuel"]>=k for k in (1,2,3,5,8,12,20,40,100))
    assert len(bits)==NSENS
    return list(map(int,bits))


NSENS = 197+4+6*(len(adapter.CATEGORIES)+5)+4+14+9
WIDTH = 512
@lru_cache(maxsize=24576)
def words(goal):
    tokens = re.findall("[a-z0-9]+",goal.lower())
    a = np.zeros(WIDTH,dtype=np.float32)
    for token in tokens + [a+" "+b for a,b in zip(tokens,tokens[1:])]:
        h = int.from_bytes(hashlib.blake2s(token.encode(),digest_size=4).digest(),"little")
        a[h%WIDTH] += 1 if h & WIDTH else -1
    return a * (3.5 / max(float(np.linalg.norm(a)),1e-7))


class Controller(nn.Module):
    """Score each candidate from its operation, conditioning on goal and pose together."""
    def __init__(self):
        super().__init__()
        self.in_layer = nn.Linear(WIDTH+NSENS,144)
        self.mid = nn.Linear(144,96)
        self.choice = nn.Linear(96,len(ACTIONS))
        self.context = nn.Linear(WIDTH,48,bias=False)
        self.query = nn.Linear(NSENS,48)
        self.ground = nn.Linear(48,96,bias=False)
        self.permission = nn.Linear(96,len(EDITS))
        self.pending = nn.Linear(96,8)
        self.done = nn.Linear(96,1)

    def forward(self,x):
        text, state = x[:,:WIDTH],x[:,WIDTH:]
        mixed = self.context(text) * torch.tanh(self.query(state))
        h = F.relu(self.mid(F.relu(self.in_layer(x))) + self.ground(mixed))
        permit,done = self.permission(h),self.done(h)
        raw = self.choice(h)
        # Soft, learned evidence only. A low permission prediction cannot remove a command.
        logits = torch.cat([raw[:,:6],raw[:,6:12]+.35*F.logsigmoid(permit),
                            raw[:,12:-1],raw[:,-1:]+.4*done],1)
        return logits,done[:,0],permit,self.pending(h)


def distance(bits,support):
    """Hamming distance to the nearest distinct sensor reading in V4 training."""
    x = bits[:,:197]
    return (x.sum(1)[:,None]+support.sum(1)[None,:]-2*x@support.T).amin(1)


def combine(prior,learned,d,center):
    """Smooth shrinkage toward the frozen backbone near its recorded training states."""
    weight = torch.sigmoid((d-center)*1.8).unsqueeze(1)
    return prior + weight*(learned-prior)


def state_dict(model,archive,prefix):
    return {k:torch.from_numpy(archive[prefix+k].copy()) for k in model.state_dict()}


class Policy(adapter.Policy):
    """Initialize both networks from a single artifact. Reuse the TACT encoding cache."""
    def __init__(self,weights=WEIGHTS,engine=None):
        self.head = adapter.network(709)
        self.engine = engine or adapter.TactEngine(ACTIONS)
        self.cache = {}
        self.net = Controller()
        with np.load(weights,allow_pickle=False) as a:
            assert a["actions"].tolist()==ACTIONS
            self.center = float(a["center"])
            self.support = torch.from_numpy(np.unpackbits(a["support"],axis=1,count=197).astype("float32"))
            self.mean = a["mean"].copy()
            self.head.load_state_dict(state_dict(self.head,a,"prior."))
            self.net.load_state_dict(state_dict(self.net,a,"net."))
        self.head.eval()
        self.net.eval()

    @torch.inference_mode()
    def logits(self,data):
        goals,obs = zip(*data)
        g = torch.from_numpy(self.encode(goals))
        bits = torch.tensor([features(o) for o in obs],dtype=torch.float32)
        text = torch.from_numpy(np.stack([words(goal) for goal in goals]))
        prior = self.head(torch.cat([g,bits[:,:197]],1))
        scores,_,_,_ = self.net(torch.cat([text,bits],1))
        return combine(prior,scores,distance(bits,self.support),self.center)

    def decide(self,data):
        probs = self.logits(data).softmax(-1)
        return [(ACTIONS[i],float(p[i])) for p,i in zip(probs,probs.argmax(-1).tolist())]
