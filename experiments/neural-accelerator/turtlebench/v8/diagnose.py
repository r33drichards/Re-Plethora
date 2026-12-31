"""Post-hoc diagnostics from two verified Minecraft archives. No policy calls or training."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from ..mc_harbor.collect import verify_case
from ..v6.analyze import require
from ..v7.jobs import RESULTS as PREVIOUS
from ..world import HEADINGS, DIRECTIONS, block_id, command
from .analyze import MATCHED, MODELS, PAIRS, SIZES
from .jobs import RESULTS, digest, read
from .spatial import JOBS, scene


@lru_cache(maxsize=12)
def specifications(world):
    return {r["id"]: r for r in read(world / "spec.json")["cases"]}


def verify_receipts(spec, model, case, records):
    """Regrade from Java, also requiring the submitted ok flags to match CC exactly."""
    outcome = verify_case(spec, model, case, records)
    require(all(case[k] == v for k, v in outcome.items()), f"Grade mismatch at {case['id']}")
    steps = [e for e in case["trace"] if e["action"] != "stop"]
    for step, record in zip(steps, records[1:-1], strict=True):
        receipt, = record["response"]["steps"]
        cmd = command(step["action"])
        require(record["request"]["commands"] == [cmd] and
                [receipt["command"], *receipt["args"]] == ([cmd] if isinstance(cmd, str) else cmd)
                and receipt["ok"] == step["ok"], f"Receipt mismatch at {case['id']}")
    return len(steps)


def load(folder, suite, name, audit):
    path = folder / suite / name / "combined.json"
    doc = read(path)
    require(doc["profile"] == name, f"Unexpected profile in {path}")
    audit["sha256"][f"{suite}/{name}"] = digest(path)
    if name != "reference":
        checkpoint = doc["checkpoint_sha256"]
        require(checkpoint and audit["models"].setdefault(name, checkpoint) == checkpoint,
                f"Checkpoint changed in {path}")
    rows = {r["id"]: r for r in doc["cases"]}
    require(len(rows) == len(doc["cases"]) == SIZES[suite], f"Bad case IDs in {path}")
    for key, case in rows.items():
        world = folder / case["archive"]
        spec = specifications(world)[key]
        require(case["fixture"] == spec["fixture"], f"Fixture mismatch at {key}")
        ledger = world / "ledger" / f"{case['session']}.jsonl"
        records = [json.loads(line) for line in ledger.read_text().splitlines()]
        audit["commands"] += verify_receipts(spec, name, case, records)
        audit["episodes"] += 1
        if suite in MATCHED:
            case["_target"] = spec["target"]
    return rows


def stability(before, after):
    """By default array order is significant, including the order of sensor returns."""
    require(before.keys() == after.keys(), "Task sets differ")
    outcome = Counter()
    changes = 0
    for key, a in before.items():
        b = after[key]
        require(a["fixture"] == b["fixture"], f"Different fixture at {key}")
        x, y = a["trace"], b["trace"]
        outcome["initial_reading_changed"] += x[0]["obs"] != y[0]["obs"]
        outcome["first_changed"] += x[0]["action"] != y[0]["action"]
        outcome["path_changed"] += [s["action"] for s in x] != [s["action"] for s in y]
        outcome["gains"] += b["success"] and not a["success"]
        outcome["losses"] += a["success"] and not b["success"]
        if a["success"] != b["success"]:
            changes += 1
    return dict(n=len(before), grade_changed=changes, **outcome)


def job(op, delta, facing):
    """Resolve the absolute edit or movement in the initial turtle frame."""
    h = HEADINGS.index(facing)
    offsets = [DIRECTIONS[(h+i) % 4] for i in range(4)] + [(0,1,0), (0,-1,0)]
    if tuple(delta) not in offsets:
        return None
    label = op + " " + ("front", "right", "back", "left", "above", "below")[offsets.index(tuple(delta))]
    return label if label in JOBS else None


def distance(case):
    """Straight-line displacement required by the endpoint. Edits are stationary."""
    start = case["trace"][0]["obs"]["pos"]
    end = case["_target"]["state"]["pos"]
    changes = [abs(x-y) for x, y in zip(start, end, strict=True) if x != y]
    require(len(changes) <= 1, "Cannot assign one direction to a diagonal endpoint")
    return sum(changes)


def requested(case):
    """Project the grader endpoint onto JOBS. Move labels carry direction only."""
    target = case["_target"]
    state = target["state"]
    if target["allowed"]:
        (op, point), = target["allowed"]
        if op == "place":
            material, = [block_id(r[3]) for r in state["blocks"] if r[:3] == point]
            op = material
    else:
        op, point = "move", state["pos"]
    start = case["trace"][0]["obs"]
    delta = [x-y for x, y in zip(point, start["pos"], strict=True)]
    if op == "move":
        length = distance(case)
        require(length > 0, "No movement or edit in endpoint")
        delta = [n // length for n in delta]
    return job(op, delta, start["facing"])


def travel(case, wanted):
    """Separate commitment, displacement along the correct ray, and full grade."""
    length = distance(case)
    start = case["trace"][0]["obs"]
    end = case["_target"]["state"]["pos"]
    actual = case["after"]["pos"]
    correct = case["trace"][0]["routing"]["job"] == wanted
    partial = length > 1 and all(
        (x-a)*length == (b-a)*(length-1)
        for a, b, x in zip(start["pos"], end, actual, strict=True)
    )
    return dict(n=1, one_block=length == 1, two_blocks=length == 2,
                direction_matched=correct, direction_matched_and_passed=correct and case["success"],
                one_block_short=partial, direction_matched_one_block_short=correct and partial,
                reached_destination=actual == end, passed=case["success"])


def first_effect(case):
    """First movement, dig or placement actually accepted, ignoring turns and selection."""
    start = case["trace"][0]["obs"]
    for step in case["trace"]:
        obs, action = step["obs"], step["action"]
        if not step["ok"] or action.startswith(("turn", "select")):
            continue
        direction = DIRECTIONS[HEADINGS.index(obs["facing"])]
        if action in ("forward", "back", "up", "down"):
            op = "move"
            if action == "back":
                direction = tuple(-n for n in direction)
        elif action.startswith("dig"):
            op = "dig"
        elif action.startswith("place"):
            op, = [name for s, name, n in obs["items"] if s == obs["slot"] and n]
        else:
            continue
        if action.lower().endswith("up"):
            direction = (0,1,0)
        if action.lower().endswith("down"):
            direction = (0,-1,0)
        return job(op, direction, start["facing"])
    return None


def choices(row, wanted, other):
    opening = row["trace"][0]["routing"]
    selected = opening["job"]
    require(selected is None or selected in JOBS, f"Unknown job for {row['id']}")
    require(all(s["routing"]["job"] == selected for s in row["trace"]), f"Job changed for {row['id']}")
    conditional = opening["route"] == "conditional"
    alternatives = opening["alternatives"] if conditional else []
    if conditional:
        require(alternatives[opening["branch"]] == selected, f"Branch disagrees at {row['id']}")
    both = set(alternatives) == {wanted, other}
    right = selected == wanted
    effect = first_effect(row)
    passed = row["success"]
    return dict(
        n=1, passed=passed, conditional=conditional, direct=opening["route"] == "direct",
        general=opening["route"] == "general", target_in_options=wanted in alternatives,
        both_options=both, chose_correct_with_both=both and right,
        correct_job=right, correct_job_passed=right and passed,
        correct_job_failed=right and not passed, different_job=selected is not None and not right,
        different_job_passed=selected is not None and not right and passed,
        no_job=selected is None, no_job_passed=selected is None and passed,
        correct_job_rejected_command=right and any(not step["ok"] for step in row["trace"]),
        first_effect_matches_job=selected is not None and effect == selected,
        first_effect_matches_target=effect == wanted, no_effect=effect is None,
    )


def scene_pair(a, b, old_a, old_b):
    first, second = a["trace"][0], b["trace"][0]
    x, u = scene(first["obs"])
    y, v = scene(second["obs"])
    p, q = first["routing"], second["routing"]
    older = [r["trace"][0] for r in (old_a, old_b)]
    return dict(
        n=1, same_text=first["request"] == second["request"],
        raw_changed=first["obs"] != second["obs"],
        matched_readings=first["obs"] == older[0]["obs"] and second["obs"] == older[1]["obs"],
        v7_bits_changed=older[0]["features"] != older[1]["features"],
        v7_first_changed=older[0]["action"] != older[1]["action"],
        tokens_changed=not np.array_equal(x, y),
        token_multiset_changed=Counter(r.tobytes() for r in x) != Counter(r.tobytes() for r in y),
        facts_changed=not np.array_equal(u, v),
        v8_first_changed=first["action"] != second["action"],
        v8_job_changed=p["job"] != q["job"],
        v8_both_conditional=p["route"] == q["route"] == "conditional",
        v8_branch_changed=p["route"] == q["route"] == "conditional" and p["branch"] != q["branch"],
        v8_both_jobs_correct=p["job"] == requested(a) and q["job"] == requested(b),
        v8_both_passed=a["success"] and b["success"],
    )


def matched(profiles, witnesses, identical):
    """Each scene pair supplies four request pairs. Count each request pair once."""
    current = profiles["v8"]
    require(current.keys() == witnesses.keys(), "Missing reference cases")
    twins = defaultdict(list)
    targets = {}
    for key, case in current.items():
        witness = witnesses[key]
        require(witness["fixture"] == case["fixture"] and witness["_target"] == case["_target"],
                f"Witness differs at {key}")
        targets[key] = requested(case)
        require(targets[key] is not None, f"Unclassified target at {key}")
        if witness["success"]:
            require(targets[key] == first_effect(witness), f"Witness disagrees at {key}")
        twins[case["pair"], case["slot"]].append(key)
    total, per_rule = defaultdict(Counter), defaultdict(lambda: defaultdict(Counter))
    for a, b in twins.values():
        x, y = current[a], current[b]
        require(x["rule"] == y["rule"] and x["truth"] != y["truth"] and targets[a] != targets[b],
                f"Incompatible matched pair at {a}")
        pair = scene_pair(x, y, profiles["v7"][a], profiles["v7"][b])
        require(pair["same_text"] == identical, f"Unexpected wording at {a}")
        for group in (total, per_rule[x["rule"]]):
            group["pairs"].update({k: int(v) for k, v in pair.items()})
        for key, other in ((a, b), (b, a)):
            stats = choices(current[key], targets[key], targets[other])
            stats["witness_confirmed"] = witnesses[key]["success"]
            trip = travel(current[key], targets[key]) if distance(current[key]) else None
            for group in (total, per_rule[x["rule"]]):
                group["choices"].update({k: int(v) for k, v in stats.items()})
                if trip:
                    group["trips"].update({k: int(v) for k, v in trip.items()})
    return dict(**total, by_rule=per_rule)


def diagnose(archive, previous):
    require(archive.resolve() != previous.resolve(), "Use distinct run archives")
    specifications.cache_clear()
    repeat, current, details = {}, {}, {}
    audit = {name: dict(episodes=0, commands=0, models={}, sha256={}) for name in ("previous", "current")}
    for suite in SIZES:
        profiles = {m: load(archive, suite, m, audit["current"]) for m in MODELS}
        current[suite] = {f"{a}-{b}": stability(profiles[b], profiles[a]) for a, b in PAIRS}
        if suite != "transfer":
            repeat[suite] = {}
            for model in ("v6", "v7"):
                old = load(previous, suite, model, audit["previous"])
                require(audit["previous"]["models"][model] == audit["current"]["models"][model],
                        f"Repeat checkpoint changed for {model}")
                repeat[suite][model] = stability(old, profiles[model])
        if suite in MATCHED:
            earlier = suite == "rules"
            witness = load(previous if earlier else archive, suite, "reference",
                           audit["previous" if earlier else "current"])
            details[suite] = matched(profiles, witness, not earlier)
    return dict(
        audit=audit, repeat=repeat, current=current, matched=details,
        method=dict(
            repeat="Same V6 and V7 checkpoints across two Minecraft runs. V8 has no prior run. "
                   "Order of sensor returns matters. Paths include stop.",
            current="Same-run comparisons. Gains favor the first named model.",
            pairs="Counts matched requests. Rules changes wording across states. Transfer keeps text fixed. "
                  "Tokens and facts come from the V8 scene encoder. A difference does not establish its use.",
            choices="Requested jobs come from the grader endpoint and are checked against successful live "
                    "witnesses. Both options means the conditional route identified both target jobs in "
                    "either order. First effect is the first accepted movement, dig or placement. "
                    "A movement job matches direction only. Travel distance is absent from the job "
                    "vocabulary. Only a full graded episode establishes success.",
            trips="Rules requires one block of travel, Transfer two. One block short means the "
                  "turtle finished one block along the correct two-block ray. Reaching the "
                  "destination alone does not check heading, fuel, slot, or stop.",
        ),
    )


def run(archive, previous, check=False):
    report = diagnose(archive, previous)
    path = archive / "diagnostics.json"
    payload = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    if check:
        require(path.read_bytes() == payload, "Diagnostics differ from the verified archive")
    else:
        path.write_bytes(payload)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=RESULTS / "v8live")
    parser.add_argument("--previous", type=Path, default=PREVIOUS / "v7live")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.archive, args.previous, args.check)
    print("Repeats", result["repeat"])
    for name, data in result["matched"].items():
        print(name, data["pairs"], data["choices"])
