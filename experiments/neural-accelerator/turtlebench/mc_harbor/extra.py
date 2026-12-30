"""Re-index the eight archived Harbor tasks without regenerating any held-out goals.

Only id, family and fixture belong to the public task. The other fields are used
by the builder, verifier and coverage audit. No solutions are loaded here.
"""
from pathlib import Path
import json

from ..scenes import dataset
from ..world import compact

HERE = Path(__file__).resolve().parents[1]
FOLLOW = ("repeat", "blind", "intent", "reserve")
RANGE = ("fuel-sweep", "fuel-transfer")
COUNTS = dict(zip((*FOLLOW, *RANGE, "review", "stress"), (102, 102, 36, 36, 12, 24, 276, 60)))


def read_task(folder):
    """Pair public worlds with their private targets in the original order."""
    path = HERE / folder
    text = (path / "instruction.md").read_text()
    fixtures = json.loads(text.split("\nWorlds\n", 1)[1])
    targets = json.loads((path / "tests/targets.json").read_text())
    if fixtures != [row["fixture"] for row in targets]:
        raise ValueError(f"Public and verifier fixtures differ in {folder}")
    return targets


def groups():
    # The archived calibration review annotates exact copies of the anonymous
    # follow/range targets with the IDs and families used by the original jobs.
    review = read_task("cal_tasks/review")
    stress = read_task("cal_tasks/stress")
    out = {}
    for suite in COUNTS:
        if suite in FOLLOW:
            folder = f"follow_tasks/{suite}"
            metadata = [r for r in review if r["group"] == suite]
        elif suite in RANGE:
            folder = f"range_tasks/{suite}"
            metadata = [r for r in review if r["group"] == "reserve" and r["family"] == suite]
        else:
            folder = f"cal_tasks/{suite}"
            metadata = review if suite == "review" else stress
        targets = read_task(folder)
        if len(targets) != COUNTS[suite]:
            raise ValueError(f"Unexpected number of worlds in {folder}")
        rows = []
        for index, (row, meta) in enumerate(zip(targets, metadata, strict=True)):
            flexible = row.get("flexible", suite in RANGE)
            if any(row[k] != meta[k] for k in row) or flexible != meta["flexible"]:
                raise ValueError(f"World or target mismatch in {folder} at index {index}")
            rows.append(dict(id=meta["id"], family=meta["family"], fixture=row["fixture"],
                             target=row["target"], flexible=flexible, source=folder))
        if len({r["id"] for r in rows}) != len(rows):
            raise ValueError(f"Duplicate case ID in {folder}")
        out[suite] = (rows, ["v3"])
    return out


def signature(row, profile="v3"):
    """Match the full evaluation contract. The ID and source are provenance only."""
    return compact([profile, row["family"], row["fixture"], row["target"], row.get("flexible", False)])


def unique_groups():
    seen = {signature(r) for r in dataset("test")}
    out = {}
    for suite, (rows, profiles) in groups().items():
        new = []
        for row in rows:
            key = signature(row)
            if key not in seen:
                seen.add(key)
                new.append(row)
        if new:
            out[suite] = (new, profiles)
    return out


def extra_groups():
    """Balance two live servers by public budget, preserving order in each split."""
    rows = [r for batch, _ in unique_groups().values() for r in batch]
    if len(rows) != 216 or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Expected 216 distinct additional evaluations")
    # Distribute each adjacent pair within a budget class between the servers.
    order = sorted(range(len(rows)), key=lambda i: -rows[i]["fixture"]["budget"])
    halves = [[], []]
    load = [0, 0]
    for n in range(0, len(order), 2):
        lighter = int(load[1] < load[0])
        for j, idx in enumerate(order[n:n+2]):
            which = lighter ^ j
            load[which] += rows[idx]["fixture"]["budget"]
            halves[which].append(idx)
    return {f"extra{i+1}": ([rows[k] for k in sorted(ids)], ["v3"]) for i, ids in enumerate(halves)}
