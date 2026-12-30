"""Supplementary ledger diagnostics. Never modifies the official Harbor grades."""

import argparse
import json
import re
from collections import Counter
from hashlib import sha256

from ..mc_harbor.collect import verify_case
from ..mc_harbor.grade import stacks
from ..world import DIRECTIONS, HEADINGS, add
from .compare import group_by, load, require
from .jobs import HERE, RESULTS, WORLDS

# Manual reading of the frozen prompts. Scope is explicit cargo destinations and
# relative order between placements, not general path or sequencing compliance.
CARGO = (
    "routes-intake-4", "routes-single-pickup-3", "routes-port-pickup-2", "routes-end-pickup-4",
)
ORDER = {
    "left to right": ["building-crossbeam-1", "building-sill-1"],
    "outward": [
        "building-quarry-1", "building-fork-1", "building-fork-2", "building-reverse-run-1",
        "building-reverse-run-2", "routes-trench-1",
    ],
    "upward": [
        "building-quarry-2", "building-outcrop-1", "building-square-pit-3", "building-gold-turn-4",
        "green-replacement-post-3", "industry-retaining-wall-1",
    ],
    "base before beacon": ["routes-beacon-gold-1"],
}
# A stated start/end of a structure or a list of materials may be spatial only.
# Report departures from these possible readings separately.
AMBIGUOUS = {
    "outward": [
        "building-low-tunnel-1", "building-outcrop-4", "building-alternating-1",
        "building-gold-turn-1", "building-counterweight-1", "building-counterweight-2",
    ],
    "upward": [
        "building-quarry-3", "building-split-deck-4", "building-alternating-2", "building-braced-post-1",
        "building-mirror-2", "building-warehouse-4", "building-gold-turn-2",
    ],
    "base before beacon": ["routes-beacon-emerald-1"],
}


def placements(records):
    """Recover placement positions from the Java pre-command pose and CC receipt."""
    for record in records[1:-1]:
        reply = record["response"]
        receipt, = reply["steps"]
        action = receipt["command"]
        if action in ("place", "placeUp", "placeDown") and receipt["ok"]:
            before = reply["before"]
            front = DIRECTIONS[HEADINGS.index(before["facing"])]
            offset = {"place": front, "placeUp": (0, 1, 0), "placeDown": (0, -1, 0)}[action]
            yield add(before["pos"], offset)


def out_of_order(rule, facing, positions):
    # The fork paths have a single elbow and get farther out at every placement.
    right = DIRECTIONS[(HEADINGS.index(facing) + 1) % 4]
    rank = {
        "left to right": lambda p: sum(x * y for x, y in zip(p, right)),
        "outward": lambda p: abs(p[0]) + abs(p[2]),
        "upward": lambda p: p[1],
        "base before beacon": lambda p: p[1],
    }[rule]
    values = [rank(p) for p in positions]
    return values != sorted(values)


def matching_siblings(profile, episode, records, site):
    """Keep the actual request and IDs, test only the other contracts at this site."""
    matches = []
    for other in site:
        if other["id"] == episode["id"]:
            continue
        # Preserve identity and observations to let the *same* unmodified verifier
        # check the session, readings, edits, receipts, final state and settling.
        # Candidate hardware equality is checked by the caller.
        fixture = dict(other["fixture"], goal=episode["fixture"]["goal"])
        contract = dict(other, id=episode["id"], fixture=fixture)
        if verify_case(contract, profile, episode, records)["success"]:
            matches.append(other["id"])
    return matches


def counted(ids):
    keys = sorted(ids)
    return dict(count=len(keys), ids=keys)


def ledger(folder, episode):
    archive, session = episode["archive"], episode["session"]
    require(archive in {f"world-{i}" for i in WORLDS} and type(session) is int, "Bad ledger address")
    path = folder / archive / "ledger" / f"{session}.jsonl"
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source]


def breakdown(episodes, off_diagonal):
    """Count each failure once. The goal shuffle is an exact expectation over archived verdicts."""
    outcomes = Counter()
    failed_calls, first_calls = Counter(), Counter()
    for ep in episodes.values():
        trace = ep["trace"]
        failed = [e["action"] for e in trace if not e["ok"]]
        if ep["success"]:
            outcomes["passed"] += 1
        elif failed:
            outcomes["command_failed"] += 1
            failed_calls[failed[0]] += 1
            if not trace[0]["ok"]:
                first_calls[failed[0]] += 1
        elif trace[-1]["action"] != "stop":
            outcomes["loop_or_budget"] += 1
        elif len(trace) == 1:
            outcomes["stopped_immediately"] += 1
        else:
            outcomes["stopped_incorrect"] += 1
    return dict(
        outcomes=dict(outcomes),
        failed_commands=dict(failed_calls.most_common()),
        failed_first_calls=dict(first_calls.most_common()),
        other_goal_hits=off_diagonal,
        expected_passes_after_within_site_shuffle=(outcomes["passed"] + off_diagonal) / 4,
    )


