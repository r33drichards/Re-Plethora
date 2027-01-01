"""Export the selected program reader and motor, retaining the frozen V8 fallback."""
import argparse
import json
from pathlib import Path
import numpy as np

from ...v8.port import export as base
from ...v8.port.pair import fixture
from ...v8.port.export import CAPACITY, ROOT, manifest, bundle, write, GOAL, FIXTURE, lua
from ...v8.corpus import digest, read
from ..policy import HERE as LAB

HERE=Path(__file__).resolve().parent
WEIGHTS=LAB/"champion.npz"


def files():
    report=read(LAB/"freeze.json")
    assert digest(WEIGHTS)==report["checkpoint_sha256"]
    disk=dict(base.files())
    with np.load(WEIGHTS,allow_pickle=False) as checkpoint:
        params=dict(checkpoint)
    assert str(params["mode"]) in ("ignore","program")
    assert "vocab" in params
    old=disk["controllers.bin"]
    old_layout=disk["layout.lua"].decode()
    fields=[]
    # Retain the V6/V8 layers verbatim except for a possible motor replacement.
    pos=0
    chunks=[]
    for file in (base.BASE,base.WEIGHTS):
        with np.load(file,allow_pickle=False) as z:
            for key in sorted(z):
                if key in ("width","parent","actions") or key.startswith("net.pending."):continue
                raw=old[pos:pos+z[key].nbytes]
                if key.startswith("motor.") and key in params:
                    assert params[key].shape==z[key].shape
                    raw=params[key].astype("<f4").tobytes()
                chunks.append(raw)
                pos+=len(raw)
    assert pos==len(old)
    for key in sorted(params):
        if key.startswith("reader."):
            chunks.append(params[key].astype("<f4").tobytes())
            fields.append([key,"<f",params[key].size])
    disk["controllers.bin"]=b"".join(chunks)
    config=dict(reader_width=int(params["width"]),reader_tags=params["tags"].tolist(),
                reader_vocab=json.loads(str(params["vocab"])),reader_ignore_unknown=str(params["mode"])=="ignore")
    layout=old_layout.replace("return ","local H=",1)
    layout+="for k,v in pairs("+lua(config)+") do H[k]=v end\n"
    layout+="for _,v in ipairs("+lua(fields)+") do H.fields[#H.fields+1]=v end\nreturn H\n"
    disk["layout.lua"]=layout.encode()
    policy=disk["policy.lua"].decode()
    for old,new in [('self.choice=dofile', 'self.program=dofile(path.."/program.lua")\n  self.choice=dofile'),
                    ('self.commit=self.choice.commit','self.commit=self.program.commit(self.H,self.goal,obs) or self.choice.commit')]:
        assert policy.count(old)==1
        policy=policy.replace(old,new)
    disk["policy.lua"]=policy.encode()
    disk["program.lua"]=(HERE/"program.lua").read_bytes()
    assert sum(map(len,disk.values()))<CAPACITY
    yield from sorted(disk.items())


def setup(base, pair=None):
    data=dict(files())
    cfg=fixture(pair) if pair else read(FIXTURE)
    data["goal.txt"]=cfg["goal"].encode()
    write(data, base/"world/computercraft/disk/42")
    (base/"payload.json").write_text(json.dumps(manifest(data.items()),indent=2)+"\n")
    (base/"fixture.json").write_text(json.dumps(cfg,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install",type=Path)
    parser.add_argument("--pair",type=int,choices=[2,3])
    parser.add_argument("--zip",type=Path)
    args=parser.parse_args()
    if not __debug__:raise RuntimeError("Keep assertions enabled")
    data=dict(files())
    print(len(data),"files",sum(map(len,data.values())),"bytes before filesystem charges")
    if args.install:setup(args.install,args.pair)
    if args.zip:bundle(data,args.zip)
