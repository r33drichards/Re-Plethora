"""Generate matched extensions, disjoint validation and test challenges and live cases."""

import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random

from ..unified import WEIGHTS, features
from ..world import DIRECTIONS, HEADINGS, World, compact, verify

HERE = Path(__file__).resolve().parent
TB = HERE.parent
RESULTS = HERE / "results"
ARMS = ("replay", "layout", "wording", "both")
SEEDS = (1901, 1902, 1903)
PAIRS = (("bridge", "stairs"), ("timber", "tree"), ("tunnel", "ore"))
FAMILIES = sum(PAIRS, ())
EPOCHS = 6
LIVE_SAMPLE = ((0, 0), (4, 2), (8, 4), (9, 5))  # site and text indices fixed before fitting
SPLITS = ("augment", "validation", "test")


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check(value, msg):
    if not value:
        raise ValueError(msg)


def v4_rows():
    data = TB / "training_data/v4.jsonl"
    info = read(WEIGHTS.with_suffix(".json"))
    for path in (data, WEIGHTS):
        check(digest(path) == info["sha256"][path.name], str(path))
    return [json.loads(line) for line in data.read_text().splitlines()]


def labels(family, n):
    steps = {
        "bridge": ["placeDown"] + ["forward", "placeDown"] * (n - 1),
        "stairs": ["placeDown"] + ["up", "forward", "placeDown"] * (n - 1),
        "tree": ["dig"] + ["up", "dig"] * (n - 1),
        "timber": ["dig"] + ["up", "dig"] * (n - 1) + ["down"] * (n - 1) + ["dropDown"],
        "tunnel": ["dig", "forward"] * n,
        "ore": ["dig"],
    }
    return steps[family] + ["stop"]


def change(old, group, n, mask):
    # Hold facing, materials, fuel and inventory types fixed. Change the structure
    # length and the occupancy of six cells flanking the start. Continue the
    # stone ledges up beside taller work or over the tunnel, clear of its path.
    d = HEADINGS.index(old["facing"])
    front, right = DIRECTIONS[d], DIRECTIONS[(d + 1) % 4]

    def cell(f, y, r, name):
        return [front[0] * f + right[0] * r, y, front[2] * f + right[2] * r, name]

    blocks = [b for b in old["blocks"] if abs(b[0]) == abs(b[2]) == 2]
    items = old["items"]
    if group == "bridge":
        items = [[1, old["items"][0][1], n]]
        blocks.extend(cell(j, -1, 0, "air") for j in range(n))
    elif group == "timber":
        wood = next(b[3] for b in old["blocks"] if b[3].endswith("_log"))
        blocks.extend(cell(1, j, 0, wood) for j in range(n))
        blocks.extend([cell(1, n, 0, wood[:-4] + "_leaves[persistent=true]"), cell(0, -1, 0, "chest")])
    else:
        ore = next(b[3] for b in old["blocks"] if b[3].endswith("_ore"))
        blocks += [cell(j, 0, 0, ore if j % 2 else "stone") for j in range(1, n + 1)]
        blocks.append(cell(n + 1, 0, 0, "bedrock"))
    for bit in range(6):
        if mask & (1 << bit):
            side, advance = (-1 if bit < 3 else 1), bit % 3 - 1
            height = n - 1 if group == "timber" else 1
            blocks.extend(cell(advance, y, side, "stone") for y in range(-1, height))
    if group == "tunnel":
        blocks.extend(cell(j, 1, 0, "stone") for j in range(1, n + 1) if mask & (1 << (j % 6)))
    check(len({tuple(b[:3]) for b in blocks}) == len(blocks), "duplicate cell")
    return dict(old, blocks=blocks, items=items)


def make_row(split, family, i, n, fixture, mask):
    w = World(fixture)
    plan = labels(family, n)
    for a in plan:
        check(w.step(a), str((fixture, a, w.errors)))
    target = dict(state=w.state(), allowed=[[op, list(pos)] for op, pos in w.edits])
    check(verify(fixture, target, plan)["success"], "teacher")
    return dict(
        id=f"{split}-{family}-{i:02d}",
        family=family,
        site=i,
        length=n,
        mask=mask,
        fixture=fixture,
        plan=plan,
        target=target,
    )


