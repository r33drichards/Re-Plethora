"""Prepare paired V6/V7 Harbor worlds using immutable legacy benchmarks and a new seal."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

from ..generalization.live.task import SUITE, deployment as base_deployment
from ..mc_harbor.v4 import BENCH, digest, read
from ..v6.jobs import BENCHMARK, SEALED, datasets as historical, partition as prior_partition
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
RULES = HERE / "sealed/benchmark.json"
PROFILES = {"v6": "v6/policy.npz", "v7": "v7/policy.npz"}
WORLDS = range(5)
ORIGINAL_HASH = "d3f86fe0b09acc6757e5f998b68fa7ccb8d715e875110a993fe2329557d4ac83"
SEALED_HASH = "c805ee763896145bf2e322fa3a602e1d49d88f44dc708e183b4a299dd896ff5b"
V6_HASH = "edf983a90e07084f49c907d1ee63954b934970f69cb9f4b54c307822cd0d5a47"


def datasets(include_rules=True):
    sources = historical()
    if sha256(compact(sources["original"]).encode()).hexdigest() != ORIGINAL_HASH:
        raise ValueError("The original 319 cases changed")
    if digest(SEALED) != SEALED_HASH:
        raise ValueError("The 120-case benchmark changed")
    if include_rules:
        if digest(RULES) != read(RULES.with_name("manifest.json"))["sha256"]:
            raise ValueError("The new benchmark does not match its seal")
        sources["rules"] = read(RULES)["cases"]
    return sources


def partition(sources):
    # Keep all nine beacon-site requests at normal speed with legacy schedules.
    old = prior_partition(sources)
    slow, fast = old[0]["cases"], old[1]["cases"]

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
    if "rules" in sources:
        rules = sources["rules"]
        sites = Counter(r["site"] for r in rules)
        if (len(sites) != 40 or set(sites.values()) != {4} or
                len({r["id"] for r in slow + fast + rules}) != 1079 or
                any(r["family"] == "beacon-build" or not r["rule"] or not r["plan"] for r in rules)):
            raise ValueError("Expected 40 new four-goal sites and unique case IDs")
        # The witness has a separate host, separate Docker grader and separate ledger.
        jobs.extend((job(sorted(PROFILES), rules), job(["reference"], rules)))
    return json.loads(compact(jobs))


def specifications(include_rules=True):
    return partition(datasets(include_rules))


def deployment(weights, rules=False):
    if any(PROFILES.get(k) != v for k, v in weights.items()):
        raise ValueError("Unexpected profile or checkpoint")
    hashes = base_deployment(weights)
    paths = ["v7/jobs.py", "v7/live.py", "v7/run.sh", "v6/jobs.py", "v5/jobs.py",
             "contrast/benchmark.json", "v6/sealed/benchmark.json", "v6/sealed/manifest.json"]
    if weights:
        paths += ["v6/policy.py", "v6/training.json"]
    if "v7" in weights:
        paths += ["v7/policy.py", "v7/training.json"]
    if rules:
        paths += ["v7/sealed/benchmark.json", "v7/sealed/manifest.json"]
    hashes.update({p: digest(BENCH / p) for p in paths})
    for profile, path in weights.items():
        expected = read(BENCH / profile / "training.json")["checkpoint_sha256"]
        if hashes[path] != expected or (profile == "v6" and expected != V6_HASH):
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
            from .policy import Policy
        else:
            raise ValueError(profile)
        models[profile] = Policy(weights=BENCH / path, engine=engine)
    return models


def predict(profile, policy, goal, obs):
    if profile == "v6":
        from ..v6.policy import features
    elif profile == "v7":
        from .policy import features
    else:
        raise ValueError(profile)
    scores = policy.logits([(goal, obs)])[0]
    index = int(scores.argmax())
    return (ACTIONS[index], float(scores.softmax(0)[index]),
            dict(scores=scores.tolist(), features=list(map(int, features(obs)))))


def build(root, spec):
    """Use the historical Docker verifier unchanged. Only the witness host gets a plan."""
    deployment(spec["weights"], len(spec["cases"]) == 160)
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
    build(Path(os.environ["TB_MC_ROOT"]).resolve(), specifications(args.world >= 3)[args.world])
