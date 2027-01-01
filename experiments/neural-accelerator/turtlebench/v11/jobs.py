"""Build six fresh paired Harbor jobs after freezing V11. Only the host holds the reference actions."""
import argparse
from collections import Counter
from itertools import zip_longest
import json
import os
from pathlib import Path
import re
import shutil

from ..v10 import jobs as history
from ..mc_harbor.v4 import BENCH, digest, read
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
ORDER = history.ORDER
SPATIAL = history.SPATIAL
GRAMMAR = HERE / "sealed/benchmark.json"
SUITE = history.SUITE
FREEZE = HERE / "freeze.json"
# The pending label permits synthetic harness tests before training. Launching
# an actual job always verifies the on-disk selection and both checkpoints.
CHALLENGER = read(FREEZE)["challenger"] if FREEZE.is_file() else "pending"
PROFILES = {"v10": "v10/policy.npz", "v11": "v11/policy.npz", CHALLENGER: "v11/challenger.npz"}
GRAMMAR_PROFILES = [*PROFILES, "reference"]
WORLDS = range(6)
V10_HASH = "15521ee19ccffe73ed98a9f36ad4f90fe040263f4a4893fd6af7261f9c0136cb"
GRAMMAR_HASH = "204f8b28319dce281ea58f4fceb88e5acd55c9142798f9eb7bf712c673d3508d"
MANIFEST_HASH = "1eac242d6f3d7e59ce3c9b2f4aaeb3312f9d7600b0cc8169858aa517b0f13c5b"
FIXTURE_FIELDS = history.FIXTURE_FIELDS
predict = history.predict


def frozen():
    freeze = read(FREEZE)
    checkpoint = freeze["checkpoint_sha256"]
    if digest(BENCH / PROFILES["v11"]) != checkpoint:
        raise ValueError("V11 differs from the frozen checkpoint")
    if not re.fullmatch("v(1[2-9]|[2-9][0-9])", CHALLENGER) or freeze["challenger"] != CHALLENGER:
        raise ValueError("Missing or changed frozen challenger label")
    if digest(BENCH / PROFILES[CHALLENGER]) != freeze["challenger_sha256"]:
        raise ValueError("Challenger differs from the frozen checkpoint")
    pins = freeze["sha256"]
    for name in ("policy.py", "binding.py"):
        if pins[name] != digest(HERE / name):
            raise ValueError(f"Changed V11 code after freeze: {name}")
    return checkpoint


def datasets(include_grammar=True):
    frozen()
    sources = history.datasets()
    if include_grammar:
        manifest = GRAMMAR.with_name("manifest.json")
        if digest(manifest) != MANIFEST_HASH or not digest(GRAMMAR) == read(manifest)["sha256"] == GRAMMAR_HASH:
            raise ValueError("The Grammar benchmark differs from its seal")
        sources["grammar"] = read(GRAMMAR)["cases"]
    return sources


def rotation(profiles, index):
    # Three profiles cycle naturally against the eight slots in a pair.
    # Four would repeat each slot's leader, so shift every eight requests.
    offset = index // 8 if len(profiles) == 4 else 0
    k = (index + offset) % len(profiles)
    return profiles[k:] + profiles[:k]


def partition(sources):
    """Keep nine beacon requests at normal pace. Interleave the other old suites."""
    old = history.partition(sources)
    normal, a, b, c, spatial = (job["cases"] for job in old)
    # Reconstruct the original stream before redistributing all rapid cases.
    fast = [row for trio in zip_longest(a, b, c) for row in trio if row is not None] + spatial
    groups = [normal, *(fast[i::4] for i in range(4))]
    if list(map(len, groups)) != [9, 452, 452, 451, 451]:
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
    if "grammar" in sources:
        rows = sources["grammar"]
        sites = Counter(r["site"] for r in rows)
        pairs = Counter(r["pair"] for r in rows)
        if (len(sites) != 64 or set(sites.values()) != {4} or len(pairs) != 32 or
                set(pairs.values()) != {8} or len({r["id"] for g in [*groups, rows] for r in g}) != 2071 or
                any(r["family"] == "beacon-build" or not r["plan"] for r in rows)):
            raise ValueError("Expected 256 unique Grammar requests in 32 site pairs")
        jobs.append(job(GRAMMAR_PROFILES, rows))
    return json.loads(compact(jobs))


def specifications(include_grammar=True):
    return partition(datasets(include_grammar))


def deployment(weights, grammar=False):
    if weights != PROFILES:
        raise ValueError("Unexpected model list")
    checkpoint = frozen()
    hashes = history.deployment(history.PROFILES, spatial=True)
    paths = ["v11/jobs.py", "v11/live.py", "v11/run.sh", "v11/policy.py",
             "v11/binding.py", "v11/freeze.json", PROFILES["v11"], PROFILES[CHALLENGER]]
    if grammar:
        paths += ["v11/sealed/benchmark.json", "v11/sealed/manifest.json", "v11/sealed/verifier.py"]
    hashes.update({p: digest(BENCH / p) for p in paths})
    if (hashes[PROFILES["v10"]] != V10_HASH or hashes[PROFILES["v11"]] != checkpoint
            or hashes[PROFILES[CHALLENGER]] != read(FREEZE)["challenger_sha256"]):
        raise ValueError("Unexpected checkpoint")
    if grammar and (hashes["v11/sealed/benchmark.json"] != GRAMMAR_HASH or
                    hashes["v11/sealed/manifest.json"] != MANIFEST_HASH):
        raise ValueError("Grammar seal changed")
    return hashes


def policies(weights):
    from ..tact_engine import TactEngine
    from ..v10.policy import Policy as V10
    from .policy import Policy

    engine = TactEngine(ACTIONS)
    constructors = {"v10": V10, "v11": Policy, CHALLENGER: Policy}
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
    build(Path(os.environ["TB_MC_ROOT"]).resolve(), specifications(args.world == 5)[args.world])
