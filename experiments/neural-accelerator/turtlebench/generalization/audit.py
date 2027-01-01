"""Describe overlap in the published V4 training set and 319 Minecraft trials.

Run from the experiment root with the training environment:
python -B -m turtlebench.generalization.audit --check
The archived cases are diagnostic only. No epochs or weights are selected here.
"""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from ..beacon.train import Practice
from ..mc_harbor.v4 import suites
from ..unified import features
from ..world import DIRECTIONS, HEADINGS, World, compact

ROOT = Path(__file__).resolve().parents[1]


def layout(f, relative=False):
    """Keep inventory, block states, entities, chest contents and exact fuel."""
    heading = HEADINGS.index(f["facing"])
    (fx, _, fz), (rx, _, rz) = DIRECTIONS[heading], DIRECTIONS[(heading + 1) % 4]

    def pos(row):
        x, y, z, *rest = row
        return (rx * x + rz * z, y, fx * x + fz * z, *rest) if relative else tuple(row)

    return (
        None if relative else heading,
        f["fuel"],
        tuple(sorted(map(tuple, f["items"]))),
        tuple(sorted(map(pos, f["blocks"]))),
        tuple(sorted(map(pos, f["drops"]))),
        pos(f["fuelChest"]) if "fuelChest" in f else None,
    )


def geometry(f):
    """Coarse comparison independent of material, stock and fuel values."""
    _, _, _, blocks, drops, _ = layout(f, True)
    return (
        tuple((x, y, z, name == "air") for x, y, z, name in blocks),
        tuple(drop[:3] for drop in drops),
    )


def bits(obs):
    v = features(obs)
    assert len(v) == 197 and set(v) <= {0, 1}
    return bytes(map(int, v))


def paired(cases, goals):
    """Compare rewordings only if both observed runs share hardware and grader target."""
    spec = {r["id"]: r for rows, _ in suites().values() for r in rows}
    pairs = defaultdict(dict)
    for r in cases:
        if r["group"] in ("regular", "blind"):
            row = spec[r["id"]]
            assert row["fixture"] == r["fixture"]
            key = (
                r["family"],
                layout(r["fixture"]),
                r["fixture"]["budget"],
                compact(row["target"]),
                row.get("flexible", False),
            )
            assert r["group"] not in pairs[key]
            pairs[key][r["group"]] = r
    counts = defaultdict(Counter)
    changes = []
    for pair in pairs.values():
        a, b = pair["regular"], pair["blind"]
        assert a["trace"][0]["obs"] == b["trace"][0]["obs"]
        assert b["fixture"]["goal"] not in goals
        outcome = (
            ("both_pass" if a["success"] else "blind_only")
            if b["success"]
            else ("regular_only" if a["success"] else "both_fail")
        )
        kind = "regular_goal_seen" if a["fixture"]["goal"] in goals else "both_unseen"
        counts["all"][outcome] += 1
        counts[kind][outcome] += 1
        if a["success"] != b["success"]:
            changes.append({"regular": a["id"], "blind": b["id"], "result": outcome})
    return {"pairs": len(pairs), "outcomes": counts, "changed": changes}


