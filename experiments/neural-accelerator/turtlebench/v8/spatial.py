"""Canonical lossless recording and object tokens for the V8 controller."""
from functools import lru_cache
from hashlib import blake2s
import re

import numpy as np

from ..world import ACTIONS, HEADINGS, DIRECTIONS, block_id, compact


def features(obs):
    """Lossless, round-trippable wire representation. The nets use the decoded fields."""
    return list(compact(obs).encode("utf8"))


PALETTE=("gold_block","iron_block","diamond_block","emerald_block","stone","cobblestone")
BUILD=("bricks","glass","stone","cobblestone")
MATS=PALETTE+("bricks","glass","wheat","carrots","coal","iron_ore","gold_ore","copper_ore",
              "diamond_ore","coal_ore","grass_block","farmland","air","chest","bedrock",
              "oak_log","oak_planks","dirt","carrot","wheat_seeds")
FACETS=("total","left","right","center","near","far","west_edge","east_edge")
KEYS=("first","second","fuel","loose","inventory")+tuple(
    f"{name}.{side}" for name in PALETTE for side in FACETS)+tuple(map(str,range(13)))
WORDS=("front","right","back","left","above","below")
JOBS=tuple(f"{op} {d}" for op in ("dig","move",*BUILD) for d in WORDS)
MOVES=("start",*ACTIONS)
WIDTH=4+3+3+3+len(MATS)+4


@lru_cache(maxsize=4096)
def identity(name):
    # Known material channels plus a stable code for the full identifier and state.
    key=block_id(name)
    return [float(key==m) for m in MATS]+[b/255 for b in blake2s(name.encode(),digest_size=4).digest()]


def local(x,y,z,heading):
    front=DIRECTIONS[heading]
    right=DIRECTIONS[(heading+1)%4]
    return x*front[0]+z*front[2],y,x*right[0]+z*right[2]


def scene(obs):
    """Variable-length records. A voxel or drop at any distance remains a separate row."""
    heading=HEADINGS.index(obs["facing"])
    rows=[]
    panel=[]
    quantities={str(i):i for i in range(13)}
    quantities.update(fuel=obs["fuel"],inventory=0,loose=0)
    def add(kind,x,y,z,name,count=1,slot=0):
        f,h,r=local(x,y,z,heading)
        state=re.search(r"age=(\d+)",name)
        rows.append([float(kind==i) for i in range(4)]+
                    [x/12,y/6,z/12,f/12,h/6,r/12,count/16,slot/16,
                     (int(state[1])+1)/8 if state else 0]+identity(name))
        # These are generic count channels, never evaluated predicates.
        if kind==0 and block_id(name) in PALETTE:
            panel.append((f,r,block_id(name)))
    for x,y,z,name in obs["blocks"]:
        add(0,x,y,z,name)
    for x,y,z,name,n in obs["entities"]:
        add(1,x,y,z,name,n)
        quantities["loose"]+=n
    for slot,name,n in obs["items"]:
        add(2,0,0,0,name,n,slot)
        quantities["inventory"]+=n
        if slot<=2:
            quantities[("first","second")[slot-1]]=n
    add(3,0,-1,0,obs["floor"])
    if panel:
        fs,rs,_=zip(*panel)
        for f,r,m in panel:
            matches=(True,r<0,r>0,r==0,f==min(fs),f==max(fs),r==min(rs),r==max(rs))
            for side,present in zip(FACETS,matches,strict=True):
                k=m+"."+side
                quantities[k]=quantities.get(k,0)+int(present)
    objects=np.asarray(rows,dtype=np.float32)
    assert objects.shape[1]==WIDTH
    return objects,np.asarray([quantities.get(k,0) for k in KEYS],dtype=np.float32)


def commit_state(job,opening,obs):
    """No route plan. Relative pose, job attributes, live local cells and inventory."""
    op,direction=divmod(job,6)
    base=HEADINGS.index(opening["facing"])
    turn=(HEADINGS.index(obs["facing"])-base)%4
    xyz=[a-b for a,b in zip(obs["pos"],opening["pos"])]
    displacement=local(*xyz,base)
    slot=obs["slot"]
    inventory={s:n for s,n,c in obs["items"] if c}
    def flags(k,n):
        return [float(i==k) for i in range(n)]
    v=flags(op,6)+flags(direction,6)+flags(turn,4)+flags(slot-1,2)
    v+=flags(MOVES.index(obs["previous"]),len(MOVES))
    v+=list(displacement)+[float(any(displacement))]
    for i in (1,2):
        v+=[float(inventory.get(i)==m) for m in BUILD]
    v+=[float(op>=2 and inventory.get(slot)==BUILD[op-2])]
    cells={tuple(local(x,y,z,base)):block_id(n) for x,y,z,n in obs["blocks"]}
    cells[0,-1,0]=block_id(obs["floor"])
    for p in ((1,0,0),(0,0,1),(-1,0,0),(0,0,-1),(0,1,0),(0,-1,0)):
        m=cells.get(p,"air")
        v.extend([float(m=="air"),float(m in BUILD),float(m in ("wheat","carrots")),
                  float(m.endswith("_ore"))])
    return np.asarray(v,np.float32)


STATE=6+6+4+2+len(MOVES)+4+8+1+24
