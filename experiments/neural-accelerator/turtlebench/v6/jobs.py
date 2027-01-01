"""Assign the same scenes to V4–V6 and build Harbor jobs for fresh GameTest worlds."""

import argparse
import json
import os
from pathlib import Path
import shutil

from ..generalization.live.task import SUITE, deployment as base_deployment
from ..mc_harbor.v4 import BENCH, digest, read
from ..v5.jobs import BENCHMARK, datasets as historical
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
SEALED = HERE / "sealed/benchmark.json"
PROFILES = {"v4": "models/unified.npz", "v5": "v5/policy.npz", "v6": "v6/policy.npz"}
WORLDS = range(5)
ORIGINAL_HASHES = {
    "v4": "903f1c4c7b04f4d1744123893134f4f947e10241aa79ebf826d498f7087ded98",
    "v5": "76556a1b8ccf465a8ed36562962986e0e2e7203f9c7c79a3cb2d8b156f0bb3e4",
}
CONTRAST_HASH = "97a5677e6ad6467e810eeff7a090542bc83f794154343595d52344b8902f7557"


def datasets():
    if digest(BENCHMARK) != CONTRAST_HASH:
        raise ValueError("The 480-case benchmark changed")
    if digest(SEALED) != read(SEALED.with_name("manifest.json"))["sha256"]:
        raise ValueError("The new benchmark no longer matches its seal")
    return dict(historical(), sealed=read(SEALED)["cases"])


def partition(sources):
    # Every instruction at a beacon site gets vanilla pacing, including the
    # non-build controls. Never consult the witness to schedule a model.
    original, contrast, sealed = (sources[s] for s in ("original", "contrast", "sealed"))
    normal_sites = {r["site"] for r in contrast if r["family"] == "beacon-build"}
    slow = [r for r in original if r["family"] == "beacon-build"]
    slow += [r for r in contrast if r["site"] in normal_sites]
    ids = {r["id"] for r in slow}
    fast = [r for r in original + contrast + sealed if r["id"] not in ids]
    if (
        [len(original), len(contrast), len(sealed)] != [319, 480, 120]
        or (len(slow), len(fast)) != (9, 910)
        or any(r["family"] == "beacon-build" for r in fast)
        or len({r["id"] for r in slow + fast}) != 919
    ):
        raise ValueError("Invalid evaluation split")
    fields = ("id", "family", "fixture", "target", "flexible")

    def spec(labels, rows):
        reference = labels == ["reference"]
        keys = fields + (("plan",) if reference else ())
        return dict(
            profiles=labels,
            weights={} if reference else {p: PROFILES[p] for p in labels},
            cases=[{k: r[k] for k in keys if k in r} for r in rows],
        )

    jobs = [spec(sorted(PROFILES), slow), *(spec([p], fast) for p in sorted(PROFILES))]
    jobs.append(spec(["reference"], sealed))
    return json.loads(compact(jobs))


def specifications():
    return partition(datasets())


def deployment(weights):
    hashes = base_deployment(weights)
    paths = ["v6/jobs.py", "v6/live.py", "v6/run.sh", "contrast/benchmark.json",
             "v6/sealed/benchmark.json", "v6/sealed/manifest.json"]
    if "v6" in weights:
        paths += ["v6/policy.py", "v6/training.json"]
    hashes.update({p: digest(BENCH / p) for p in paths})
    for name, path in weights.items():
        expected = (read(HERE / "training.json")["checkpoint_sha256"]
                    if name == "v6" else ORIGINAL_HASHES[name])
        if hashes[path] != expected or path != PROFILES[name]:
            raise ValueError(f"Wrong checkpoint for {name}")
    return hashes


def policies(weights):
    if not weights:
        return {}
    from ..tact_engine import TactEngine
    from ..unified import Policy as Legacy

    engine = TactEngine(ACTIONS)
    models = {}
    for profile, path in weights.items():
        if profile == "v6":
            from .policy import Policy as V6
            policy = V6
        else:
            policy = Legacy
        models[profile] = policy(weights=BENCH / path, engine=engine)
    return models


def predict(profile, policy, goal, obs):
    if profile == "v6":
        from .policy import features
    else:
        from ..unified import features
    scores = policy.logits([(goal, obs)])[0]
    index = int(scores.argmax())
    return (ACTIONS[index], float(scores.softmax(0)[index]),
            dict(scores=scores.tolist(), features=list(map(int, features(obs)))))


def build(root, spec):
    """Use the historical Docker verifier unchanged. Only the witness host gets a plan."""
    deployment(spec["weights"])
    with (root / "spec.json").open("x") as stream:
        stream.write(compact(spec) + "\n")
    folder = root / "tasks" / SUITE
    tests, env = folder / "tests", folder / "environment"
    tests.mkdir(parents=True)
    env.mkdir()
    (env / "Dockerfile").write_text("FROM python:3.12-slim\n")
    volume = dict(type="bind", source=str(root / "ledger"), target="/server-ledger", read_only=True)
    (env / "docker-compose.yaml").write_text(
        json.dumps({"services": {"main": {"volumes": [volume]}}}, indent=2)
    )
    (folder / "task.toml").write_text(f'''schema_version = "1.4"
[metadata]
category = "minecraft"
suite = "{SUITE}"
[agent]
timeout_sec = 10800.0
[verifier]
timeout_sec = 1200.0
[environment]
docker_image = "python:3.12-slim"
''')
    labels, rows = spec["profiles"], spec["cases"]
    public = [{k: r[k] for k in ("id", "family", "fixture")} for r in rows]
    instruction = dict(weights=spec["weights"], profiles=labels, cases=public)
    (folder / "instruction.md").write_text(
        "Run a fresh Minecraft turtle session for each case and profile. Take one primitive "
        "per observation and submit the traces to /submission.json.\n\nCases\n"
        + compact(instruction) + "\n")
    targets = [{k: v for k, v in row.items() if k != "plan"} for row in rows]
    (tests / "targets.json").write_text(compact(dict(profiles=labels, cases=targets)) + "\n")
    for file in [BENCH / "mc_harbor/grade.py", BENCH / "world.py", BENCH / "beacon/case.py"]:
        shutil.copy2(file, tests / file.name)
    script = tests / "test.sh"
    script.write_text("#!/bin/sh\nset -eu\npython /tests/grade.py\n")
    script.chmod(0o755)
    print(len(rows), "cases", labels, "sessions", len(labels) * len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=int, choices=WORLDS)
    args = parser.parse_args()
    build(Path(os.environ["TB_MC_ROOT"]).resolve(), specifications()[args.world])
