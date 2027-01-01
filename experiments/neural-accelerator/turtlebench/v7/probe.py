"""Offline first-action probes on opening frames from the verified Minecraft Rules archive."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from .jobs import PROFILES, RESULTS, RULES, SUITE, deployment, policies, predict, read


def match(specs, cases):
    """Align by sealed ID. The two framings must specify the same conditional contract."""
    by_id = {r["id"]: r for r in cases}
    if len(by_id) != len(cases) or by_id.keys() != {r["id"] for r in specs}:
        raise ValueError("Missing, unexpected or duplicate archived request")
    twins = defaultdict(list)
    for spec in specs:
        case = by_id[spec["id"]]
        if any(case[k] != spec[k] for k in ("fixture", "pair", "rule", "slot", "truth", "group")):
            raise ValueError(f"Case differs from the seal at {spec['id']}")
        opening = case["trace"][0]
        if opening["request"] != spec["fixture"]["goal"] or opening["obs"]["previous"] != "start":
            raise ValueError(f"Invalid opening at {spec['id']}")
        twins[spec["pair"], spec["slot"]].append((spec, opening))
    for key, pair in sorted(twins.items()):
        (a, first), (b, second) = pair
        if (a["truth"] == b["truth"] or first["request"] == second["request"] or
                any(a[k] != b[k] for k in ("rule", "group", "alternatives"))):
            raise ValueError(f"Invalid matched request at {key}")
        yield a["rule"], first, second


def summary(rows):
    def counts(field):
        comparisons = [c for r in rows for c in r[field]]
        return dict(n=len(comparisons), **{k: sum(c[k] for c in comparisons) for k in comparisons[0]})

    return dict(matched_requests=len(rows), originals_verified=2*len(rows),
                fixed_text=counts("fixed_text"), fixed_observation=counts("fixed_observation"))


def probe(name, model, specs, cases):
    results = []
    for rule, a, b in match(specs, cases):
        # Two original decisions on the diagonal, two counterfactuals off it.
        events = (a, b)
        actions = {}
        for i, prompt in enumerate(events):
            for j, frame in enumerate(events):
                action, _, data = predict(name, model, prompt["request"], frame["obs"])
                if data["features"] != frame["features"] or (i == j and action != frame["action"]):
                    raise ValueError(f"{name} failed to reproduce archived features or action")
                actions[i, j] = action

        def compare(i, text, reading):
            before, after = events[i], events[reading]
            return dict(changed_raw=before["obs"] != after["obs"],
                        changed_bits=before["features"] != after["features"],
                        changed_action=actions[i, i] != actions[text, reading])

        results.append(dict(rule=rule,
                            fixed_text=[compare(i, i, 1-i) for i in range(2)],
                            fixed_observation=[compare(i, 1-i, i) for i in range(2)]))

    by_rule = {r: summary([row for row in results if row["rule"] == r])
               for r in sorted({row["rule"] for row in results})}
    return dict(**summary(results), by_rule=by_rule)


def report(archive):
    hashes = deployment(PROFILES, rules=True)
    if hashes != read(archive / "world-3" / SUITE / "model.json"):
        raise ValueError("Current deployment differs from the Minecraft archive")
    specs = read(RULES)["cases"]
    benchmark = hashes["v7/sealed/benchmark.json"]
    models = {}
    for name, policy in policies(PROFILES).items():
        data = read(archive / "rules" / name / "combined.json")
        checkpoint = hashes[PROFILES[name]]
        if (data["profile"] != name or data["checkpoint_sha256"] != checkpoint or
                data["benchmark_sha256"] != benchmark):
            raise ValueError(f"Unexpected {name} checkpoint or benchmark")
        models[name] = dict(checkpoint_sha256=checkpoint, **probe(name, policy, specs, data["cases"]))
    return dict(
        benchmark_sha256=benchmark, models=models,
        method="Offline sensitivity of the first action only. Each matched request contributes two "
               "comparisons per intervention. Fixed text swaps the live opening observation while "
               "keeping each wording. Fixed observation swaps the wording while keeping each reading. "
               "Changed bits counts comparisons where any encoded sensor bit differed. "
               "An action change alone does not establish rule compliance. No new game trials.",
    )


def run(archive, check=False):
    path = archive / "probes.json"
    data = report(archive)
    payload = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    if check:
        if payload != path.read_bytes():
            raise ValueError("Offline probe differs from saved results")
    else:
        path.write_bytes(payload)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=RESULTS / "v7live")
    parser.add_argument("--check", action="store_true", help="Recompute without writing")
    args = parser.parse_args()
    for name, model in run(args.archive, args.check)["models"].items():
        print(name, "fixed text", model["fixed_text"], "fixed observation", model["fixed_observation"])
