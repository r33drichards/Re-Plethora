"""Create matched Harbor batches from the frozen benchmark and V4 game verifier."""

import argparse
import os
from pathlib import Path

from ..generalization.full.jobs import PROFILES, verify_weights
from ..generalization.live import task
from ..mc_harbor.v4 import BENCH, digest, read
from ..world import compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
SUITE = task.SUITE
WORLDS = range(5)
LABELS = sorted([*PROFILES, "reference"])


def specifications():
    verify_weights()
    manifest = read(HERE / "benchmark.json")
    assert manifest["profiles"] == PROFILES
    cases = manifest["cases"]
    assert len(cases) == len({r["id"] for r in cases}) == 480
    # Keep all four instructions from each physical site together. Balance world
    # loads using only witness lengths, before running any model.
    parts = [[] for i in WORLDS]
    load = [0] * 5
    grouped = {}
    for row in cases:
        grouped.setdefault(row["site"], []).append(row)
    assert len(grouped) == 120

    def cost(rows):
        return 12 + sum(len(r["plan"]) for r in rows)

    for site, rows in sorted(grouped.items(), key=lambda x: (-cost(x[1]), x[0])):
        assert len(rows) == 4
        index = (
            0
            if any(r["family"] == "beacon-build" for r in rows)
            else min(range(1, 5), key=load.__getitem__)
        )
        load[index] += cost(rows)
        parts[index].extend(rows)
    assert len(parts[0]) == 8 and sum(map(len, parts)) == 480
    return [dict(profiles=PROFILES, cases=part) for part in parts]


def deployment():
    hashes = task.deployment(PROFILES)
    for name in (
        "contrast/agent.py",
        "contrast/jobs.py",
        "contrast/benchmark.json",
        "contrast/design.py",
        "contrast/common.py",
        "contrast/routes.py",
        "contrast/building.py",
        "contrast/green.py",
        "contrast/industry.py",
        "generalization/full/jobs.py",
    ):
        hashes[name] = digest(BENCH / name)
    return hashes


def prepare(index):
    root = Path(os.environ["TB_MC_ROOT"])
    source = root / "matched.json"
    with source.open("x") as stream:
        stream.write(compact(specifications()[index]) + "\n")
    task.build(source)
    # Reference actions stay on the host. Only the Docker verifier has the grading
    # targets. The public case list contains IDs, families and fixtures only.
    folder = root / "tasks" / SUITE
    grading = folder / "tests/targets.json"
    targets = read(grading)
    targets["profiles"] = LABELS
    grading.write_text(compact(targets) + "\n")
    print("Additional physical reference sessions:", len(targets["cases"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=int, choices=WORLDS)
    prepare(parser.parse_args().world)
