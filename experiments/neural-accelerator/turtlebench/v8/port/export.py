"""Build a CC:Tweaked payload from the exact frozen V8 and parent checkpoints."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import numpy as np

from ...unified_port.prepare import ROOT, GOAL, FIXTURE, manifest
from ...unified_port.check import lua
from ...world import ACTIONS
from ..jobs import read
from ..net import VOCAB
from ..spatial import MATS, KEYS
from ..policy import WEIGHTS
from ...v6.policy import WEIGHTS as BASE

HERE = Path(__file__).resolve().parent
CAPACITY = 7_000_000


def controllers():
    fields, chunks = [], []
    formats = {"float32": "<f", "uint8": "B", "float64": "<d"}
    config = read(WEIGHTS.with_name("training.json"))
    for checkpoint, expected in [(BASE, config["parent"]), (WEIGHTS, config["checkpoint_sha256"])]:
        if sha256(checkpoint.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Wrong checkpoint {checkpoint}")
        with np.load(checkpoint, allow_pickle=False) as data:
            if checkpoint == BASE:
                assert data["actions"].tolist() == ACTIONS
            else:
                assert int(data["width"]) == 64 and str(data["parent"]) == config["parent"]
            for key in sorted(data):
                if key in ("width", "parent", "actions") or key.startswith("net.pending."):
                    continue
                tensor = data[key]
                raw = tensor.astype(tensor.dtype.newbyteorder("<"), copy=False).tobytes()
                fields.append([key, formats[tensor.dtype.name], tensor.size])
                chunks.append(raw)
    assert len(fields) == len({k for k, _, _ in fields})
    layout = dict(fields=fields, vocab=VOCAB, keys=list(KEYS), mats=list(MATS))
    return b"".join(chunks), ("return " + lua(layout) + "\n").encode()


def files():
    weights, layout = controllers()
    yield "controllers.bin", weights
    yield "layout.lua", layout
    # Preserve the V4 feature function without including its retired head and loader.
    previous = (ROOT / "turtlebench/unified_port/adapter.lua").read_text()
    features, sep, _ = previous.partition("-- The exporter stores")
    assert sep and "function M.features(" in features
    yield "features.lua", (features + "return M\n").encode()
    for file in ("policy.lua", "hash.lua", "general.lua", "choice.lua"):
        yield file, (HERE / file).read_bytes()
    yield "goal.txt", GOAL.read_text().strip().encode()
    yield "tact.lua", (ROOT / "floppy/tact.lua").read_bytes()
    for path in sorted((ROOT / "floppy/model").iterdir()):
        if path.is_file():
            yield "model/" + path.name, path.read_bytes()


def write(payload, disk):
    for name, data in payload.items():
        dst = disk / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as stream:
            stream.write(data)


def bundle(payload, path):
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    with ZipFile(path) as archive:
        assert {name: archive.read(name) for name in archive.namelist()} == payload


def setup(base):
    payload = dict(files())
    if sum(map(len, payload.values())) >= CAPACITY:
        raise ValueError("Exceeds custom floppy size")
    write(payload, base / "world/computercraft/disk/42")
    (base / "payload.json").write_text(json.dumps(manifest(payload.items()), indent=2)+"\n")
    assert read(FIXTURE)["goal"].encode() == payload["goal.txt"]
    (base / "fixture.json").write_bytes(FIXTURE.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path)
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    payload = dict(files())
    size = sum(map(len, payload.values()))
    print(len(payload), "files,", size, "bytes,", CAPACITY-size, "left before filesystem overhead")
    assert size < CAPACITY
    if args.install:
        setup(args.install)
    if args.zip:
        bundle(payload, args.zip)
    if args.check:
        assert read(HERE / "evidence/payload.json") == manifest(payload.items())
