"""Shared training and development inputs. Neither benchmark actions nor test rewards."""
import gzip
import json

import numpy as np
import torch

from ..v5.data import digest, read, reader
from ..v6 import policy as parent
from ..v6.demos import CACHE as OLD, paths, simulator
from ..world import World
from .policy import BASE, Extension, HERE, learned, text

CACHE = HERE.parents[1] / "deps/v7-cache"
DATA = HERE / "data"
META = HERE.parent / "v6/training.json"
EPISODES = HERE.parent / "v6/episodes.jsonl.gz"


def setup():
    if not __debug__:
        raise RuntimeError("Keep verification assertions enabled")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    assert digest(parent.WEIGHTS) == BASE == read(META)["checkpoint_sha256"]
    CACHE.mkdir(exist_ok=True,parents=True)


def prior_metadata():
    meta = read(META)["training"]
    assert digest(OLD/"table.npz")==meta["table.npz"], "First regenerate the V6 cache"
    m = HERE.parent/"v5/data/manifest.json"
    assert digest(m)==meta["sources"]["manifest"]
    info = read(m)
    assert digest(HERE.parent/"training_data/v4.jsonl")==info["replay_sha256"]
    for name,expected in info["sha256"].items():
        assert digest(m.parent/name)==expected
    return meta


def legacy(part):
    if part=="dev":
        retained = read(META)["training"]["retention_probes"]
        for name in ("validation","replay"):
            for site,f,family,goals,plan,_ in paths(name):
                g = goals[0] if name=="validation" else retained[family]
                yield site,f,dict(family=family,goal=g,plan=plan),name
    else:
        with gzip.open(EPISODES,"rt") as stream:
            for name in ("train","replay"):
                for site,f,family,goals,plan,_ in paths(name):
                    row = json.loads(next(stream))
                    assert (site,goals,name,family)==(row["site"],row["base"],row["part"],row["family"])
                    yield site,f,dict(family=family,goal=goals[0],plan=plan,
                                      rewrites=goals[1:]+row["rewrites"]),name
            assert not stream.readline()


def new_cases(split):
    for row in reader(DATA/(split+".jsonl")):
        for choice in row["choices"]:
            yield row["site"],row["fixture"],choice,split


def environment(f,choice):
    return World(f) if "rule" in choice else simulator(f,choice["family"])


def steps(world, action):
    try:
        return bool(world.step(action))
    except (AssertionError,ValueError,KeyError):
        return False


class Agent:
    def __init__(self):
        self.model = parent.Policy()
        self.extension = Extension()
        self.model.head.requires_grad_(False)
        self.model.net.pending.requires_grad_(False)
        self.model.net.train()
        self.parameters = [p for n in (self.model.net,self.extension)
                           for p in n.parameters() if p.requires_grad]

    def forward(self, tactile, lexical, state):
        old = self.model.head(torch.cat([tactile,state[:,:197]],1))
        score,done,permit = learned(self.model.net,self.extension,lexical,state)
        d = parent.distance(state,self.model.support)
        return parent.combine(old,score,d,self.model.center),done,permit

    def save(self, path):
        with np.load(parent.WEIGHTS) as old:
            out = {key:old[key] for key in old.files if not key.startswith("net.")}
        for prefix,module in (("net.", self.model.net),("extension.",self.extension)):
            out.update({prefix+k:v.detach().numpy() for k,v in module.state_dict().items()})
        np.savez_compressed(path,**out)

    def load(self, path):
        with np.load(path) as a:
            for prefix,module in (("net.", self.model.net),("extension.", self.extension)):
                module.load_state_dict(parent.state_dict(module,a,prefix))


class Vocabulary:
    def __init__(self):
        with np.load(CACHE/"vocab.npz") as data:
            self.words = data["names"].tolist()
            self.tact = torch.from_numpy(data["tact"])
        self.lexical = torch.from_numpy(np.stack(list(map(text,self.words))))
        self.lookup = {g:i for i,g in enumerate(self.words)}

    def encode(self, samples):
        return torch.tensor([self.lookup[g] for g in samples],dtype=torch.long)

    def run(self, agent, ids, bits):
        return agent.forward(self.tact[ids], self.lexical[ids],bits)
