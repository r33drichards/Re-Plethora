"""Build five fresh paired Harbor jobs after freezing V10. Only the host holds the reference actions."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil

from ..v9 import jobs as history
from ..mc_harbor.v4 import BENCH, digest, read
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
ORDER = history.ORDER
SPATIAL = HERE / "sealed/benchmark.json"
SUITE = history.SUITE
PROFILES = {"v9": "v9/policy.npz", "v10": "v10/policy.npz"}
SPATIAL_PROFILES = [*PROFILES, "reference"]
WORLDS = range(5)
V9_HASH = "23e7a60b8a04dd19bcb48b5953c2e8f759c40870b97845da8e7f3143703dc53b"
SPATIAL_HASH = "51abb661ac54d154990a12240ed1ae7ce66340617729a8af62909e51e566df3b"
MANIFEST_HASH = "32456cc5de7aff505550e848390d6e3df5a9f1ce3dcaa7d36103a4fa6020668b"
FIXTURE_FIELDS = history.FIXTURE_FIELDS
predict = history.predict


def frozen():
    freeze = read(HERE / "freeze.json")
    checkpoint = freeze["checkpoint_sha256"]
    if digest(BENCH / PROFILES["v10"]) != checkpoint:
        raise ValueError("V10 differs from the frozen checkpoint")
    pins = freeze["sha256"]
    for name in ("policy.py", "spatial.py"):
        if pins[name] != digest(HERE / name):
            raise ValueError(f"Changed V10 code after freeze: {name}")
    return checkpoint


def datasets(include_spatial=True):
    frozen()
    sources = history.datasets()
    if include_spatial:
        manifest = SPATIAL.with_name("manifest.json")
        if digest(manifest) != MANIFEST_HASH or not digest(SPATIAL) == read(manifest)["sha256"] == SPATIAL_HASH:
            raise ValueError("The Spatial benchmark differs from its seal")
        sources["spatial"] = read(SPATIAL)["cases"]
    return sources


def rotation(profiles, index):
    # Vary who starts each slot across the successive eight-case pairs.
    k = (index % 8 + index // 8) % len(profiles)
    return profiles[k:] + profiles[:k]


def partition(sources):
    """Keep nine beacon requests at normal pace. Interleave the other old suites."""
    old = history.partition(sources)
    normal, a, b, order = (job["cases"] for job in old)
    fast = [r for pair in zip(a, b, strict=True) for r in pair] + order
    groups = [normal, fast[::3], fast[1::3], fast[2::3]]
    if list(map(len, groups)) != [9, 517, 517, 516]:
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
    if "spatial" in sources:
        rows = sources["spatial"]
        sites = Counter(r["site"] for r in rows)
        pairs = Counter(r["pair"] for r in rows)
        if (len(sites) != 64 or set(sites.values()) != {4} or len(pairs) != 32 or
                set(pairs.values()) != {8} or len({r["id"] for g in [*groups, rows] for r in g}) != 1815 or
                any(r["family"] == "beacon-build" or not r["plan"] for r in rows)):
            raise ValueError("Expected 256 unique Spatial requests in 32 site pairs")
        jobs.append(job(SPATIAL_PROFILES, rows))
    return json.loads(compact(jobs))


def specifications(include_spatial=True):
    return partition(datasets(include_spatial))


def deployment(weights, spatial=False):
    if weights != PROFILES:
        raise ValueError("Unexpected model list")
    checkpoint = frozen()
    hashes = history.deployment(history.PROFILES, order=True)
    paths = ["v10/jobs.py", "v10/live.py", "v10/run.sh", "v10/policy.py",
             "v10/spatial.py", "v10/freeze.json", PROFILES["v10"]]
    if spatial:
        paths += ["v10/sealed/benchmark.json", "v10/sealed/manifest.json", "v10/sealed/verifier.py"]
    hashes.update({p: digest(BENCH / p) for p in paths})
    if hashes[PROFILES["v9"]] != V9_HASH or hashes[PROFILES["v10"]] != checkpoint:
        raise ValueError("Unexpected V9 or V10 checkpoint")
    if spatial and (hashes["v10/sealed/benchmark.json"] != SPATIAL_HASH or
                    hashes["v10/sealed/manifest.json"] != MANIFEST_HASH):
        raise ValueError("Spatial seal changed")
    return hashes


def policies(weights):
    from ..tact_engine import TactEngine
    from ..v9.policy import Policy as V9
    from .policy import Policy

    engine = TactEngine(ACTIONS)
    constructors = {"v9": V9, "v10": Policy}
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
    build(Path(os.environ["TB_MC_ROOT"]).resolve(), specifications(args.world == 4)[args.world])
