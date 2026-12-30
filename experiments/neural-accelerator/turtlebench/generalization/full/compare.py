"""Compare three regraded Minecraft archives on the same 319 cases, excluding the turn control.

This read-only audit of the inputs does not run models or infer scores from action
agreement. The separate Harbor collectors verify receipts, snapshots and verdicts.
"""

import argparse
import csv
import io
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ...mc_harbor.v4 import CONTROL, suites
from ...world import ACTIONS

HERE = Path(__file__).resolve().parent
TB = HERE.parents[1]
CHECKPOINTS = {
    "v4": TB / "models/unified.npz",
    "wording": HERE.parent / "weights/wording-1901.npz",
    "both": HERE.parent / "weights/both-1901.npz",
}
PAIRS = (("wording", "v4"), ("both", "v4"), ("both", "wording"), ("v4", "historical"))
GROUPS = ("construction", "regular", "blind", "intent", "reserve", "stress")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate(data, name, specs, control):
    """Check the original suite definition, independent of order or archive layout."""
    profile = "v4" if name == "historical" else name
    require(data["profile"] == profile and data["actions"] == ACTIONS, f"{name}: profile or actions")
    digest = sha256(CHECKPOINTS[profile].read_bytes()).hexdigest()
    require(data["checkpoint_sha256"] == digest, f"{name}: wrong checkpoint")
    rows = {row["id"]: row for row in data["cases"]}
    require(len(data["cases"]) == len(rows) == 319, f"{name}: duplicate or missing cases")
    require(rows.keys() == specs.keys(), f"{name}: unexpected IDs {sorted(rows.keys() ^ specs.keys())}")
    test = data["control"]
    require(test["id"] == control["id"] and test["id"] not in rows, f"{name}: control membership")
    sessions = set()
    for row in [*rows.values(), test]:
        key = row["id"]
        location = f"{name}/{key}"
        spec = specs[key] if key in specs else control
        for field in ("family", "group", "fixture"):
            require(row[field] == spec[field], f"{location}: {field} differs from the original task")
        ref = row["archive"], row["session"]
        require(ref not in sessions, f"{location}: reused session {ref}")
        sessions.add(ref)
        trace = row["trace"]
        require(trace and len(trace) == row["decisions"], f"{location}: decision count")
        require(row["calls"] == sum(e["action"] != "stop" for e in trace), f"{location}: call count")
        require(row["success"] is (not row["errors"]), f"{location}: verdict")
        for i, event in enumerate(trace, 1):
            require(event["request"] == spec["fixture"]["goal"], f"{location}: goal at decision {i}")
            require(event["action"] in ACTIONS, f"{location}: action at decision {i}")
            require(len(event["features"]) == 197, f"{location}: sensor width at decision {i}")
    exact = [e["action"] for e in test["trace"]] == ["turnLeft", "stop"]
    require(data["control_matches_expected"] is exact, f"{name}: control sequence")
    return rows, test


def check_starts(records):
    """Allow later random loot differences, but fail closed on any unmatched initial input."""
    mismatches = []
    for key, row in records["v4"].items():
        start = row["trace"][0]
        for name, rows in records.items():
            other = rows[key]["trace"][0]
            if start["obs"] != other["obs"]:
                keys = start["obs"].keys() | other["obs"].keys()
                fields = sorted(
                    k
                    for k in keys
                    if k not in start["obs"]
                    or k not in other["obs"]
                    or start["obs"][k] != other["obs"][k]
                )
                mismatches.append((key, name, "observation", fields))
            if start["features"] != other["features"]:
                mismatches.append((key, name, "features"))
    require(not mismatches, f"Initial input differs from fresh V4 on {mismatches}")


