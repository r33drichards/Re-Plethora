"""Compare recorded action sequences to both goals on the same physical layout."""
import argparse
from collections import Counter, defaultdict
import csv
import sys

from .task import HERE, compact, read


def classify(name):
    root = HERE / "results" / name
    job = read(root / "spec.json")
    runs = read(root / "generalization/submission.json")
    outcomes = read(root / "generalization/outcomes.json")
    rows = read(HERE.parent / "results/design.json")["layouts"]["test"]
    plans = {r["id"]: r["plan"] for r in rows}
    groups = defaultdict(list)
    for case in job["cases"]:
        hardware = {k: v for k, v in case["fixture"].items() if k not in {"goal", "budget"}}
        groups[compact(hardware)].append(case["id"])
    partners = {}
    for a, b in groups.values():
        partners[a], partners[b] = b, a
    starts = defaultdict(set)
    counts = Counter()
    for profile in sorted(job["profiles"]):
        for case, run, verdict in zip(job["cases"], runs[profile], outcomes[profile], strict=True):
            key = case["id"]
            if (key != run["id"] or key != verdict["id"] or run["session"] != verdict["session"]):
                raise ValueError("Mismatched trial")
            actions = [r["action"] for r in run["trace"]]
            starts[compact(run["trace"][0]["obs"])].add(key)
            match = "neither"
            for role, goal in (("requested", key), ("other", partners[key])):
                if actions == plans[goal.rsplit("-g", 1)[0]]:
                    match = role
                    break
            counts[(profile, int(verdict["success"]), match)] += 1
    if len(starts) != len(groups) or any({partners[k] for k in ids} != ids for ids in starts.values()):
        raise ValueError("Initial readings differ for paired goals")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", choices=["pilot", "supplement"])
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["profile", "success", "plan_match", "sessions"])
    for key, total in sorted(classify(args.run).items()):
        writer.writerow([*key, total])
