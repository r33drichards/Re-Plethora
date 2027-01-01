"""Harbor tasks for free-form JSON tool generation on V4's exact fixtures."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys

from ..mc_harbor import v4
from ..world import compact

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
NAMES = ("build-json", "json-1", "json-2")
CONTROL = "control-json"


def suites():
    source = v4.suites()
    return {k: (source[src][0], ["json"])
            for k, src in zip((*NAMES, CONTROL), (*v4.NAMES, v4.CONTROL), strict=True)}


def sources():
    paths = [BENCH / s for s in (
        "primitive.py", "json_policy.py", "tact_engine.py", "world.py", "live_eval.py",
        "live/startup.lua", "live/client.py", "beacon/case.py",
        "mc_harbor/grade.py", "json_harbor/agent.py", "json_harbor/verify.py")]
    return {str(p.relative_to(BENCH)): sha256(p.read_bytes()).hexdigest() for p in paths}


def targets(spec):
    rows, profiles = spec
    cases = [{k: r[k] for k in ("id", "family", "fixture", "target", "flexible") if k in r}
             for r in rows]
    return compact(dict(profiles=profiles, cases=cases))+"\n"


def main():
    name = sys.argv[1]
    spec = suites()[name]
    path = Path(os.environ["TB_MC_ROOT"]).resolve() / "tasks" / name
    for sub in ("environment", "tests"):
        (path / sub).mkdir(parents=True, exist_ok=True)
    files = (BENCH/"mc_harbor/grade.py", BENCH/"beacon/case.py", BENCH/"world.py",
             BENCH/"primitive.py", HERE/"verify.py")
    for file in files:
        shutil.copy2(file, path/"tests"/file.name)
    (path/"tests/targets.json").write_text(targets(spec))
    script = path/"tests/test.sh"
    script.write_text("#!/bin/sh\nset -eu\npython /tests/verify.py\n")
    script.chmod(0o755)
    (path/"environment/Dockerfile").write_text("FROM python:3.12-slim\n")
    volume = dict(type="bind", source=str(path.parents[1]/"ledger"),
                  target="/server-ledger", read_only=True)
    (path/"environment/docker-compose.yaml").write_text(json.dumps(
        dict(services=dict(main=dict(volumes=[volume]))), indent=2))
    (path/"task.toml").write_text(f'''schema_version = "1.4"
[metadata]
category = "minecraft"
suite = "{name}"
[agent]
timeout_sec = 7200.0
[verifier]
timeout_sec = 300.0
[environment]
docker_image = "python:3.12-slim"
''')
    public = [{k: r[k] for k in ("id", "family", "fixture")} for r in spec[0]]
    intro = ("Use one fresh CC turtle per case. Read the current observations, generate exactly "
             "one JSON tool call, and execute it if valid. End after stop, failure or rejection. "
             "Respect the decision budget. Save every generation to /submission.json.\n\nCases\n")
    (path/"instruction.md").write_text(intro + compact(public) + "\n")
    print(name, len(public), "live cases")


if __name__ == "__main__":
    main()