def divergence(candidate, reference):
    """Only compare observations while the preceding actions match. Steps are one-based."""
    a, b = candidate["trace"], reference["trace"]
    raw = features = first = None
    for i, (x, y) in enumerate(zip(a, b), 1):
        if raw is None and x["obs"] != y["obs"]:
            raw = i
        if features is None and x["features"] != y["features"]:
            features = i
        if x["action"] != y["action"]:
            first = i
            break
    if first is None and len(a) != len(b):
        first = min(len(a), len(b)) + 1

    def at(trace):
        return trace[first - 1]["action"] if first <= len(trace) else "end"

    verdicts = {
        (True, True): "both_pass",
        (True, False): "gain",
        (False, True): "loss",
        (False, False): "both_fail",
    }
    return {
        "outcome": verdicts[candidate["success"], reference["success"]],
        "first_action_difference": first,
        "candidate_action": at(a) if first else None,
        "reference_action": at(b) if first else None,
        "first_observation_difference": raw,
        "first_feature_difference": features,
    }


def match(key, records):
    row = records["v4"][key]
    out = {"id": key, "group": row["group"], "family": row["family"], "goal": row["fixture"]["goal"]}
    for name, runs in records.items():
        for field in ("success", "decisions", "calls", "archive", "session"):
            out[f"{name}_{field}"] = runs[key][field]
        out[f"{name}_errors"] = " | ".join(runs[key]["errors"])
    for model, base in PAIRS:
        delta = divergence(records[model][key], records[base][key])
        # All three checkpoints received identical inputs at this step. Later
        # sensor states can change with the actions or randomized loot.
        x, y = (records[name][key]["trace"][0]["scores"] for name in (model, base))
        delta["max_start_logit_gap"] = max(abs(a - b) for a, b in zip(x, y, strict=True))
        out.update({f"{model}_vs_{base}_{k}": v for k, v in delta.items()})
    return out


def totals(rows):
    counts = {"cases": len(rows)}
    for name in (*CHECKPOINTS, "historical"):
        counts[name] = {
            field: sum(r[f"{name}_{column}"] for r in rows)
            for field, column in (("passed", "success"), ("decisions", "decisions"), ("calls", "calls"))
        }
    for model, base in PAIRS:
        pair = f"{model}_vs_{base}"
        stats = Counter(r[f"{pair}_outcome"] for r in rows)
        flows = {k: stats[k] for k in ("gain", "loss", "both_pass", "both_fail")}
        net = flows["gain"] - flows["loss"]
        require(net == counts[model]["passed"] - counts[base]["passed"], f"{pair}: inconsistent margins")
        counts[pair] = {**flows, "net": net, "delta_pp": round(100 * net / len(rows), 3)}
    return counts


def mark_instructions(rows):
    """Label exact wording overlap after scoring, independently of the model."""
    corpus = (TB / "training_data/v4.jsonl").read_bytes()
    manifest = read(TB / "models/unified.json")
    require(sha256(corpus).hexdigest() == manifest["sha256"]["v4.jsonl"], "V4 corpus hash")
    seen = {g for line in corpus.splitlines() for g in json.loads(line)["goals"]}
    design = read(HERE.parent / "results/design.json")
    added = {g for goals in design["wordings"]["augment"].values() for g in goals}
    require(len(added) == 36 and not added.intersection(r["goal"] for r in rows), "Added goal overlap")
    for row in rows:
        row["wording"] = "familiar" if row["goal"] in seen else "unseen"
    require(sum(r["wording"] == "familiar" for r in rows) == 104, "Unexpected exact goal overlap")


def prompt_breakdown(rows):
    """Post hoc sensitivity check. Treat each distinct instruction as one unit."""
    groups = {}
    for r in rows:
        groups.setdefault(r["goal"], []).append(r)
    summary = []
    for goal, cases in sorted(groups.items()):
        passes = {m: sum(r[f"{m}_success"] for r in cases) for m in CHECKPOINTS}
        summary.append(
            {
                "goal": goal,
                "instruction_overlap": cases[0]["wording"],
                "cases": len(cases),
                **passes,
                "ids": " ".join(r["id"] for r in cases),
            }
        )
    return summary


