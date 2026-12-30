"""Quantify state overlap and expose systematic per-instruction regressions."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from io import StringIO

from ..unified import features
from ..world import World
from .design import PAIRS, RESULTS, SEEDS, build, check, read


def describe(layouts, texts):
    coverage, earlier = {}, {}
    for name, rows in layouts.items():
        frames, starts = set(), set()
        for row in rows:
            world = World(row["fixture"])
            for j, action in enumerate(row["plan"]):
                bits = bytes(map(int, features(world.observe())))
                if j == 0:
                    starts.add(bits)
                frames.add((row["family"], bits, action))
                check(world.step(action), row["id"])
        words = [len(g.split()) for prompts in texts[name].values() for g in prompts]
        coverage[name] = dict(
            start_vectors=len(starts),
            prompts=len(words),
            mean_words=round(sum(words) / len(words), 2),
            teacher_steps=sum(len(row["plan"]) for row in rows),
            unique_family_features_action=len(frames),
            teacher_overlap={k: len(v & frames) for k, v in earlier.items()},
        )
        earlier[name] = frames
    return coverage


def report():
    layouts, texts = build()
    check(read(RESULTS / "design.json") == dict(layouts=layouts, wordings=texts), "stale split")
    by_id = {r["id"]: r for r in layouts["test"]}
    other = {a: b for x, y in PAIRS for a, b in ((x, y), (y, x))}
    counts = defaultdict(Counter)
    with (RESULTS / "test.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            if row["condition"] != "both":
                continue
            fam, i = row["family"], int(row["wording"])
            actual = row["actions"].split()
            alternate = by_id[f"test-{other[fam]}-{int(row['site']):02d}"]["plan"]
            outcome = "pass" if int(row["success"]) else "alternate" if actual == alternate else "other"
            counts[fam, i, row["arm"], int(row["seed"])][outcome] += 1
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        ["family", "index", "prompt", "model", "seed", "passed", "paired_goal_actions", "other_failures"]
    )
    for (fam, i, arm, seed), stats in sorted(counts.items()):
        check(sum(stats.values()) == 12, "incomplete sites")
        writer.writerow(
            [fam, i, texts["test"][fam][i], arm, seed, stats["pass"], stats["alternate"], stats["other"]]
        )
    check(len(counts) == 36 * (1 + 4 * len(SEEDS)), "missing prompt")
    return {
        "coverage.json": json.dumps(describe(layouts, texts), indent=2) + "\n",
        "by_prompt.csv": out.getvalue(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, data in report().items():
        path = RESULTS / name
        if args.check:
            check(path.read_text() == data, name)
        else:
            path.write_text(data)
        print(name)
