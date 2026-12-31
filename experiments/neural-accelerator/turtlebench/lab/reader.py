"""A local semantic tagger. No task, benchmark or reference inputs."""
import re
from functools import lru_cache
import torch
from torch import nn


def words(text):
    return re.findall("[a-z0-9]+",text.lower())


def windows(vocab,text):
    seq=[0,0]+[vocab.get(w,1) for w in words(text)]+[0,0]
    return torch.tensor(seq).unfold(0,5,1)


class Reader(nn.Module):
    def __init__(self,n,width,m):
        super().__init__()
        self.embed=nn.Embedding(n,width//2,padding_idx=0)
        self.net=nn.Sequential(nn.Linear(5*width//2,width),nn.SiLU(),nn.Linear(width,m))

    def forward(self,x):
        return self.net(self.embed(x).flatten(1))


from ..v8.spatial import BUILD, WORDS, PALETTE, KEYS, scene


def compile_tags(tags):
    """Compile the learned alignment into two job slots and an integer expression.

    Syntax is deliberately limited. The caller falls back to its base policy
    when the reader does not produce a complete program.
    """
    def values(prefix,start=0,end=None):
        return [(i,t[len(prefix):]) for i,t in enumerate(tags)
                if i>=start and (end is None or i<end) and t.startswith(prefix)]
    verbs=values("a.")
    rel=values("q.")
    if len(verbs)!=2 or len(rel)!=1:
        return
    jobs=[]
    for j,(i,verb) in enumerate(verbs):
        past=min(i+11,verbs[1][0] if j==0 else len(tags))
        direction=values("d.",i+1,past)
        if not direction:
            return
        if verb=="place":
            mat=values("b.",i+1,past)
            if not mat:return
            op=2+BUILD.index(mat[0][1])
        else:
            op=int(verb=="move")
        jobs.append(6*op+WORDS.index(direction[0][1]))
    if jobs[0]==jobs[1]:return
    split,relation=rel[0]
    operands=[]
    for lo,hi in [(0,split),(split+1,len(tags))]:
        bases=values("k.",lo,hi)
        operators=values("o.",lo,hi)
        if not 1<=len(bases)<=2 or len(operators)!=len(bases)-1:
            return
        scopes=values("s.",lo,hi)
        terms=[]
        for n,(i,key) in enumerate(bases):
            if key in PALETTE:
                regions=[(abs(h-i),name) for h,name in scopes if
                         min(bases,key=lambda v:abs(h-v[0]))[0]==i]
                key+="."+(min(regions)[1] if regions else "total")
            terms.append([key,-1 if n and operators[0][1]=="sub" else 1])
        operands.append(terms)
    return dict(relation=relation,operands=operands,reverse="inv" in tags,jobs=jobs)


def execute(program,obs):
    # V8 channels are rebuilt from the raw opening rows, with material-indexed stock.
    facts={k:int(v) for k,v in zip(KEYS,scene(obs)[1],strict=True)}
    for mat in BUILD:
        facts[mat]=sum(n for _,name,n in obs["items"] if name==mat)
    a,b=[sum(facts[k]*sign for k,sign in side) for side in program["operands"]]
    truth={"gt":a>b,"lt":a<b,"eq":a==b,"ge":a>=b,"le":a<=b,"ne":a!=b}[program["relation"]]
    branch=int(not truth)^int(program["reverse"])
    return program["jobs"][branch],branch,[a,b]
