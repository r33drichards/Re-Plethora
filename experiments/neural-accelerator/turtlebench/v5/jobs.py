"""Partition the frozen 319 and 480 cases for the V5 Minecraft run."""

import argparse
import json
import os
from pathlib import Path

from ..generalization.full.jobs import source_rows
from ..generalization.live.task import build
from ..mc_harbor.v4 import BENCH, CONTROL, NAMES, read
from ..world import compact

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
BENCHMARK = BENCH / "contrast/benchmark.json"
PROFILES = {"v5": "v5/policy.npz"}
WORLDS = range(4)


def datasets():
    """Keep the archived order of both suites, omitting the separate V4 language control."""
    original = [dict(row, source_suite=suite) for suite, row in source_rows() if suite != CONTROL]
    contrast = read(BENCHMARK)["cases"]
    if (
        len(original) != 319
        or len(contrast) != 480
        or len({r["id"] for r in original + contrast}) != 799
    ):
        raise ValueError("Expected 799 distinct scored cases")
    return {"original": original, "contrast": contrast}


def specifications():
    sources = datasets()
    parts = [[] for _ in WORLDS]
    for suite in NAMES:
        rows = [r for r in sources["original"] if r["source_suite"] == suite]
        if suite == NAMES[0]:
            if [r["family"] for r in rows] != ["beacon-build"]:
                raise ValueError("Unexpected original beacon")
            parts[0].extend(rows)
        else:
            if len(rows) != 159:
                raise ValueError(suite)
            for i, row in enumerate(rows):
                parts[1 + i % 3].append(row)

    sites = {}
    for row in sources["contrast"]:
        sites.setdefault(row["site"], []).append(row)
    fast = []
    for quartet in sites.values():
        if len(quartet) != 4:
            raise ValueError("Expected four instructions per site")
        if any(row["family"] == "beacon-build" for row in quartet):
            parts[0].extend(quartet)
        else:
            fast.append(quartet)
    # Round-robin the larger jobs first, using witness lengths only for scheduling.
    fast.sort(key=lambda rows: -sum(len(r["plan"]) for r in rows))
    for i, quartet in enumerate(fast):
        parts[1 + i % 3].extend(quartet)
    if [len(part) for part in parts] != [9, 266, 262, 262]:
        raise ValueError("Unexpected tick split")

    # Match the original task schema. No witness actions or grouping metadata
    # are needed at runtime, and the Docker targets stay outside the agent input.
    fields = ("id", "family", "fixture", "target", "flexible")
    jobs = [
        dict(profiles=PROFILES, cases=[{k: row[k] for k in fields if k in row} for row in part])
        for part in parts
    ]
    return json.loads(compact(jobs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=int, choices=WORLDS)
    index = parser.parse_args().world
    spec = specifications()[index]
    path = Path(os.environ["TB_MC_ROOT"]) / "matched.json"
    with path.open("x") as stream:
        stream.write(compact(spec) + "\n")
    build(path)