def build():
    source = v4_rows()
    text = read(HERE / "wording.json")
    text["familiar"] = {r["family"]: r["goals"] for r in source if r["family"] in FAMILIES}
    old = {(r["family"], compact(r["fixture"]), tuple(r["plan"])) for r in source}
    previous = read(TB / "mc_harbor/results/v4/combined.json")
    archived = [*previous["cases"], previous["control"]]

    def clean(s):
        return re.sub("[^a-z0-9]", "", s.lower())

    used = {clean(g) for row in source for g in row["goals"]}
    used.update(clean(row["fixture"]["goal"]) for row in archived)
    for split in SPLITS:
        check(set(text[split]) == set(FAMILIES), "families")
        for goals in text[split].values():
            check(len(goals) == 6, "six wordings")
            for g in goals:
                check(clean(g) not in used, "prompt overlap " + g)
                used.add(clean(g))

    def vectors(f):
        return bytes(map(int, features(World(f).observe())))

    seen = {vectors(r["fixture"]) for r in source}
    seen.update(bytes(r["trace"][0]["features"]) for r in archived)
    masks = list(range(1, 64))
    Random(183).shuffle(masks)
    layouts = {k: [] for k in ("familiar", *SPLITS)}
    for group, alternate in PAIRS:
        unit = "placeDown" if group == "bridge" else "dig"
        originals = [r["fixture"] for r in source if r["family"] == group and r["plan"].count(unit) == 3]
        check(len(originals) == 12, group)
        for i, base in enumerate(originals):
            for family in (group, alternate):
                check((family, compact(base), tuple(labels(family, 3))) in old, "replay not from V4")
                layouts["familiar"].append(make_row("familiar", family, i, 3, base, 0))
                for k, split in enumerate(SPLITS):
                    n = (2, 4, 4, 2)[i % 4] if k == 0 else 3 + i % 3
                    mask = masks[12 * k + i]
                    layouts[split].append(
                        make_row(split, family, i, n, change(base, group, n, mask), mask)
                    )
    for k in SPLITS:
        current = {vectors(r["fixture"]) for r in layouts[k]}
        check(len(current) == 36, f"{k} collapsed to {len(current)} sensor states")
        check(not current & seen, f"sensor leakage in {k}")
        seen |= current

    def freq(group):
        return Counter((r["family"], a) for r in group for a in r["plan"])

    check(freq(layouts["familiar"]) == freq(layouts["augment"]), "family / action budget mismatch")
    check(sum(freq(layouts["augment"]).values()) == 456, "decision budget")
    return layouts, text


def segment(layouts, text, split, condition):
    a = split if condition in ("layout", "both") else "familiar"
    b = split if condition in ("wording", "both") else "familiar"
    return [(row, text[b][row["family"]]) for row in layouts[a]]


def publish():
    layouts, text = build()
    RESULTS.mkdir(exist_ok=True)
    cases = []
    for row, goals in segment(layouts, text, "test", "both"):
        for i, j in LIVE_SAMPLE:
            if i == row["site"]:
                cases.append(
                    dict(
                        id=row["id"] + f"-g{j}",
                        family=row["family"],
                        target=row["target"],
                        fixture=dict(row["fixture"], goal=goals[j]),
                    )
                )
    check(len(cases) == 24, "live size")
    profiles = {"v4": "models/unified.npz"}
    profiles.update({arm: f"generalization/weights/{arm}-{SEEDS[0]}.npz" for arm in ARMS})
    (HERE / "live").mkdir(exist_ok=True)
    (HERE / "live/job.json").write_text(compact(dict(profiles=profiles, cases=cases)) + "\n")
    (RESULTS / "design.json").write_text(compact(dict(layouts=layouts, wordings=text)) + "\n")
    print("36 matched sites × 2 intents × 6 instructions per condition. 24 prespecified live cases.")


if __name__ == "__main__":
    publish()
