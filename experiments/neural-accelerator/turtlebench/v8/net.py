"""V8 learned instruction, spatial decision and execution modules.

No rule, reference route, task family or benchmark identifiers are inputs.
The tokenizer folds common synonyms but never picks a job or a truth value.
"""
import re

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from ..world import ACTIONS
from .spatial import KEYS, STATE, WIDTH

# A small task vocabulary. Retain sequence order, including negation.
GROUPS="""
dig cut mine extract harvest fell chop gather clear remove break take pick collect reap bore excavate
move step travel walk go glide advance shift fly head proceed hop
place put set add install build lay erect fit construct make
front ahead forward forwards forwardly straight facing
behind back rear backward backwards
right rightward east
left leftward west
above up upward upwards overhead top ceiling
below down downward downwards beneath underneath underfoot floor
brick bricks brickwork
glass
stone
cobblestone cobble
ore mineral rock ores
wheat crop crops plant grain
if
when whenever provided assuming
unless
not no
false fails failed failure failing
true yes holds success succeeds satisfied
otherwise else
test check decide determine
is are has contains
exceeds greater higher larger bigger more over
less fewer smaller lower under
equal equals exactly matches same
than
then
that
condition
and
both
whether
every
other
in
on
of
the
one 1
two 2
three 3
four 4
five 5
six 6
seven 7
eight 8
nine 9
ten 10
zero 0
slot slots
first
second
count number size quantity amount many total
stack stacks
items item units
gold golden
iron
diamond
emerald
nearest closest near
far farthest furthest
middle center centre central
leftmost
rightmost
row line lane strip
column
blocks
block
square cell space
single once
direction
heading orientation
backtrack return
original starting initial
stay remain
restore
only
again
you
your
stop finish end
all
replant
fuel
chest
deposit
until
through
without
""".strip().splitlines()
VOCAB={word:i+2 for i,s in enumerate(GROUPS) for word in s.split()}
LIMIT=80
ROUTES=("general","direct","conditional")


def tokenize(goal):
    terms=re.findall("[a-z0-9]+",goal.lower())
    return [VOCAB.get(t,1) for t in terms]


def language(goals):
    codes=[tokenize(g) for g in goals]
    width=max(2,max(map(len,codes)))
    return torch.tensor([row+[0]*(width-len(row)) for row in codes],dtype=torch.long)


class Controller(nn.Module):
    """Trained exclusively from direct job trajectories, including the stop action."""
    def __init__(self,width):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(STATE,width),nn.SiLU(),nn.Linear(width,width),
                               nn.SiLU(),nn.Linear(width,len(ACTIONS)))

    def forward(self,x):
        return self.net(x)


class Decision(nn.Module):
    def __init__(self,width):
        super().__init__()
        d=width//2
        self.words=nn.Embedding(len(GROUPS)+2,d,padding_idx=0)
        self.span=nn.Linear(3*d,width)
        self.command=nn.Linear(width,7)
        self.direction=nn.Linear(width,6)
        self.encode=nn.Conv1d(d,width,5,padding=2)
        self.summary=nn.Sequential(nn.Linear(2*width,width),nn.SiLU())
        self.route=nn.Linear(width,3)
        self.attribute=nn.Linear(width,2*len(KEYS))
        self.relation=nn.Linear(width,3)
        self.reverse=nn.Linear(width,2)
        self.test=nn.Sequential(nn.Linear(3,width),nn.SiLU(),nn.Linear(width,3))
        self.sensor=nn.Linear(WIDTH,width)
        self.focus=nn.Linear(width,width)
        self.fuse=nn.Sequential(nn.Linear(width,width),nn.SiLU(),nn.Linear(width,1))

    def parse(self,ids):
        x=self.words(ids)
        size=ids.size(1)
        # Two right contexts for each possible span start. No verb lookup table.
        sums=F.pad(x,(0,0,1,6)).cumsum(1)
        at=sums[:,1:size+1]
        near=sums[:,4:size+4]-at
        far=sums[:,7:size+7]-sums[:,4:size+4]
        span=F.silu(self.span(torch.cat((x,near,far),2)))
        words=F.silu(self.encode(x.transpose(1,2)))
        words=words.masked_fill(ids[:,None]==0,0.)
        pooled=torch.cat((words.amax(2).clamp_min(0),words.sum(2)/ids.ne(0).sum(1,keepdim=True).clamp_min(1).sqrt()),1)
        text=self.summary(pooled)
        return dict(context=text,route=self.route(text),verb=self.command(span),direction=self.direction(span),
                    operands=self.attribute(text).reshape(-1,2,len(KEYS)),relation=self.relation(text),
                    inverse=self.reverse(text))

    def reason(self,parts,objects,facts):
        # Attention sees one continuous position and material token per object.
        encoded=F.silu(self.sensor(objects))
        attention=(encoded*self.focus(parts["context"])[:,None]).sum(-1)/encoded.size(-1)**.5
        attention=attention.masked_fill(objects[:,:,:4].sum(-1)==0,-1e4).softmax(1)
        pool=(attention[:,:,None]*encoded).sum(1)
        residual=self.fuse(pool*parts["context"].tanh()).squeeze(1)
        # Learned queries can read raw inventory counts and spatial histograms.
        operands=parts["operands"].softmax(-1)
        a,b=(operands*facts[:,None]).sum(-1).unbind(1)
        delta=(a-b).clamp(-12,12)
        tests=self.test(torch.stack([delta,delta.abs(),(a+b).clamp_max(30)/10],1))
        comp=(tests*parts["relation"].softmax(-1)).sum(1)
        inverted=parts["inverse"].softmax(-1)[:,1]
        return (1-2*inverted)*(comp+residual),tests,attention


def classify(parts,decision,ids):
    prob=parts["route"].softmax(1)
    route=prob.argmax(1)
    # Defer uncertain short requests to V6. Multi-step jobs share many verbs.
    route=torch.where((route==1)&(prob[:,1]<.97),0,route)
    logits=parts["verb"]
    score=(torch.logsumexp(logits[:,:,1:],2)-logits[:,:,0]).masked_fill(ids==0,-1e6)
    positions=score.topk(2,dim=1).indices.sort(1).values
    positions=torch.where((route==1)[:,None],score.argmax(1,keepdim=True),positions)
    jobs=(logits[:,:,1:].argmax(2)*6+parts["direction"].argmax(2)).gather(1,positions)
    branch=((decision<0)&(route==2)).long()
    selected=jobs.gather(1,branch[:,None])[:,0]
    return route,selected,jobs,branch


def sensors(items):
    longest=max(len(x[0]) for x in items)
    batch=np.zeros((len(items),longest,WIDTH),np.float32)
    for i,(tokens,_) in enumerate(items):
        batch[i,:len(tokens)]=tokens
    return torch.from_numpy(batch),torch.from_numpy(np.stack([x[1] for x in items]))
