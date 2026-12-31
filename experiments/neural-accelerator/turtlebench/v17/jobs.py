"""Build seven fresh paired Harbor jobs after freezing V17. Only the host holds the reference actions."""
import argparse
from collections import Counter
from itertools import zip_longest
import json
import os
from pathlib import Path
import re
import shutil

from ..v11 import jobs as history
from ..mc_harbor.v4 import BENCH, digest, read
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
ORDER = history.ORDER
SPATIAL = history.SPATIAL
GRAMMAR = history.GRAMMAR
BOUNDARY = HERE / "sealed/benchmark.json"
SUITE = history.SUITE
FREEZE = HERE / "freeze.json"
# The pending label permits synthetic harness tests before training. Launching
# an actual job always verifies the on-disk selection and both checkpoints.
CHALLENGER = read(FREEZE)["challenger"] if FREEZE.is_file() else "pending"
PROFILES = {"v14": "v11/challenger.npz", "v17": "v17/policy.npz", CHALLENGER: "v17/challenger.npz"}
BOUNDARY_PROFILES = [*PROFILES, "reference"]
WORLDS = range(7)
V14_HASH = "c7d4955236b4a8c8e500940648b7d0257fbfaa79bb4383b95ac6191d107cd04e"
BOUNDARY_HASH = "1b2a22412108e25ddad72df0fbb96ebe8b3428cff7730a02b29a59d8759ea1ca"
MANIFEST_HASH = "15ab7cc1b659d601a8f20d89515cbe27341665333a1c0f568e43296ee335bdf7"
FIXTURE_FIELDS = history.FIXTURE_FIELDS
predict = history.predict


def frozen():
    freeze = read(FREEZE)
    checkpoint = freeze["checkpoint_sha256"]
    if digest(BENCH / PROFILES["v17"]) != checkpoint:
        raise ValueError("V17 differs from the frozen checkpoint")
    if not re.fullmatch("v(1[8-9]|[2-9][0-9])", CHALLENGER) or freeze["challenger"] != CHALLENGER:
        raise ValueError("Missing or changed frozen challenger label")
    if digest(BENCH / PROFILES[CHALLENGER]) != freeze["challenger_sha256"]:
        raise ValueError("Challenger differs from the frozen checkpoint")
    pins = freeze["sha256"]
    if not {"policy.py", "frame.py"} <= set(pins):
        raise ValueError("Missing policy or frame hash")
    for name in pins:
        if not name.endswith(".py"):
            continue
        if pins[name] != digest(HERE / name):
            raise ValueError(f"Changed V17 code after freeze: {name}")
    return checkpoint


def datasets(include_boundary=True):
    frozen()
    sources = history.datasets()
    if include_boundary:
        manifest = BOUNDARY.with_name("manifest.json")
        if digest(manifest) != MANIFEST_HASH or not digest(BOUNDARY) == read(manifest)["sha256"] == BOUNDARY_HASH:
            raise ValueError("The Boundary benchmark differs from its seal")
        sources["boundary"] = read(BOUNDARY)["cases"]
    return sources


def rotation(profiles, index):
    # Odd counts cycle naturally against eight slots. For an even count,
    # shift each eight-request block by one, covering every leading model
    # at each slot. This also balances two-way supplemental comparisons.
    n = len(profiles)
    k = (index if n % 2 else index % 8 + index // 8) % n
    return profiles[k:] + profiles[:k]


def partition(sources):
    """Keep nine beacon-related requests at normal pace. Interleave the other old suites."""
    old = history.partition(sources)
    normal, a, b, c, d, grammar = (job["cases"] for job in old)
    # Reconstruct the original stream before redistributing all rapid cases.
    fast = [row for part in zip_longest(a, b, c, d) for row in part if row is not None] + grammar
    groups = [normal, *(fast[i::5] for i in range(5))]
    if list(map(len, groups)) != [9, 413, 413, 412, 412, 412]:
        raise ValueError("Unexpected regression split")

    def job(profiles, rows):
        keys = ("id", "family", "fixture", "target", "flexible")
        if "reference" in profiles:
            keys += ("plan",)
        if any(set(r["fixture"]) - FIXTURE_FIELDS for r in rows):
            raise ValueError("Unexpected fixture metadata")
        return dict(profiles=profiles, weights={p: PROFILES[p] for p in profiles if p != "reference"},
                    cases=[{k: r[k] for k in keys if k in r} for r in rows])

    jobs = [job(list(PROFILES), g) for g in groups]
    if "boundary" in sources:
        rows = sources["boundary"]
        sites = Counter(r["site"] for r in rows)
        pairs = Counter(r["pair"] for r in rows)
        if (len(sites) != 64 or set(sites.values()) != {4} or len(pairs) != 32 or
                set(pairs.values()) != {8} or len({r["id"] for g in [*groups, rows] for r in g}) != 2327 or
                any(r["family"] == "beacon-build" or not r["plan"] for r in rows)):
            raise ValueError("Expected 256 unique Boundary requests in 32 site pairs")
        jobs.append(job(BOUNDARY_PROFILES, rows))
    return json.loads(compact(jobs))


def specifications(include_boundary=True):
    return partition(datasets(include_boundary))


def deployment(weights, boundary=False):
    if weights != PROFILES:
        raise ValueError("Unexpected model list")
    checkpoint = frozen()
    hashes = history.deployment(history.PROFILES, grammar=True)
    paths = ["v17/jobs.py", "v17/live.py", "v17/run.sh",
             "v17/freeze.json", PROFILES["v17"], PROFILES[CHALLENGER]]
    paths.extend("v17/" + p for p in read(FREEZE)["sha256"] if p.endswith(".py") and ".." not in Path(p).parts)
    if boundary:
        paths += ["v17/sealed/benchmark.json", "v17/sealed/manifest.json", "v17/sealed/verifier.py"]
    hashes.update({p: digest(BENCH / p) for p in paths})
    if (hashes[PROFILES["v14"]] != V14_HASH or hashes[PROFILES["v17"]] != checkpoint
            or hashes[PROFILES[CHALLENGER]] != read(FREEZE)["challenger_sha256"]):
        raise ValueError("Unexpected checkpoint")
    if boundary and (hashes["v17/sealed/benchmark.json"] != BOUNDARY_HASH or
                    hashes["v17/sealed/manifest.json"] != MANIFEST_HASH):
        raise ValueError("Boundary seal changed")
    return hashes


def policies(weights):
    from ..tact_engine import TactEngine
    from ..v11.policy import Policy as V14
    from .policy import Policy

    engine = TactEngine(ACTIONS)
    constructors = {"v14": V14, "v17": Policy, CHALLENGER: Policy}
    return {name: constructors[name](engine=engine, weights=BENCH / path) for name, path in weights.items()}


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
    build(Path(os.environ["TB_MC_ROOT"]).resolve(), specifications(args.world == 6)[args.world])
