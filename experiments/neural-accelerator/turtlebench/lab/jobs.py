"""Build three regression jobs and a separate rotating blind trial for real GameTest."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil

from ..mc_harbor.v4 import BENCH, digest, read
from ..v8.collect import TRANSFER_HASH
from ..v8.jobs import (
    SUITE, TRANSFER, datasets as historical, deployment as old_stack, partition as prior_partition,
)
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
BLIND = HERE / "blind/benchmark.json"
PROFILES = {"v8": "v8/policy.npz", "trial": "lab/champion.npz"}
WORLDS = range(4)
BLIND_HASH = "1a5f9033641ac75b19552fa0eb633e4d5712758dbc0a51bdc269f49173ac314f"
MANIFEST_HASH = "7b337d27e418fc69fec0d6228f1853c715a32f0652db8785c88007cd32f80497"
BLIND_PROFILES = ["v8", "trial", "reference"]
V8_HASH = "f8e13febf308bf703f54303fdf7de9c2a2e4f7d2ea08a773d96b65a6c7513de0"


def datasets(include_blind=True):
    sources = historical()
    if digest(TRANSFER) != TRANSFER_HASH:
        raise ValueError("Transfer benchmark changed")
    if include_blind:
        manifest = BLIND.with_name("manifest.json")
        if digest(manifest) != MANIFEST_HASH or not digest(BLIND) == read(manifest)["sha256"] == BLIND_HASH:
            raise ValueError("Blind benchmark changed")
        sources["blind"] = read(BLIND)["cases"]
    return sources


def partition(sources):
    """Assign by original order before any observations or scores are available."""
    old = prior_partition(sources)
    normal, fast = old[0]["cases"], old[1]["cases"] + old[4]["cases"]
    groups = [normal, fast[::2], fast[1::2]]
    if [len(g) for g in groups] != [9, 599, 599] or len({
        sum(r["fixture"]["budget"] for r in g) for g in groups[1:]
    }) != 1:
        raise ValueError("Unexpected historical schedule or unequal action budgets")
    jobs = [dict(profiles=["trial"], weights={"trial": PROFILES["trial"]}, cases=g) for g in groups]
    if "blind" in sources:
        rows = sources["blind"]
        sites = Counter(r["site"] for r in rows)
        if (len(sites) != 24 or set(sites.values()) != {4} or
                len({r["id"] for r in normal + fast + rows}) != 1303 or
                any(r["family"] == "beacon-build" or not r["plan"] for r in rows)):
            raise ValueError("Expected 96 unique non-beacon requests on 24 sites")
        # The host-only specification carries plans for witness sessions. Neither
        # the model instruction nor the Docker grader includes scripted plans.
        fields = ("id", "family", "fixture", "target", "flexible", "plan")
        jobs.append(dict(profiles=BLIND_PROFILES, weights=PROFILES,
                         cases=[{k: r[k] for k in fields if k in r} for r in rows]))
    return json.loads(compact(jobs))


def specifications(include_blind=True):
    return partition(datasets(include_blind))


def deployment(weights, blind=False):
    expected = PROFILES if blind else {"trial": PROFILES["trial"]}
    if weights != expected:
        raise ValueError("Unexpected model list")
    hashes = old_stack({"v6": "v6/policy.npz", "v8": PROFILES["v8"]}, transfer=True)
    paths = ["lab/jobs.py", "lab/live.py", "lab/run.sh", "lab/policy.py", "lab/reader.py",
             "lab/champion.npz", "lab/freeze.json", "v8/collect.py", "v7/collect.py"]
    if blind:
        paths += ["lab/blind/benchmark.json", "lab/blind/manifest.json"]
    hashes.update({path: digest(BENCH / path) for path in paths})
    if hashes[PROFILES["v8"]] != V8_HASH:
        raise ValueError("Unexpected V8 checkpoint")
    freeze = read(HERE / "freeze.json")
    if hashes[PROFILES["trial"]] != freeze["checkpoint_sha256"]:
        raise ValueError("Trial checkpoint changed after selection")
    for source in ("reader.py", "policy.py", "../v8/policy.npz", "../v6/policy.npz", "blind/manifest.json"):
        if digest(HERE / source) != freeze["sha256"][source]:
            raise ValueError(f"Selection input changed after freeze: {source}")
    return hashes


def policies(weights):
    from ..tact_engine import TactEngine
    from ..v8.policy import Policy as Baseline
    from .policy import Policy

    engine = TactEngine(ACTIONS)
    constructors = {"v8": Baseline, "trial": Policy}
    return {name: constructors[name](engine=engine) for name in weights}


def predict(policy, goal, obs):
    from ..v8.spatial import features

    scores = policy.logits([(goal, obs)])[0]
    index = int(scores.argmax())
    data = dict(scores=scores.tolist(), features=features(obs),
                routing=json.loads(json.dumps(policy.details, allow_nan=False)))
    return ACTIONS[index], float(scores.softmax(0)[index]), data


def build(root, spec):
    """Use the historical Docker verifier unchanged. Only the host specification contains a witness plan."""
    deployment(spec["weights"], "reference" in spec["profiles"])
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
    build(Path(os.environ["TB_MC_ROOT"]).resolve(), specifications(args.world == 3)[args.world])
