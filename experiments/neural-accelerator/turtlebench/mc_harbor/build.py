"""Materialize live Harbor tasks for one disposable GameTest run."""
import json
import os
import shutil
import sys
from pathlib import Path

from ..beacon.case import case
from ..scenes import dataset
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent


def groups(extended=True):
    rows = list(dataset("test"))
    primary = [r for r in rows if r["id"].endswith("-00")]
    primary += [r for r in rows if r["id"].endswith("-01")
                and r["family"] in {"fuel-return", "ore", "wheat", "beacon", "blocked"}]
    suites = {
        "selected": (primary, ["v3"]),
        "remaining": ([r for r in rows if r not in primary], ["v3"]),
        "construction": ([case()], ["reference", "v3", "specialist"]),
    }
    if extended:
        from .extra import extra_groups
        suites.update(extra_groups())
    return suites


def main():
    root = Path(os.environ["TB_MC_ROOT"]).resolve()
    if any(name in ("build-v4", "general-1", "general-2", "control-v4") for name in sys.argv[1:]):
        from .v4 import suites
        batches = suites()
    else:
        extended = len(sys.argv) == 1 or any(name.startswith("extra") for name in sys.argv[1:])
        batches = groups(extended=extended)
    for name, (rows, profiles) in batches.items():
        if len(sys.argv) > 1 and name not in sys.argv[1:]:
            continue
        # One trial per group. Keep command lists out of the model's prompt.
        path = root / "tasks" / name
        for sub in ("tests", "environment"):
            (path / sub).mkdir(parents=True, exist_ok=True)
        (path / "environment/Dockerfile").write_text("FROM python:3.12-slim\n")
        compose = {"services": {"main": {"volumes": [{
            "type": "bind", "source": str(root / "ledger"),
            "target": "/server-ledger", "read_only": True
        }]}}}
        (path / "environment/docker-compose.yaml").write_text(json.dumps(compose, indent=2))
        (path / "task.toml").write_text(f'''schema_version = "1.4"
[metadata]
category = "minecraft"
suite = "{name}"
[agent]
timeout_sec = 3600.0
[verifier]
timeout_sec = 180.0
[environment]
docker_image = "python:3.12-slim"
''')
        public = [{k: r[k] for k in ("id", "family", "fixture")} for r in rows]
        intro = ("Work in the disposable Minecraft GameTest. Start a fresh turtle per case and profile. "
                 "Choose one action at a time from the actual readings, then terminate with stop. "
                 "Use the fixture's decision budget. Preserve other blocks and cargo. "
                 "Positive axes are east, up and south. The floor is grass at Y=-1. "
                 "Record decisions and session IDs in /submission.json.\n"
                 "Available actions: " + ", ".join(ACTIONS) + "\n\nCases\n")
        (path / "instruction.md").write_text(
            intro + compact(dict(profiles=profiles, cases=public)) + "\n")
        targets = [{k: r[k] for k in ("id", "family", "fixture", "target", "flexible") if k in r}
                   for r in rows]
        (path / "tests/targets.json").write_text(
            compact(dict(profiles=profiles, cases=targets)) + "\n")
        for file in [HERE / "grade.py", HERE.parent / "beacon/case.py", HERE.parent / "world.py"]:
            shutil.copy2(file, path / "tests" / file.name)
        script = path / "tests/test.sh"
        script.write_text("#!/bin/sh\nset -eu\npython /tests/grade.py\n")
        script.chmod(0o755)
        print(name, len(rows), "cases", profiles)


if __name__ == "__main__":
    main()
