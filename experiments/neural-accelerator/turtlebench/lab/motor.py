"""Causal nuisance test. Perturb local distractor features, never the command target."""
from pathlib import Path
import json
import numpy as np
import torch
from ..v8.net import Controller
from ..v8.train import motor_training
from ..v8.spatial import STATE
from ..v8.corpus import CACHE, digest, read

HERE=Path(__file__).resolve().parent
OUT=CACHE.parent/"lab"
SEEDS=(9101,9102)


def disturb(x, gen):
    # First 6 operation flags, then 6 target directions. Last 24 are four
    # properties per neighboring cell. Preserve the targeted cell exactly.
    result=x.clone()
    target=x[:,6:12].bool()
    cells=result[:,-24:].view(-1,6,4)
    mask=(torch.rand(target.shape,generator=gen)<.64) & ~target
    random_id=torch.randint(4,target.shape,generator=gen)
    replacements=torch.eye(4)[random_id]
    replacements[torch.rand(target.shape,generator=gen)<.5]=torch.tensor([1.,0,0,0])
    cells[mask]=replacements[mask]
    assert torch.equal(cells[target],x[:,-24:].view(-1,6,4)[target])
    # No build-material binding is needed to dig or move. Randomly omit
    # both material indicators. Keep all pose, previous action and slot flags.
    drop=(x[:,:2].sum(1)>0) & (torch.rand(len(x),generator=gen)<.6)
    result[drop,-33:-24]=0
    assert torch.equal(result[:,:-33],x[:,:-33])
    return result


def main():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    OUT.mkdir(exist_ok=True)
    training=read(HERE.parent/"v8/training.json")
    assert digest(CACHE/"training.npz")==training["screen"][0]["cache"]
    with np.load(CACHE/"training.npz") as f:
        data={k:torch.from_numpy(f[k]) for k in ("level","values","y")}
    assert data["values"].shape==(23464,STATE)
    for seed in SEEDS:
        x=disturb(data["values"],torch.Generator().manual_seed(seed+31))
        for kind,features in (("plain",data["values"]),("perturbed",x)):
            torch.manual_seed(seed)
            motor=Controller(64)
            log=[]
            motor_training(motor,dict(data,values=features),torch.Generator().manual_seed(seed+10),log)
            path=OUT/f"{kind}-{seed}.npz"
            np.savez_compressed(path,**{"motor."+k:v.numpy() for k,v in motor.state_dict().items()})
            info=dict(kind=kind,seed=seed,cache=training["screen"][0]["cache"],rows=len(x),
                      modified=int((features!=data["values"]).any(1).sum()),sha256=digest(path),curve=log)
            path.with_suffix(".json").write_text(json.dumps(info,sort_keys=True)+"\n")
            print(kind,seed,log[-1],flush=True)


if __name__=="__main__":
    main()
