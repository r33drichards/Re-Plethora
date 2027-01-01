"""Partition the original scored rows and control into matched live Harbor jobs."""

from __future__ import annotations

import json
import os
from pathlib import Path

from ...mc_harbor.v4 import BENCH, CONTROL, NAMES, digest, read, suites
from ...world import compact
from ..live.task import build

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
PROFILES = {
    "v4": "models/unified.npz",
    "wording": "generalization/weights/wording-1901.npz",
    "both": "generalization/weights/both-1901.npz",
}
WORLDS = range(5)


def verify_weights():
    metadata = read(HERE.parent / "results/training.json")
    expected = {r["arm"]: r["sha256"] for r in metadata["runs"] if r["seed"] == 1901}
    expected["v4"] = metadata["parent_sha256"]
    pilot = read(HERE.parent / "live/results/pilot/generalization/model.json")
    for profile, path in PROFILES.items():
        if digest(BENCH / path) != expected[profile] or expected[profile] != pilot[path]:
            raise ValueError(f"Wrong pilot checkpoint for {profile}")


def source_rows():
    cases = suites()
    return [(suite, row) for suite in (*NAMES, CONTROL) for row in cases[suite][0]]


def specifications():
    verify_weights()
    rows = source_rows()
    normal = [row for suite, row in rows if suite in (NAMES[0], CONTROL)]
    fast = [row for suite, row in rows if suite in NAMES[1:]]
    # Split each original 159-case suite by even and odd row index.
    # The parallel servers use identical settings to the original accelerated worlds.
    parts = [normal, fast[:159:2], fast[1:159:2], fast[159::2], fast[160::2]]
    if [len(p) for p in parts] != [2, 80, 79, 80, 79]:
        raise ValueError("Unexpected case counts")
    ids = [r["id"] for part in parts for r in part]
    if len(set(ids)) != 320 or set(ids) != {r["id"] for _, r in rows}:
        raise ValueError("Duplicate or missing trial")
    keys = ("id", "family", "fixture", "target", "flexible")
    specs = [
        dict(profiles=PROFILES, cases=[{k: r[k] for k in keys if k in r} for r in part])
        for part in parts
    ]
    return json.loads(compact(specs))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=int, choices=WORLDS)
    args = parser.parse_args()
    job = specifications()[args.world]
    path = Path(os.environ["TB_MC_ROOT"]) / "matched.json"
    with path.open("x") as f:
        f.write(compact(job) + "\n")
    build(path)
