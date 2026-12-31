"""Build four Harbor jobs after freezing V9. Only the host holds the reference actions."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil

from ..lab import jobs as history
from ..mc_harbor.v4 import BENCH, digest, read
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
ORDER = HERE / "sealed/benchmark.json"
SUITE = history.SUITE
PROFILES = {"v8": "v8/policy.npz", "lab": "lab/champion.npz", "v9": "v9/policy.npz"}
ORDER_PROFILES = [*PROFILES, "reference"]
WORLDS = range(4)
V8_HASH = history.V8_HASH
LAB_HASH = "b45582a035961370ed125f3f323f29340c4a19c33e95a00f1284fe76660cec81"
ORDER_HASH = "6ecdf16ce75b29d079bd46064d7ce477a0773f8720d1dba3eecd4f7da9d080a4"
MANIFEST_HASH = "59a4ef280f14bb6aaccb9c4cd5c185844e1824c3f65053c329d47aa27ff80bd9"
FIXTURE_FIELDS = {"goal", "budget", "items", "fuel", "blocks", "facing", "drops", "fuelChest"}
predict = history.predict


def frozen():
    freeze = read(HERE / "freeze.json")
    checkpoint = freeze["checkpoint_sha256"]
    if digest(BENCH / PROFILES["v9"]) != checkpoint:
        raise ValueError("V9 differs from the frozen checkpoint")
    pins = freeze["sha256"]
    for name in ("policy.py", "slots.py"):
        if pins[name] != digest(HERE / name):
            raise ValueError(f"Changed V9 code after freeze: {name}")
    return checkpoint


def datasets(include_order=True):
    frozen()
    sources = history.datasets()
    if include_order:
        manifest = ORDER.with_name("manifest.json")
        if digest(manifest) != MANIFEST_HASH or not digest(ORDER) == read(manifest)["sha256"] == ORDER_HASH:
            raise ValueError("The Order benchmark differs from its seal")
        sources["order"] = read(ORDER)["cases"]
    return sources


def rotation(profiles, index):
    # Cycle the lead profile within every quartet and vary the offset between
    # quartets so the same slot isn't always run by the same profile first.
    k = (index + index//8 + (index//4)%2) % len(profiles)
    return profiles[k:] + profiles[:k]


def partition(sources):
    """Preserve beacon pacing, extend both regression worlds, rotate the new suite."""
    old = history.partition(sources)
    normal, a, b, blind = (job["cases"] for job in old)
    groups = [normal, a + blind[::2], b + blind[1::2]]
    if list(map(len, groups)) != [9, 647, 647]:
        raise ValueError("Unexpected regression split")

    def job(profiles, rows):
        keys = ("id", "family", "fixture", "target", "flexible")
        if "reference" in profiles:
            keys += ("plan",)
        if any(set(r["fixture"]) - FIXTURE_FIELDS for r in rows):
            raise ValueError("Unexpected fixture metadata")
        return dict(profiles=profiles, weights={p: PROFILES[p] for p in profiles if p != "reference"},
                    cases=[{k: r[k] for k in keys if k in r} for r in rows])

    jobs = [job(["v9"], g) for g in groups]
    if "order" in sources:
        rows = sources["order"]
        sites = Counter(r["site"] for r in rows)
        pairs = Counter(r["pair"] for r in rows)
        if (len(sites) != 64 or set(sites.values()) != {4} or len(pairs) != 32 or
                set(pairs.values()) != {8} or len({r["id"] for g in [*groups, rows] for r in g}) != 1559 or
                any(r["family"] == "beacon-build" or not r["plan"] for r in rows)):
            raise ValueError("Expected 256 unique Order sessions in 32 site pairs")
        jobs.append(job(ORDER_PROFILES, rows))
    return json.loads(compact(jobs))


def specifications(include_order=True):
    return partition(datasets(include_order))


def deployment(weights, order=False):
    expected = PROFILES if order else {"v9": PROFILES["v9"]}
    if weights != expected:
        raise ValueError("Unexpected model list")
    checkpoint = frozen()
    hashes = history.deployment(history.PROFILES, blind=True)
    paths = ["lab/collect.py", "v9/jobs.py", "v9/live.py", "v9/run.sh", "v9/policy.py",
             "v9/slots.py", "v9/freeze.json", PROFILES["v9"]]
    if order:
        paths += ["v9/sealed/benchmark.json", "v9/sealed/manifest.json", "v9/sealed/verifier.py"]
    hashes.update({p: digest(BENCH / p) for p in paths})
    if hashes[PROFILES["lab"]] != LAB_HASH or hashes[PROFILES["v9"]] != checkpoint:
        raise ValueError("Unexpected Lab or V9 checkpoint")
    if order and (hashes["v9/sealed/benchmark.json"] != ORDER_HASH or
                  hashes["v9/sealed/manifest.json"] != MANIFEST_HASH):
        raise ValueError("Order seal changed")
    return hashes


def policies(weights):
    from ..tact_engine import TactEngine
    from ..v8.policy import Policy as V8
    from ..lab.policy import Policy as Lab
    from .policy import Policy

    engine = TactEngine(ACTIONS)
    constructors = {"v8": V8, "lab": Lab, "v9": Policy}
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
    build(Path(os.environ["TB_MC_ROOT"]).resolve(), specifications(args.world == 3)[args.world])
