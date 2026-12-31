"""Install V17 and its frozen V14 fallback on a 7,000,000-byte CC:Tweaked disk."""
import argparse
import json
from pathlib import Path

import numpy as np

from ...v11.port import export as base
from ...v11.port.export import (
    ROOT, CAPACITY, FIXTURE, bundle, charged, digest, fixture, lua, manifest, read, write,
)

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE.parent / "policy.npz"
CHALLENGER_WEIGHTS = HERE.parent / "challenger.npz"
FREEZE = HERE.parent / "freeze.json"
CASES = ("fuel", "boundary2", "boundary3")
BOUNDARY_GOAL = "7b33bf8a77ca6af3fe0971266aff3b6691bb19862dbadd49f58ceb1fada82201"


def specification(case):
    if case == "fuel":
        return read(FIXTURE)
    assert case in CASES
    count = int(case[-1])
    cfg = fixture(count)
    # Keep three gold and seven stone blocks in both displays. Trade near
    # center for far right. Only the two cells change, never the goal.
    cfg["blocks"].extend([[x,0,-5,"gold_block" if x==1 and count==2 else "stone"]
                          for x in range(-2,3)])
    assert digest(HERE / "boundary-goal.txt") == BOUNDARY_GOAL
    cfg["goal"] = (HERE / "boundary-goal.txt").read_text().strip()
    return cfg


def extend(disk, params):
    """Append the reader. The existing controller weights and slot network stay intact."""
    data = bytearray(disk["controllers.bin"])
    fields = []
    for key in sorted(params):
        if key.startswith(("reader.", "slot.")):
            tensor = params[key]
            assert tensor.dtype == np.float32 and np.isfinite(tensor).all()
            data += tensor.astype("<f4").tobytes()
            fields.append(["framed." + key, "<f", tensor.size])
    assert len(fields) == 9
    config = dict(mode=str(params["mode"]), reader_width=int(params["width"]),
                  radius=int(params["radius"]), reader_tags=params["tags"].tolist(),
                  reader_vocab=json.loads(str(params["vocab"])))
    assert config["reader_width"] % 2 == 0 and config["radius"] in (2,3,4)
    assert params["reader.net.0.weight"].shape[1] == (2*config["radius"]+1) * (config["reader_width"]//2)
    assert params["reader.net.2.weight"].shape[0] == 4 + len(config["reader_tags"])
    layout, suffix, rest = disk["layout.lua"].decode().rpartition("return H")
    assert suffix and not rest.strip()
    layout += "H.framed=" + lua(config) + "\n"
    layout += "for _,v in ipairs(" + lua(fields) + ") do H.fields[#H.fields+1]=v end\nreturn H\n"
    disk["layout.lua"] = layout.encode()
    disk["controllers.bin"] = bytes(data)
    # Keep V14's scope, operand, slot binding and quantity helpers.
    # The extension calls its saved commit function when no V17 program fits.
    source, suffix, rest = disk["program.lua"].rpartition(b"return M")
    assert suffix and not rest.strip()
    disk["program.lua"] = source + (HERE / "frame.lua").read_bytes()


def candidate(weights):
    """Build a candidate for the size check or an offline challenger replay."""
    disk = dict(base.files(challenger=True))
    with np.load(weights, allow_pickle=False) as z:
        extend(disk, dict(z))
    if charged(disk) >= CAPACITY:
        raise ValueError("V17 exceeds the disk capacity")
    return disk


def files(*, challenger=False):
    from ..jobs import frozen
    frozen()
    pins = read(FREEZE)["sha256"]
    for name in ("frame.lua", "boundary-goal.txt"):
        if digest(HERE / name) != pins["port/"+name]:
            raise ValueError("Changed onboard input after freeze: "+name)
    weights = CHALLENGER_WEIGHTS if challenger else WEIGHTS
    yield from sorted(candidate(weights).items())


def evidence(challenger):
    return HERE / ("challenger-evidence" if challenger else "evidence")


def verify_disk(data, challenger=False):
    """Compare all policy files against hashes measured after the live tests."""
    case = "boundary2" if challenger else "fuel"
    tested = dict(data)
    tested["goal.txt"] = specification(case)["goal"].encode()
    assert manifest(tested.items()) == read(evidence(challenger) / case / "disk_after.json")
    assert data["goal.txt"] == specification("fuel")["goal"].encode()
    assert charged(data) < CAPACITY


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path)
    parser.add_argument("--case", choices=CASES, default="fuel")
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
        if args.case == "fuel":
            verify_disk(data, args.challenger)
        else:
            assert receipt == read(evidence(args.challenger) / args.case / "disk_after.json")
    if args.install:
        write(data, args.install / "world/computercraft/disk/42")
        (args.install / "payload.json").write_text(json.dumps(receipt, indent=2) + "\n")
        (args.install / "fixture.json").write_text(json.dumps(cfg, indent=2) + "\n")
    if args.zip:
        bundle(data, args.zip)


if __name__ == "__main__":
    main()
