"""Assemble only the deployment payload and a separate host-side fixture."""
from pathlib import Path
import os
import hashlib
import json
import shutil
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from turtlebench.scenes import make

base = Path(os.environ["TB_BASE"]) if "TB_BASE" in os.environ else root / "deps/tb-onboard"
base.mkdir(parents=True,exist_ok=True)
disk = base / "world/computercraft/disk/42"
disk.mkdir(parents=True,exist_ok=True)
fixture, _, target = make("fuel-return","test",0)
if os.environ.get("TB_GOAL_FILE"):
    goal = Path(os.environ["TB_GOAL_FILE"]).read_text().rstrip("\r\n")
    if not goal.strip():
        raise ValueError("Empty instruction")
    fixture["goal"] = goal
(base/"fixture.json").write_text(json.dumps(fixture,indent=2)+"\n")
(base/"expected.json").write_text(json.dumps(target["state"],indent=2)+"\n")
(disk/"goal.txt").write_text(fixture["goal"])
adapter=Path(os.environ.get("TB_HEAD",root/"turtlebench/portable/adapter.f32"))
if adapter.stat().st_size!=387224 or adapter.read_bytes()[:8]!=b"TBHEAD01":
    raise ValueError("Bad adapter.f32 size or format")
shutil.copyfile(adapter,disk/"adapter.f32")
shutil.copyfile(root/"turtlebench/portable/adapter.lua",disk/"adapter.lua")
shutil.copyfile(root/"floppy/tact.lua",disk/"tact.lua")
shutil.copytree(root/"floppy/model",disk/"model",dirs_exist_ok=True)
inventory = [{"path":str(p.relative_to(disk)), "bytes":p.stat().st_size,
              "sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
              for p in sorted(disk.rglob("*")) if p.is_file()]
(base/"payload.json").write_text(json.dumps(inventory,indent=2)+"\n")

# Compile this one scanner variant inside the disposable runtime. It reads
# genuine bedrock above the surface so the measured range feature is available.
s = (root/"src/main/java/dev/crabcraft/accelerator/TreeSensorUpgrade.java").read_text()
assert s.count("state.is(Blocks.BEDROCK)")==1
s=s.replace("state.is(Blocks.BEDROCK)","(state.is(Blocks.BEDROCK) && pos.getY() < 66)")
(base/"TreeSensorUpgrade.java").write_text(s)