def report():
    source = (
        "training_data/v4.jsonl",
        "training_data/v3.jsonl",
        "models/unified.json",
        "mc_harbor/results/v4/combined.json",
    )
    raw = [(ROOT / name).read_bytes() for name in source]
    train, parent = ([json.loads(s) for s in data.splitlines()] for data in raw[:2])
    model, live = map(json.loads, raw[2:])
    assert train[: len(parent)] == parent
    assert model["sha256"]["v4.jsonl"] == sha256(raw[0]).hexdigest()
    assert model["sha256"]["unified.npz"] == live["checkpoint_sha256"]
    assert len(train) == model["trajectories"] and len(live["cases"]) == 319
    history = [e for e in model["history"] if e["original"] + e["added"] == model["examples"]]

    # Reconstruct the same before-action observations used by train_unified.py.
    exact, relative, episodes, plans, observations = set(), set(), set(), set(), set()
    seen, initial, actions, labels = set(), set(), defaultdict(set), defaultdict(set)
    counts = Counter()
    n = 0
    for row in train:
        f, goals, plan = row["fixture"], row["goals"], tuple(row["plan"])
        assert len(set(goals)) == len(goals) == 6
        seen.update(goals)
        exact.add(layout(f))
        relative.add(layout(f, True))
        episodes.add((layout(f), tuple(sorted(goals)), plan))
        plans.add(plan)
        w = (Practice if row["family"] == "beacon-build" else World)(f)
        for i, action in enumerate(plan):
            obs = w.observe()
            code = bits(obs)
            if i == 0:
                initial.add(code)
            observations.add((compact(obs), action))
            actions[code].add(action)
            for g in goals:
                labels[g, code].add(action)
                counts[g, code, action] += 1
            if not w.step(action):
                raise ValueError((row["id"], action, w.errors))
            n += 1
        assert w.stopped
    assert n == model["teacher_steps"] and sum(counts.values()) == model["examples"]
    shapes = {geometry(r["fixture"]) for r in train}
    stats = dict(
        trajectories=len(train),
        v3_prefix_trajectories=len(parent),
        v3_prefix_steps=sum(len(r["plan"]) for r in parent),
        physical_starts=len(exact),
        rotated_starts=len(relative),
        geometries=len(shapes),
        unique_start_goalset_plan=len(episodes),
        distinct_plans=len(plans),
        unique_goals=len(seen),
        steps=n,
        unique_observation_action=len(observations),
        unique_initial_features=len(initial),
        unique_features=len(actions),
        feature_patterns_with_multiple_labels=sum(len(a) > 1 for a in actions.values()),
        unique_feature_action=sum(map(len, actions.values())),
        examples=model["examples"],
        unique_goal_features=len(labels),
        unique_goal_feature_action=len(counts),
        repeated_examples=model["examples"] - len(counts),
        maximum_multiplicity=max(counts.values()),
        goal_feature_pairs_with_multiple_labels=sum(len(a) > 1 for a in labels.values()),
        first_perfect_training_epoch=history[0]["epoch"],
    )

    cases = live["cases"]
    test_goals = {r["fixture"]["goal"] for r in cases}
    groups = defaultdict(Counter)
    flags = Counter()
    by_shape = defaultdict(Counter)
    failures = []
    for r in cases:
        f, trace = r["fixture"], r["trace"]
        g = f["goal"]
        codes = [bits(e["obs"]) for e in trace]
        assert all(
            v == bytes(e["features"]) and g == e["request"] for v, e in zip(codes, trace, strict=True)
        )
        condition = {
            "physical": layout(f) in exact,
            "rotated": layout(f, True) in relative,
            "geometry": geometry(f) in shapes,
            "goal": g in seen,
            "initial_features": codes[0] in initial,
            "initial_goal_features": (g, codes[0]) in labels,
            "all_features": all(v in actions for v in codes),
            "all_goal_features": all((g, v) in labels for v in codes),
        }
        for key, matched in condition.items():
            flags[key] += int(matched)
        by_shape["seen_geometry" if condition["geometry"] else "new_geometry"][
            ("seen_goal_" if g in seen else "new_goal_") + ("pass" if r["success"] else "fail")
        ] += 1
        for key in (r["group"], "all"):
            outcome = "pass" if r["success"] else "fail"
            groups[key]["cases"] += 1
            groups[key][("seen_goal_" if g in seen else "new_goal_") + outcome] += 1
        if not r["success"]:
            failures.append(dict(id=r["id"], **condition))
    evaluation = dict(
        cases=len(cases),
        unique_physical_starts=len({layout(r["fixture"]) for r in cases}),
        distinct_goals=len(test_goals),
        shared_goals=len(seen & test_goals),
        cases_overlapping_training=flags,
        results_by_wording=groups,
        failures=failures,
        results_by_geometry=by_shape,
        regular_blind=paired(cases, seen),
    )
    return dict(
        sha256={p: sha256(d).hexdigest() for p, d in zip(source, raw, strict=True)},
        definitions=dict(
            physical="Exact relative coordinates, heading, block states, drops, "
            "inventory, fuel and chest contents. No IDs, instruction or budget.",
            rotated="Physical, using right/up/forward coordinates instead of heading.",
            geometry="Rotated block and drop coordinates, distinguishing explicit "
            "air from occupied cells. Ignore names, quantities, fuel and inventory.",
            features="197 pre-action bits including previous action. Exact goal string "
            "is a proxy for its frozen embedding. No stochastic training noise.",
            all_features="All visited frames including errors and early stops. "
            "Overlap is descriptive and does not measure task success.",
        ),
        training=stats,
        evaluation=evaluation,
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable checks.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    path = Path(__file__).with_suffix(".json")
    result = report()
    if parser.parse_args().check:
        assert result == json.loads(path.read_text())
    else:
        path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(result["training"])
    print(result["evaluation"]["cases_overlapping_training"])
    print(result["evaluation"]["regular_blind"]["outcomes"])
