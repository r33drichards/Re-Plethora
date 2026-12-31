"""Prepare paired V6/V7/V8 Harbor worlds using immutable legacy benchmarks and a new seal."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil

from ..generalization.live.task import SUITE, deployment as base_deployment
from ..mc_harbor.v4 import BENCH, digest, read
from ..v7.jobs import (
    BENCHMARK, RULES, SEALED, V6_HASH, datasets as historical, partition as prior_partition,
)
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
TRANSFER = HERE / "sealed/benchmark.json"
PROFILES = {p: f"{p}/policy.npz" for p in ("v6", "v7", "v8")}
WORLDS = range(6)
V7_HASH = "712ad82f35b7c345130d83ab6b308f781e2e5dd8afb9858f712af7648c935380"
RULE_DIGEST = "7ab9357db2715064efe70b62ba0a3ec834f1a4341ff837ccccbb7fedd92d2a39"


def datasets(include_transfer=True):
    sources = historical()
    if digest(RULES) != RULE_DIGEST:
        raise ValueError("The 160-case Rules benchmark changed")
    if include_transfer:
        if digest(TRANSFER) != read(TRANSFER.with_name("manifest.json"))["sha256"]:
            raise ValueError("The new benchmark does not match its seal")
        sources["transfer"] = read(TRANSFER)["cases"]
    return sources


def partition(sources):
    # Keep all nine beacon-site requests at normal speed with legacy schedules.
    old = prior_partition(sources)
    slow, fast = old[0]["cases"], old[1]["cases"] + old[3]["cases"]

    def job(profiles, rows):
        fields = ("id", "family", "fixture", "target", "flexible")
        if profiles == ["reference"]:
            fields += ("plan",)
        return dict(
            profiles=profiles,
            weights={p: PROFILES[p] for p in profiles if p != "reference"},
            cases=[{k: r[k] for k in fields if k in r} for r in rows],
        )

    jobs = [job(sorted(PROFILES), slow), *(job([p], fast) for p in sorted(PROFILES))]
    if "transfer" in sources:
        rules = sources["transfer"]
        sites = Counter(r["site"] for r in rules)
        if (len(sites) != 32 or set(sites.values()) != {4} or
                len({r["id"] for r in slow + fast + rules}) != 1207 or
                any(r["family"] == "beacon-build" or not r["rule"] or not r["plan"] for r in rules)):
            raise ValueError("Expected 32 new four-goal sites and unique case IDs")
        # The witness has a separate host, separate Docker grader and separate ledger.
        jobs.extend((job(sorted(PROFILES), rules), job(["reference"], rules)))
    return json.loads(compact(jobs))


def specifications(include_transfer=True):
    return partition(datasets(include_transfer))


def deployment(weights, transfer=False):
    if any(PROFILES.get(k) != v for k, v in weights.items()):
        raise ValueError("Unexpected profile or checkpoint")
    hashes = base_deployment(weights)
    paths = ["v8/jobs.py", "v8/live.py", "v8/run.sh", "v7/jobs.py", "v6/jobs.py", "v5/jobs.py",
             "v7/sealed/benchmark.json", "v7/sealed/manifest.json",
             "contrast/benchmark.json", "v6/sealed/benchmark.json", "v6/sealed/manifest.json"]
    if weights:
        paths += ["v6/policy.py", "v6/training.json"]
    if "v7" in weights or "v8" in weights:
        paths += ["v7/policy.py", "v7/training.json"]
    if "v8" in weights:
        paths += ["v8/spatial.py", "v8/net.py", "v8/policy.py", "v8/training.json"]
    if transfer:
        paths += ["v8/sealed/benchmark.json", "v8/sealed/manifest.json"]
    hashes.update({p: digest(BENCH / p) for p in paths})
    for profile, path in weights.items():
        expected = read(BENCH / profile / "training.json")["checkpoint_sha256"]
        pinned = {"v6": V6_HASH, "v7": V7_HASH}.get(profile, expected)
        if hashes[path] != expected or expected != pinned:
            raise ValueError(f"Wrong checkpoint for {profile}")
    return hashes


def policies(weights):
    if not weights:
        return {}
    from ..tact_engine import TactEngine
    engine = TactEngine(ACTIONS)
    models = {}
    for profile, path in weights.items():
        if profile == "v6":
            from ..v6.policy import Policy
        elif profile == "v7":
            from ..v7.policy import Policy
        elif profile == "v8":
            from .policy import Policy
        else:
            raise ValueError(profile)
        models[profile] = Policy(weights=BENCH / path, engine=engine)
    return models


def predict(profile, policy, goal, obs):
    if profile == "v6":
        from ..v6.policy import features
    elif profile == "v7":
        from ..v7.policy import features
    elif profile == "v8":
        from .policy import features
    else:
        raise ValueError(profile)
    scores = policy.logits([(goal, obs)])[0]
    index = int(scores.argmax())
    data = dict(scores=scores.tolist(), features=list(map(int, features(obs))))
    if profile == "v8":
        data["routing"] = json.loads(json.dumps(policy.details, allow_nan=False))
    return ACTIONS[index], float(scores.softmax(0)[index]), data


def build(root, spec):
    """Use the historical Docker verifier unchanged. Only the witness host gets a plan."""
    deployment(spec["weights"], len(spec["cases"]) == 128)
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
    build(Path(os.environ["TB_MC_ROOT"]).resolve(), specifications(args.world >= 4)[args.world])
