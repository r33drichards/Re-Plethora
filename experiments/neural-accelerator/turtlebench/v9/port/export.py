"""Install the frozen V9 controller, slot reader and TACT encoder on a CC disk."""
import argparse
import json
from pathlib import Path

import numpy as np

from ...v8.corpus import digest, read
from ...v8.port import export as base
from ...v8.port.export import CAPACITY, FIXTURE, ROOT, bundle, lua, manifest, write
from ...v8.port.pair import fixture
from ..jobs import frozen

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE.parent / "policy.npz"
FREEZE = HERE.parent / "freeze.json"


def charged(payload):
    """CC filesystem minimum 500 bytes per file or directory. Exclude the root."""
    dirs = {d for name in payload for d in Path(name).parents if d != Path(".")}
    return sum(max(len(v), 500) for v in payload.values()) + len(dirs) * 500


def controllers(disk, params):
    """Keep frozen V6 and V8 arrays, replace the motor and append the two new networks."""
    assert str(params["mode"]) == "ignore"
    layout = disk["layout.lua"].decode()
    data = bytearray(disk["controllers.bin"])
    pos = 0
    replaced = set()
    for checkpoint in (base.BASE, base.WEIGHTS):
        with np.load(checkpoint, allow_pickle=False) as z:
            for key in sorted(z):
                if key in ("width", "parent", "actions") or key.startswith("net.pending."):
                    continue
                arr = z[key]
                if key.startswith("motor."):
                    tensor = params[key]
                    assert arr.shape == tensor.shape and tensor.dtype == arr.dtype == np.float32
                    data[pos:pos+arr.nbytes] = tensor.astype("<f4").tobytes()
                    replaced.add(key)
                pos += arr.nbytes
    assert pos == len(data) and replaced == {k for k in params if k.startswith("motor.")}
    fields = []
    for name in sorted(params):
        if name.startswith(("reader.", "slot.")):
            tensor = params[name]
            assert tensor.dtype == np.float32 and np.isfinite(tensor).all()
            data += tensor.astype("<f4").tobytes()
            fields.append([name, "<f", tensor.size])
    config = dict(reader_width=int(params["width"]), reader_tags=params["tags"].tolist(),
                  reader_vocab=json.loads(str(params["vocab"])))
    assert layout.startswith("return ")
    layout = layout.replace("return ", "local H=", 1)
    layout += "for k,v in pairs(" + lua(config) + ") do H[k]=v end\n"
    layout += "for _,v in ipairs(" + lua(fields) + ") do H.fields[#H.fields+1]=v end\nreturn H\n"
    disk["layout.lua"] = layout.encode()
    disk["controllers.bin"] = bytes(data)


def files():
    frozen()  # Verify the checkpoint and Python policy against the selection record.
    disk = dict(base.files())
    with np.load(WEIGHTS, allow_pickle=False) as checkpoint:
        controllers(disk, dict(checkpoint))
    policy = disk["policy.lua"].decode()
    for old, new in [
        ("self.choice=dofile", 'self.program=dofile(path.."/program.lua")\n  self.choice=dofile'),
        ("self.commit=self.choice.commit", "self.commit=self.program.commit(self.H,self.goal,obs) or self.choice.commit"),
    ]:
        assert policy.count(old) == 1
        policy = policy.replace(old, new)
    disk["policy.lua"] = policy.encode()
    disk["program.lua"] = (HERE / "program.lua").read_bytes()
    if charged(disk) >= CAPACITY:
        raise ValueError("V9 exceeds the custom disk capacity")
    yield from sorted(disk.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path)
    parser.add_argument("--pair", type=int, choices=[2, 3])
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    data = dict(files())
    cfg = fixture(args.pair) if args.pair else read(FIXTURE)
    data["goal.txt"] = cfg["goal"].encode()
    assert charged(data) < CAPACITY
    receipt = manifest(data.items())
    print(f"{len(data)} files, {sum(map(len, data.values()))} raw bytes, "
          f"{charged(data)} charged, {CAPACITY - charged(data)} remaining")
    if args.check:
        case = f"pair{args.pair}" if args.pair else "fuel"
        assert receipt == read(HERE / "evidence" / case / "disk_after.json")
    if args.install:
        write(data, args.install / "world/computercraft/disk/42")
        (args.install / "payload.json").write_text(json.dumps(receipt, indent=2) + "\n")
        (args.install / "fixture.json").write_text(json.dumps(cfg, indent=2) + "\n")
    if args.zip:
        bundle(data, args.zip)


if __name__ == "__main__":
    main()
