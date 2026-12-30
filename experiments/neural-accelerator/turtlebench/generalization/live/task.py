"""Build one paired Harbor task, reusing V4's server and Docker grader."""
import json
import os
from pathlib import Path
import shutil
import sys

from ...mc_harbor.v4 import BENCH, digest, read
from ...world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
SUITE = 'generalization'


def deployment(paths):
    sources = ["generalization/live/agent.py", "generalization/live/task.py",
               "mc_harbor/agent.py", "mc_harbor/grade.py", "live_eval.py",
               "live/client.py", "live/startup.lua", "world.py", "beacon/case.py",
               "adapter.py", "unified.py", "tact_engine.py"]
    return {p: digest(BENCH / p) for p in [*sources, *paths.values()]}


def policies(paths):
    from ...unified import Policy
    from ...tact_engine import TactEngine
    engine = TactEngine(ACTIONS)
    return {name: Policy(weights=BENCH / path, engine=engine) for name, path in paths.items()}


def predict(policy, goal, obs):
    from ...unified import features
    scores = policy.logits([(goal, obs)])[0]
    index = int(scores.argmax())
    return (ACTIONS[index], float(scores.softmax(0)[index]),
            dict(scores=scores.tolist(), features=list(map(int, features(obs)))))


def inputs(job):
    weights, rows = job["profiles"], job["cases"]
    if not rows or not weights or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Cases and profiles must be nonempty and IDs unique")
    for p in weights.values():
        if not (BENCH / p).resolve().is_relative_to(BENCH) or not p.endswith(".npz"):
            raise ValueError("Expected checkpoint paths under turtlebench/")
    return weights, rows


def build(path):
    root = Path(os.environ["TB_MC_ROOT"]).resolve()
    job = read(path)
    paths, rows = inputs(job)
    names = sorted(paths)
    deployment(paths)
    targets = [{k: r[k] for k in ("id", "family", "fixture", "target", "flexible") if k in r}
               for r in rows]
    public = [{k: r[k] for k in ("id", "family", "fixture")} for r in rows]
    folder = root / "tasks" / SUITE
    tests, env = folder / "tests", folder / "environment"
    tests.mkdir(parents=True)
    env.mkdir()
    shutil.copyfile(path, root / "spec.json")
    (env / "Dockerfile").write_text("FROM python:3.12-slim\n")
    volume = dict(type="bind", source=str(root / "ledger"), target="/server-ledger", read_only=True)
    (env / "docker-compose.yaml").write_text(json.dumps({"services":{"main":{"volumes":[volume]}}}, indent=2))
    (folder / "task.toml").write_text(f'''schema_version = "1.4"
[metadata]
category = "minecraft"
suite = "{SUITE}"
[agent]
timeout_sec = 3600.0
[verifier]
timeout_sec = 180.0
[environment]
docker_image = "python:3.12-slim"
''')
    (folder / "instruction.md").write_text(
        "Run one fresh Minecraft turtle session per case and checkpoint. Use live readings and "
        "one primitive per decision. End with stop and submit the traces to /submission.json.\n\nCases\n"
        + compact(dict(weights=paths, profiles=names, cases=public)) + "\n")
    (tests / "targets.json").write_text(compact(dict(profiles=names, cases=targets)) + "\n")
    for file in [BENCH / "mc_harbor/grade.py", BENCH / "world.py", BENCH / "beacon/case.py"]:
        shutil.copy2(file, tests / file.name)
    script = tests / "test.sh"
    script.write_text("#!/bin/sh\nset -eu\npython /tests/grade.py\n")
    script.chmod(0o755)
    print(len(rows), 'matched cases', names, 'sessions', len(rows) * len(names))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