def report(rows, controls, hashes):
    prompts = prompt_breakdown(rows)
    results = {
        "distinct_goals": len(prompts),
        "equal_prompt_success_pct": {
            m: round(100 * sum(r[m] / r["cases"] for r in prompts) / len(prompts), 6)
            for m in CHECKPOINTS
        },
        "all_cases_passed_per_goal": {m: sum(r[m] == r["cases"] for r in prompts) for m in CHECKPOINTS},
        "changed_prompts": [r for r in prompts if len({r[m] for m in CHECKPOINTS}) > 1],
        "checkpoint_sha256": hashes,
        "matched_initial_inputs": len(rows),
        "all": totals(rows),
        "by_wording": {
            k: totals([r for r in rows if r["wording"] == k]) for k in ("familiar", "unseen")
        },
        "by_group": {g: totals([r for r in rows if r["group"] == g]) for g in GROUPS},
        "by_family": {
            f: totals([r for r in rows if r["family"] == f]) for f in sorted({r["family"] for r in rows})
        },
        "pairs": {},
        "separate_control": {},
    }
    for model, base in PAIRS:
        pair = f"{model}_vs_{base}"
        outcomes = {
            outcome: [r["id"] for r in rows if r[f"{pair}_outcome"] == outcome]
            for outcome in ("gain", "loss", "both_fail")
        }
        for field in ("action", "observation", "feature"):
            outcomes[f"{field}_differences"] = [
                r["id"] for r in rows if r[f"{pair}_first_{field}_difference"] is not None
            ]
        outcomes["distinct_start_logits"] = sum(r[f"{pair}_max_start_logit_gap"] > 0.0001 for r in rows)
        results["pairs"][pair] = outcomes
    for name, row in controls.items():
        actions = [e["action"] for e in row["trace"]]
        results["separate_control"][name] = {
            "id": row["id"],
            "success": row["success"],
            "actions": actions,
            "exact_sequence": actions == ["turnLeft", "stop"],
            "errors": row["errors"],
        }
    return results


