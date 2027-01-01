"""Install V10 and its frozen V9 fallback on a 7,000,000-byte CC:Tweaked disk."""
import argparse
import json
from pathlib import Path

import numpy as np

from ...v9.port import export as base
from ..jobs import frozen
from ...v9.port.export import (
    ROOT, CAPACITY, FIXTURE, bundle, charged, digest, fixture, lua, manifest, read, write,
)

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE.parent / "policy.npz"
FREEZE = HERE.parent / "freeze.json"
CASES = ("fuel", "pair2", "pair3", "spatial2", "spatial3")
SPATIAL_GOAL = "8a0333a2577e7608eaed267f3245928c575083c28a5c199cd3473eb2710b3a42"


def specification(case):
    if case == "fuel":
        return read(FIXTURE)
    assert case in CASES
    cfg = fixture(int(case[-1]))
    if case.startswith("spatial"):
        assert digest(HERE / "spatial-goal.txt") == SPATIAL_GOAL
        cfg["goal"] = (HERE / "spatial-goal.txt").read_text().strip()
    return cfg


def extend(disk, params):
    """Append the reader. The existing controller weights and slot network stay intact."""
    data = bytearray(disk["controllers.bin"])
    fields = []
    for key in sorted(params):
        if key.startswith("reader."):
            tensor = params[key]
            assert tensor.dtype == np.float32 and np.isfinite(tensor).all()
            data += tensor.astype("<f4").tobytes()
            fields.append(["spatial." + key, "<f", tensor.size])
    assert len(fields) == 5
    config = dict(reader_width=int(params["width"]), reader_tags=params["tags"].tolist(),
                  reader_vocab=json.loads(str(params["vocab"])))
    layout, suffix, rest = disk["layout.lua"].decode().rpartition("return H")
    assert suffix and not rest.strip()
    layout += "H.spatial=" + lua(config) + "\n"
    layout += "for _,v in ipairs(" + lua(fields) + ") do H.fields[#H.fields+1]=v end\nreturn H\n"
    disk["layout.lua"] = layout.encode()
    disk["controllers.bin"] = bytes(data)
    # Use the V9 module's local tokenizer, tagger, binder and quantity helpers.
    # The extension calls its saved commit function when no V10 program fits.
    source, suffix, rest = disk["program.lua"].rpartition(b"return M")
    assert suffix and not rest.strip()
    disk["program.lua"] = source + (HERE / "spatial.lua").read_bytes()


def files():
    frozen()
    disk = dict(base.files())
    with np.load(WEIGHTS, allow_pickle=False) as z:
        extend(disk, dict(z))
    if charged(disk) >= CAPACITY:
        raise ValueError("V10 exceeds the disk capacity")
    yield from sorted(disk.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path)
    parser.add_argument("--case", choices=CASES, default="fuel")
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    data = dict(files())
    cfg = specification(args.case)
    data["goal.txt"] = cfg["goal"].encode()
    assert charged(data) < CAPACITY
    receipt = manifest(data.items())
    print(f"{len(data)} files, {sum(map(len, data.values()))} raw bytes, "
          f"{charged(data)} charged, {CAPACITY - charged(data)} remaining")
    if args.check:
        assert receipt == read(HERE / "evidence" / args.case / "disk_after.json")
    if args.install:
        write(data, args.install / "world/computercraft/disk/42")
        (args.install / "payload.json").write_text(json.dumps(receipt, indent=2) + "\n")
        (args.install / "fixture.json").write_text(json.dumps(cfg, indent=2) + "\n")
    if args.zip:
        bundle(data, args.zip)


if __name__ == "__main__":
    main()
