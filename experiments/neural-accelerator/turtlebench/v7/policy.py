"""V7. One primitive from the request and current observable facts.

There is no task classifier, constraint parser, reference route or action mask.
The learned residual starts at zero, preserving the entire V6 policy at step 0.
"""
from functools import lru_cache
from pathlib import Path
import re

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from ..v6 import policy as parent
from ..world import ACTIONS, DIRECTIONS, HEADINGS, add, block_id

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE / "policy.npz"
BASE = "edf983a90e07084f49c907d1ee63954b934970f69cb9f4b54c307822cd0d5a47"
NSENS = 530

# General English and Minecraft vocabulary. These groups mark words,
# never a required action. Retain the parent's unigrams and ordered bigrams.
CONCEPTS = """
mine dig cut break chip extract excavate remove bore knock
harvest reap gather collect pick
fell chop strip timber tree trunk log logs wood
tunnel corridor passage path row lane
build construct make add erect fill place install put set lay
plant replant sow seed seeds reseed
walk go move travel step advance fly glide shift enter
up above higher raise climb ascend overhead ceiling roof upwards
down below lower descend underneath under beneath floor ground downward
forward ahead front straight
back backward behind rear backwards
left westward
right eastward
turn rotate face look aim facing point
north
south
east
west
stop wait halt park stay remain finish done end
return restore original home starting start launch initial
only just single solely
all every entire everything whole completely full
first nearest closest next adjacent immediately
last far farthest final furthest
empty air clear gap spaces opening vacant holes hole
blocked obstacle wall solid occupied barrier
if when unless whenever
otherwise else instead
both each
and then afterwards after
before until
without not never no don avoid cannot
keep leave spare preserve protect intact untouched alone undisturbed
exactly precisely
enough reserve remaining sufficient
more greater least
less fewer most
fuel range energy
coal charcoal
refuel burn consume
drop deposit store unload deliver send transfer hand
take retrieve pull fetch withdraw suck
chest depot supply container
select switch choose equip slot active
inventory cargo stack load items
stone cobblestone rock
dirt soil
brick bricks
glass pane glaze
planks plank board boards
wooden oak spruce birch mangrove
wheat
carrot carrots
ripe mature grown ready
crop crops farm farmland
leaves foliage
ore ores mineral minerals
iron
gold golden
copper
diamond
emerald
bedrock endcap unbreakable
beacon
block blocks
column pillar tower
bridge platform
height high level
position pose location
heading direction orientation
across side horizontal
top upper
bottom lowest base
middle center centre
sides
marker marked
other second alternate
currently current now
zero 0 none
one 1 once
two 2 twice
three 3
four 4
five 5
six 6
seven 7
eight 8
nine 9
ten 10
""".strip().splitlines()
VOCAB = tuple(frozenset(s.split()) for s in CONCEPTS)
NTEXT = parent.WIDTH + len(VOCAB)
MATERIALS = ("stone", "cobblestone", "dirt", "bricks", "glass", "oak_planks",
             "spruce_planks", "iron_ore", "gold_ore", "coal_ore", "copper_ore",
             "diamond_ore", "wheat_seeds", "carrot", "coal", "charcoal")


def features(obs):
    """330 inherited bits and 200 new binary readings. No target fields."""
    bits = parent.features(obs)
    cells = {tuple(b[:3]): b[3] for b in obs["blocks"]}
    cells[0,-1,0] = obs["floor"]
    face = HEADINGS.index(obs["facing"])
    front = DIRECTIONS[face]
    up, down = (0,1,0), (0,-1,0)
    items = {s:(name,n) for s,name,n in obs["items"]}
    dirs = [DIRECTIONS[(face+j)%4] for j in range(4)] + [up,down]
    names = [block_id(cells.get(p,"air")) for p in dirs]
    names += [items.get(i,("",0))[0] for i in (1,2)]
    for value in names:
        bits.extend(int(value==m) for m in MATERIALS)
    # Horizontal, crop and vertical context beyond the adjacent cell.
    for k in range(1,7):
        p = add((0,0,0),front,k)
        ahead = cells.get(p,"air")
        below = cells.get(add(p,down),"air")
        above = cells.get(add(p,up),"air")
        vertical = cells.get((0,k,0),"air")
        bits.extend(map(int,(
            ahead=="air", block_id(ahead).endswith("_ore"), ahead=="bedrock",
            below=="air", "age=7" in below, "age=7" in ahead,
            above!="air",block_id(vertical).endswith("_log"))))
    for n in (items.get(1,("",0))[1], items.get(2,("",0))[1], obs["fuel"],
              abs(obs["pos"][0])+abs(obs["pos"][2])):
        bits.extend(int(n==j) for j in range(6))
    assert len(bits)==NSENS
    return bits


@lru_cache(maxsize=24576)
def text(goal):
    tokens = set(re.findall(r"[a-z0-9]+",goal.lower()))
    v = np.asarray([bool(t & tokens) for t in VOCAB],np.float32)
    return np.concatenate((parent.words(goal),v))


class Extension(nn.Module):
    def __init__(self):
        super().__init__()
        self.query = nn.Linear(NTEXT,96)
        self.state = nn.Linear(NSENS,96)
        self.merge = nn.Linear(96,80)
        self.readout = nn.Linear(80,len(ACTIONS))
        nn.init.zeros_(self.readout.weight)
        nn.init.zeros_(self.readout.bias)

    def forward(self, x, bits):
        q, s = self.query(x), self.state(bits)
        return self.readout(F.silu(self.merge(F.silu(q+s+q*torch.tanh(s)))))


def learned(net, extension, goals, bits):
    base = torch.cat((goals[:,:parent.WIDTH],bits[:,:parent.NSENS]),1)
    score, done, permit, _ = net(base)
    return score + extension(goals,bits), done, permit


class Policy(parent.Policy):
    """The frozen TACT/V4 branch uses exactly the V6 support and blend."""
    def __init__(self,weights=WEIGHTS,engine=None):
        super().__init__(weights=weights,engine=engine)
        self.extension = Extension()
        with np.load(weights,allow_pickle=False) as a:
            self.extension.load_state_dict(parent.state_dict(self.extension,a,"extension."))
        self.extension.eval()

    @torch.inference_mode()
    def logits(self, data):
        goals, obs = zip(*data)
        bits = torch.tensor([features(o) for o in obs],dtype=torch.float32)
        tact = torch.from_numpy(self.encode(goals))
        lexical = torch.from_numpy(np.stack([text(g) for g in goals]))
        prior = self.head(torch.cat([tact,bits[:,:197]],1))
        scores = learned(self.net,self.extension,lexical,bits)[0]
        return parent.combine(prior,scores,parent.distance(bits,self.support),self.center)