def markdown(data):
    lines = [
        "# Minecraft results on the 319 original cases",
        "",
        "Each row counts complete tasks on the same fixtures, instructions and initial observations. "
        "The turn-only control is separate. Wording and combined use seed 1901.",
        "",
        "| Test group | Cases | V4 | Wording | Combined |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for label, group in [*data["by_group"].items(), ("All", data["all"])]:
        passes = " | ".join(str(group[model]["passed"]) for model in CHECKPOINTS)
        lines.append(f"| {label.capitalize()} | {group['cases']} | {passes} |")
    for heading, section in [
        ("Instruction overlap with V4 training", "by_wording"),
        ("Task families", "by_family"),
    ]:
        lines += ["", "## " + heading, ""]
        if section == "by_wording":
            lines += [
                "Familiar means the exact instruction occurred in the original corpus. None of the "
                "36 new training instructions occurred in this benchmark.",
                "",
            ]
        lines += [
            "| Category | Cases | V4 | Wording | Combined |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for label, group in data[section].items():
            passes = " | ".join(str(group[model]["passed"]) for model in CHECKPOINTS)
            lines.append(f"| {label} | {group['cases']} | {passes} |")
    lines += [
        "",
        "## Paired outcomes",
        "",
        "Gains count cases passed by the first model alone. Losses count cases passed by the second alone.",
        "",
        "| First model versus second | Gains | Losses | Net | Both passed | Both failed |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    labels = ["Wording vs V4", "Combined vs V4", "Combined vs wording", "Fresh V4 vs archived V4"]
    for label, key in zip(labels, data["pairs"], strict=True):
        m = data["all"][key]
        lines.append(
            f"| {label} | {m['gain']} | {m['loss']} | {m['net']:+} | {m['both_pass']} | {m['both_fail']} |"
        )
    changes = data["pairs"]["v4_vs_historical"]
    variants = data["pairs"]["both_vs_wording"]
    lines += [
        "",
        f"Wording and combined chose different action sequences in {len(variants['action_differences'])} "
        f"of 319 cases. Their first-step logits differed by more than 0.0001 on at least one action in "
        f"{variants['distinct_start_logits']} cases. The first-step observations were identical.",
        "",
        f"Fresh V4 differed from the archived V4 run on {len(changes['action_differences'])} "
        f"action sequences and {len(changes['gain']) + len(changes['loss'])} pass/fail outcomes.",
        "",
        "## Sensitivity to repeated instructions",
        "",
        f"The main score weights each case equally. As a secondary check, compute the pass rate within "
        f"each of the {data['distinct_goals']} distinct instructions, then average those rates equally. "
        "The table shows the instructions whose pass counts changed.",
        "",
        "| Instruction | Cases | V4 | Wording | Combined |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for p in data["changed_prompts"]:
        passes = " | ".join(str(p[m]) for m in CHECKPOINTS)
        lines.append(f"| {p['goal']} | {p['cases']} | {passes} |")
    rates = " | ".join(f"{data['equal_prompt_success_pct'][m]:.2f}%" for m in CHECKPOINTS)
    lines += [
        f"| Equal weight per instruction | | {rates} |",
        "",
        "[All instructions and corresponding case IDs](by_prompt.csv)",
        "",
        "## Separate turn-only control",
        "",
        "| Model | Grader | Exact turn and stop |",
        "| --- | --- | --- |",
    ]
    for label, name in zip(("V4", "Wording", "Combined"), CHECKPOINTS, strict=True):
        row = data["separate_control"][name]
        verdict = "pass" if row["success"] else "fail"
        lines.append(f"| {label} | {verdict} | {'yes' if row['exact_sequence'] else 'no'} |")
    lines += [
        "",
        "[Matched cases](paired.csv) · [Family totals and changed case IDs](comparison.json)",
        "",
        "The first decision is numbered 1. Blank difference fields mean agreement. Raw observations and "
        "the model’s 197 sensor features are compared through the first differing action. Random loot "
        "can change an observation without changing a decision. The CSV uses `both` for combined training "
        "and `historical` for the archived V4 baseline.",
        "",
    ]
    return "\n".join(lines)


def compare(folder):
    tasks = suites()
    [control] = tasks.pop(CONTROL)[0]
    specs = {s["id"]: s for cases, _ in tasks.values() for s in cases}
    paths = {m: folder / m / "combined.json" for m in CHECKPOINTS}
    paths["historical"] = TB / "mc_harbor/results/v4/combined.json"
    records, controls, hashes = {}, {}, {}
    for name, path in paths.items():
        data = read(path)
        records[name], controls[name] = validate(data, name, specs, control)
        hashes[name] = data["checkpoint_sha256"]
    check_starts({m: {**records[m], control["id"]: controls[m]} for m in paths})
    rows = [match(key, records) for key in specs]
    mark_instructions(rows)
    summary = report(rows, controls, hashes)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    by_prompt = io.StringIO()
    prompts = prompt_breakdown(rows)
    pw = csv.DictWriter(by_prompt, fieldnames=prompts[0].keys(), lineterminator="\n")
    pw.writeheader()
    pw.writerows(prompts)
    return {
        "paired.csv": buf.getvalue(),
        "by_prompt.csv": by_prompt.getvalue(),
        "comparison.json": json.dumps(summary, indent=2) + "\n",
        "summary.md": markdown(summary),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="full319")
    parser.add_argument("--check", action="store_true", help="Require existing analysis files to match")
    args = parser.parse_args()
    if not re.fullmatch("[a-zA-Z0-9_-]+", args.run):
        parser.error("Expected a run ID")
    folder = HERE / "results" / args.run
    files = compare(folder)
    for name, text in files.items():
        path = folder / name
        if args.check:
            require(path.read_bytes() == text.encode(), f"Stored analysis differs: {name}")
        else:
            path.write_text(text, encoding="utf-8")
    print(files["summary.md"])


if __name__ == "__main__":
    main()
