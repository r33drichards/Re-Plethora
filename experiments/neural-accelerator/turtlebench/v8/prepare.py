"""Make bounded local batches from the released curriculum, with exact teacher checks."""
import gzip
import json
import numpy as np

from ..world import ACTIONS, World
from .corpus import CACHE, DATA, HERE, digest, read, rows
from .net import language, sensors
from .spatial import commit_state, scene, STATE


def build():
    if not __debug__:raise RuntimeError("Keep assertions enabled")
    CACHE.mkdir(exist_ok=True)
    meta=read(DATA/"manifest.json")
    assert digest(HERE/"corpus.py")==meta["generator"]
    for fn,expected in meta["files"].items():
        assert digest(DATA/fn)==expected
    codes,labels,observations,states=[],[],[],[]
    for group in rows("train"):
        start=len(observations)
        observations.extend(scene(World(f).observe()) for f in group["worlds"])
        level=group["stage"]
        for c in group["choices"]:
            opts=c["options"]
            loc=c["positions"]
            for i,f in enumerate(group["worlds"]):
                branch=i^c["inverted"]
                job=opts[branch]
                if level==0:
                    w=World(f)
                    initial=w.observe()
                    for a in c["plans"][i]:
                        bits=commit_state(job,initial,w.observe())
                        assert len(bits)==STATE
                        states.append((int(len(c["plans"][i])>2),bits,ACTIONS.index(a)))
                        assert w.step(a)
                    assert w.stopped and not w.errors
                labels.append([level+1,start+i,*group["query"],c["inverted"],branch,
                               loc[0],loc[-1],opts[0],opts[-1]])
                codes.append(c["goal"])
    for prompt in json.loads(gzip.decompress((DATA/"general.json.gz").read_bytes())):
        codes.append(prompt)
        labels.append([0]*11)
    text=language(codes).numpy().astype(np.int16)
    level,values,y=zip(*states)
    tokens,facts=sensors(observations)
    print("Commands",len(y),"requests incl. general",text.shape,"scene tokens",tokens.shape,flush=True)
    np.savez(CACHE/"training.npz",text=text,info=np.asarray(labels,np.int32),values=np.stack(values),
             level=level,y=y,objects=tokens.numpy(),counts=facts.numpy())


if __name__=="__main__":
    build()
