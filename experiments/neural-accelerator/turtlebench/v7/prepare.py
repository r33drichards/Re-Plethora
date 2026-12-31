"""Cache only supervised trajectories and training/development embeddings."""
import argparse
import json

import numpy as np

from ..v5.prepare import permitted
from ..v6 import policy as parent
from ..world import ACTIONS
from .common import (CACHE, DATA, OLD, digest, environment, legacy, new_cases,
                     prior_metadata, read, setup)
from .policy import features


def sft(name, records):
    state, labels, legal, episodes, texts, strata, weights = [], [], [], [], [], [], []
    for site,f,c,part in records:
        w = environment(f,c)
        names = [c["goal"]]+c["rewrites"]
        length = len(c["plan"])
        assert length>0 and c["plan"][-1]=="stop"
        for a in c["plan"]:
            labels.append(ACTIONS.index(a))
            legal.append(permitted(w))
            assert legal[-1][labels[-1]], (site,a)
            state.append(features(w.observe()))
            episodes.append(len(texts))
            strata.append(0 if name=="rules" else 1 if part=="train" else 2)
            weights.append((4/length)**.40)
            assert w.step(a), (site,a)
        assert w.stopped and not w.errors
        texts.append(names)
    np.savez(CACHE/(name+".npz"),x=np.asarray(state,np.uint8),y=labels,legal=legal,
             stratum=strata,weight=np.asarray(weights,np.float32),episode=episodes)
    (CACHE/(name+".json")).write_text(json.dumps(texts)+"\n")
    print(name,len(texts),"episodes",len(state),"decisions",flush=True)


def encode():
    info = read(DATA/"manifest.json")
    for k,h in info["files"].items():
        assert digest(DATA/k)==h
    requested = set()
    for split in ("train","layout","rule"):
        for _,_,c,_ in new_cases(split):
            requested.update([c["goal"],*c["rewrites"]])
    with np.load(OLD/"table.npz",allow_pickle=False) as data:
        old = dict(zip(data["names"].tolist(),data["tact"]))
    goals = sorted(requested-set(old))
    prior = parent.Policy()
    assert max(len(prior.engine.tokenizer.request(g)) for g in goals)<=256
    for k in range(0,len(goals),96):
        prior.encode(goals[k:k+96])
        if k%960==0:
            print("New TACT instructions",k,len(goals),flush=True)
    old.update(prior.cache)
    names = sorted(old)
    np.savez(CACHE/"vocab.npz",names=names,tact=np.stack([old[g] for g in names]))
    print("Vocabulary",len(names),"requests",flush=True)


if __name__=="__main__":
    setup()
    prior_metadata()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("parts",nargs="+",choices=("legacy","rules","encode"))
    for part in p.parse_args().parts:
        if part=="legacy":
            sft("legacy",legacy("train"))
        elif part=="rules":
            sft("rules",new_cases("train"))
        else:
            encode()
