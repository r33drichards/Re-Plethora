"""Post-selection route intervention on archived opening frames only. No command execution."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
import torch

from ..v6.analyze import require
from .analyze import SIZES
from .diagnose import requested, specifications
from .jobs import BENCH, RESULTS, SUITE, digest, read
from .net import Decision, ROUTES, classify, language, sensors
from .policy import WEIGHTS, restore
from .spatial import JOBS, scene


@torch.inference_mode()
def predict(model, request, obs):
    """Compute one parsing and one scene decision, then change only route logits."""
    ids = language([request])
    parsed = model.parse(ids)
    decision, _, _ = model.reason(parsed, *sensors([scene(obs)]))

    def choose(parts):
        route, selected, options, branch = classify(parts, decision, ids)
        name = ROUTES[int(route[0])]
        return dict(route=name, job=None if name == "general" else JOBS[int(selected[0])],
                    alternatives=[JOBS[int(i)] for i in options[0]] if name == "conditional" else [],
                    branch=int(branch[0]) if name == "conditional" else None)

    forced = torch.full_like(parsed["route"], -torch.inf)
    forced[:, ROUTES.index("conditional")] = 0
    return choose(parsed), choose(dict(parsed, route=forced))


def summary(pairs, mode):
    result = Counter()
    for pair in pairs:
        desired = {r["wanted"] for r in pair}
        a, b = (r[mode] for r in pair)
        for row in pair:
            choice = row[mode]
            # A direct route offers one explicit job. The fallback emits no job.
            offered = set(choice["alternatives"])
            if choice["job"] is not None:
                offered.add(choice["job"])
            right = choice["job"] == row["wanted"]
            result["n"] += 1
            result["conditional"] += choice["route"] == "conditional"
            result["target_offered"] += row["wanted"] in offered
            result["both_options"] += offered == desired
            result["choice_match"] += right
            result["choice_match_with_both"] += right and offered == desired
        both = a["route"] == b["route"] == "conditional"
        result["pairs"] += 1
        result["both_conditional"] += both
        result["branch_changed"] += both and a["branch"] != b["branch"]
        result["job_changed"] += a["job"] != b["job"]
        result["both_states_matched"] += all(r[mode]["job"] == r["wanted"] for r in pair)
    return dict(result)


def compare(pairs):
    base, forced = (summary(pairs, key) for key in ("observed", "forced"))
    changes = Counter()
    for pair in pairs:
        for r in pair:
            before, after, goal = r["observed"]["job"], r["forced"]["job"], r["wanted"]
            changes["changed_job"] += before != after
            changes["gained_match"] += before != goal and after == goal
            changes["lost_match"] += before == goal and after != goal
    return dict(observed=base, forced=forced, changes=dict(changes))


def probe(archive, model, suite):
    path = archive / suite / "v8/combined.json"
    data = read(path)
    cases = data["cases"]
    require(data["profile"] == "v8" and data["checkpoint_sha256"] == digest(WEIGHTS), "Wrong model")
    require(len(cases) == len({r["id"] for r in cases}) == SIZES[suite], "Missing or repeated case")
    world, = {r["archive"] for r in cases}
    deployed = read(archive / world / SUITE / "model.json")
    for name in ("v8/policy.npz", "v8/policy.py", "v8/net.py", "v8/spatial.py"):
        require(deployed[name] == digest(BENCH / name), f"Deployment changed at {name}")
    seal = "v8" if suite == "transfer" else "v7"
    require(data["benchmark_sha256"] == deployed[f"{seal}/sealed/benchmark.json"], "Different benchmark")

    # Decide before accessing targets. Verify the original pass against the live trace.
    predictions = {}
    for case in cases:
        first = case["trace"][0]
        require(first["obs"]["previous"] == "start" and first["request"] == case["fixture"]["goal"],
                f"Unexpected opening at {case['id']}")
        base, forced = predict(model, first["request"], first["obs"])
        require(all(first["routing"][k] == v for k, v in base.items()), f"Routing mismatch at {case['id']}")
        require(forced["route"] == "conditional", "Failed intervention")
        if base["route"] == "conditional":
            require(base == forced, "Existing conditional decision changed")
        predictions[case["id"]] = dict(observed=base, forced=forced)

    targets = specifications(archive / world)
    twins = defaultdict(list)
    for case in cases:
        spec = targets[case["id"]]
        require(spec["fixture"] == case["fixture"], "Different request or setup")
        wanted = requested(dict(case, _target=spec["target"]))
        require(wanted is not None, "Unrecognized endpoint")
        twins[case["pair"], case["slot"]].append(dict(
            rule=case["rule"], text=case["fixture"]["goal"], wanted=wanted, **predictions[case["id"]]))
    groups = defaultdict(list)
    for pair in twins.values():
        a, b = pair
        require(a["rule"] == b["rule"] and a["wanted"] != b["wanted"], "Invalid matched requests")
        require((a["text"] == b["text"]) == (suite == "transfer"), "Unexpected matched wording")
        groups[a["rule"]].append(pair)
    return dict(source_sha256=digest(path), **compare(twins.values()),
                by_rule={k: compare(pairs) for k, pairs in groups.items()})


def run(archive, check=False):
    torch.set_num_threads(1)
    with np.load(WEIGHTS, allow_pickle=False) as weights:
        choice = restore(Decision(int(weights["width"])), weights, "choice")
    data = dict(
        checkpoint_sha256=digest(WEIGHTS),
        method="Offline first decisions after selection. Override only V8 route logits to force "
               "conditional decoding. Reuse learned spans, sensor reasoning and branch scores. "
               "Targets enter scoring only. Fallback emits no explicit job, direct offers one, "
               "conditional offers up to two. Both options requires both distinct target jobs. "
               "Movement matches direction only. Branch changes require two conditional decisions. "
               "Rules varies wording across states. Transfer fixes wording. No command execution or "
               "new success scores.",
        suites={suite: probe(archive, choice, suite) for suite in ("rules", "transfer")})
    path = archive / "route_probe.json"
    payload = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    if check:
        require(path.read_bytes() == payload, "Route probe differs from saved output")
    else:
        path.write_bytes(payload)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=RESULTS / "v8live")
    parser.add_argument("--check", action="store_true", help="Recompute without writing")
    args = parser.parse_args()
    for suite, result in run(args.archive, args.check)["suites"].items():
        print(suite, result["observed"], result["forced"], result["changes"])