def audit_profile(folder, profile, episodes, specs, sites):
    fuel, cargo, matches, stops = [], [], {}, []
    off_diagonal = 0
    rules = {key: rule for group in (ORDER, AMBIGUOUS) for rule, keys in group.items() for key in keys}
    order, ambiguous = {}, {}
    for key, episode in episodes.items():
        spec = specs[key]
        records = ledger(folder, episode)
        verdict = verify_case(spec, profile, episode, records)
        require(all(episode[k] == v for k, v in verdict.items()), f"Ledger mismatch at {profile}/{key}")
        targets = matching_siblings(profile, episode, records, sites[spec["site"]])
        off_diagonal += len(targets)
        if not verdict["success"]:
            if verdict["errors"] == ["fuel"]:
                fuel.append(key)
            if targets:
                matches[key] = targets
                if not verdict["calls"]:
                    stops.append(key)
            continue
        if key in CARGO and stacks(verdict["after"]["inventory"]) != sorted(spec["target"]["state"]["items"]):
            cargo.append(key)
        if key in rules:
            rule = rules[key]
            positions = list(placements(records))
            require(len(positions) >= 2, f"Missing placements at {profile}/{key}")
            if out_of_order(rule, spec["fixture"]["facing"], positions):
                bucket = ambiguous if key in AMBIGUOUS.get(rule, []) else order
                bucket[key] = [list(p) for p in positions]

    passed = sum(e["success"] for e in episodes.values())
    return dict(
        cases=len(episodes), passed=passed, failed=len(episodes) - passed,
        diagnostic=breakdown(episodes, off_diagonal),
        fuel_only=counted(fuel), wrong_cargo_slot=counted(cargo),
        placement_order=dict(**counted(order), positions=order),
        ambiguous_order=dict(**counted(ambiguous), positions=ambiguous),
        sibling_matches=dict(**counted(matches), targets=matches),
        stop_only_sibling_matches=counted(stops),
    )


def sensitivity(folder):
    specs, episodes, _ = load(folder)
    sites = group_by(specs.values(), "site")
    for site, rows in sites.items():
        starts = [{k: v for k, v in r["fixture"].items() if k not in ("budget", "goal")} for r in rows]
        require(len(rows) == 4 and all(s == starts[0] for s in starts), f"Different starts at {site}")
    scope = [*CARGO, *(key for group in (ORDER, AMBIGUOUS) for keys in group.values() for key in keys)]
    require(len(scope) == len(set(scope)) and set(scope) <= specs.keys(), "Check prompt annotations")
    return dict(
        benchmark_sha256=sha256((HERE / "benchmark.json").read_bytes()).hexdigest(),
        notes=[
            "Supplementary diagnostics only. Official outcomes are unchanged.",
            "Fuel-only cases have exactly one verifier error, fuel. This does not imply a valid route.",
            "Cargo and placement checks apply only to passes on the listed instructions.",
            "Placement order compares successive positions in starting world coordinates. "
            "Outward uses horizontal Manhattan distance. Crossbeam uses literal left-to-right order.",
            "Ambiguous cases describe geometry that could suggest an order. They are listed separately.",
            "Sibling matches are failed runs satisfying another official contract at the same site, "
            "including its edit permissions, budget and settling checks. The original goal remains logged.",
            "Count each failed run once, even if multiple targets match. Stop-only matches are a subset.",
            "The shuffle diagnostic randomly reassigns the four logged attempts to the four objectives "
            "at a site, including their original objective. Its exact expected pass count is the sum of "
            "all 16 verdicts per site divided by four. This is an offline analysis of the same live runs.",
            "Failure categories are mutually exclusive. A failed CC call takes precedence over missing stop.",
        ],
        cargo_slot_cases=CARGO, placement_rules=ORDER, ambiguous_rules=AMBIGUOUS,
        profiles={name: audit_profile(folder, name, rows, specs, sites) for name, rows in episodes.items()},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="contrast480")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]{1,42}", args.run):
        parser.error("Expected a run ID")
    dest = RESULTS / args.run / "sensitivity.json"
    report = sensitivity(dest.parent)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.check:
        require(dest.read_text(encoding="utf-8") == text, "Different sensitivity.json")
    else:
        dest.write_text(text, encoding="utf-8")
    for name, row in report["profiles"].items():
        print(name, {k: v["count"] for k, v in row.items() if isinstance(v, dict) and "count" in v})
