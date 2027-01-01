"""Prepare the 8 MiB disk image separately from the host-only GameTest fixture."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GOAL = HERE.parent / "onboard/terse-goal.txt"
FIXTURE = HERE.parent / "speed/results/baseline/fixture.json"


def files():
    for name in ("adapter.lua", "adapter.f32"):
        yield name, (HERE / name).read_bytes()
    yield "goal.txt", GOAL.read_text().strip().encode()
    yield "tact.lua", (ROOT / "floppy/tact.lua").read_bytes()
    for file in sorted((ROOT / "floppy/model").rglob("*")):
        if file.is_file():
            yield file.relative_to(ROOT / "floppy").as_posix(), file.read_bytes()


def manifest(payload):
    return [dict(path=name, bytes=len(data), sha256=sha256(data).hexdigest())
            for name, data in sorted(payload)]


def setup(base):
    payload = list(files())
    metadata = json.loads((HERE / "adapter.json").read_text())
    if metadata["sha256"] != sha256(dict(payload)["adapter.f32"]).hexdigest():
        raise ValueError("Unexpected V4 weights")
    disk = base / "world/computercraft/disk/42"
    for name, data in payload:
        path = disk / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (base / "payload.json").write_text(json.dumps(manifest(payload), indent=2)+"\n")
    if json.loads(FIXTURE.read_text())["goal"] != GOAL.read_text().strip():
        raise ValueError("Onboard instruction changed")
    shutil.copyfile(FIXTURE, base / "fixture.json")
    shutil.copyfile(HERE / "startup.lua", base / "startup.lua")
    (base / "mode").write_text("v4\n")


if __name__ == "__main__":
    setup(Path(sys.argv[1]))
