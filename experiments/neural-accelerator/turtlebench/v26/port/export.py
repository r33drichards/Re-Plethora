"""Install V26 and its frozen V23 fallback on a 7,000,000-byte CC:Tweaked disk."""
import argparse
import json
from pathlib import Path

import numpy as np

from ...v17.port import export as base
from ...v11.port.export import (
    ROOT, CAPACITY, bundle, charged, digest, lua, manifest, read, write,
)

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE.parent / "policy.npz"
CHALLENGER_WEIGHTS = HERE.parent / "challenger.npz"
FREEZE = HERE.parent / "freeze.json"
CASES = ("product2", "product3", "missing2", "missing3")


def specification(case):
    assert case in CASES
    # Both supported and unsupported prompts use the exact same panel.
    cfg = base.specification("boundary"+case[-1])
    cfg["goal"] = (HERE / (case[:-1]+".txt")).read_text().strip()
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
            fields.append(["arithmetic." + key, "<f", tensor.size])
    assert len(fields) == 5
    config = dict(mode=str(params["mode"]), reader_width=int(params["width"]),
                  radius=int(params["radius"]), reader_tags=params["tags"].tolist(),
                  reader_vocab=json.loads(str(params["vocab"])))
    assert config["reader_width"] % 2 == 0 and 1 <= config["radius"] <= 8
    assert params["reader.net.0.weight"].shape[1] == (2*config["radius"]+1) * (config["reader_width"]//2)
    assert params["reader.net.2.weight"].shape[0] == 4 + len(config["reader_tags"])
    layout, suffix, rest = disk["layout.lua"].decode().rpartition("return H")
    assert suffix and not rest.strip()
    layout += "H.arithmetic=" + lua(config) + "\n"
    layout += "for _,v in ipairs(" + lua(fields) + ") do H.fields[#H.fields+1]=v end\nreturn H\n"
    disk["layout.lua"] = layout.encode()
    disk["controllers.bin"] = bytes(data)
    # Keep V23's frame, scope, slot binding and quantity helpers.
    # The extension calls its saved commit function when no V26 program fits.
    source, suffix, rest = disk["program.lua"].rpartition(b"return M")
    assert suffix and not rest.strip()
    # Keep the existing region tests and optionally weight each matched cell by
    # absolute horizontal displacement. Older readers always use unit weight.
    for old,new in ((b"local function counter(obs)", b"local function counter(obs,dist)"),
                    (b"if match then n=n+1 end", b"if match then n=n+(dist and abs(cell[2]) or 1) end")):
        assert source.count(old) == 1
        source=source.replace(old,new)
    disk["program.lua"] = source + (HERE / "math.lua").read_bytes()


def candidate(weights):
    """Build a candidate for the size check or an offline challenger replay."""
    disk = dict(base.files(challenger=True))
    with np.load(weights, allow_pickle=False) as z:
        extend(disk, dict(z))
    policy = disk["policy.lua"]
    marker = b"  if self.bound then"
    assert policy.count(marker) == 1
    disk["policy.lua"] = policy.replace(marker, b"""  if self.commit.route=="abstain" then
    scores={}
    for i,action in ipairs(A.actions) do scores[i]=action=="stop" and 20 or 0 end
  elseif self.bound then""")
    disk["goal.txt"] = specification("product2")["goal"].encode()
    if charged(disk) >= CAPACITY:
        raise ValueError("V26 exceeds the disk capacity")
    return disk


def files(*, challenger=False):
    from ..jobs import frozen
    frozen()
    pins = read(FREEZE)["sha256"]
    for name in ("math.lua", "product.txt", "missing.txt"):
        if digest(HERE / name) != pins["port/"+name]:
            raise ValueError("Changed onboard input after freeze: "+name)
    weights = CHALLENGER_WEIGHTS if challenger else WEIGHTS
    yield from sorted(candidate(weights).items())


def evidence(challenger):
    return HERE / ("challenger-evidence" if challenger else "evidence")


def verify_disk(data, challenger=False):
    """Compare all policy files against hashes measured after the live tests."""
    assert manifest(data.items()) == read(evidence(challenger) / "product2" / "disk_after.json")
    assert charged(data) < CAPACITY


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path)
    parser.add_argument("--case", choices=CASES, default="product2")
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--challenger", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    data = dict(files(challenger=args.challenger))
    cfg = specification(args.case)
    data["goal.txt"] = cfg["goal"].encode()
    assert charged(data) < CAPACITY
    receipt = manifest(data.items())
    print(f"{len(data)} files, {sum(map(len, data.values()))} raw bytes, "
          f"{charged(data)} charged, {CAPACITY - charged(data)} remaining")
    if args.check:
        assert receipt == read(evidence(args.challenger) / args.case / "disk_after.json")
    if args.install:
        write(data, args.install / "world/computercraft/disk/42")
        (args.install / "payload.json").write_text(json.dumps(receipt, indent=2) + "\n")
        (args.install / "fixture.json").write_text(json.dumps(cfg, indent=2) + "\n")
    if args.zip:
        bundle(data, args.zip)


if __name__ == "__main__":
    main()
