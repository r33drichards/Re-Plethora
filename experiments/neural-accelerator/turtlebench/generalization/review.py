"""Build a standalone generalization report with optional primary and post hoc live checks."""
import csv
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ("replay", "layout", "wording", "both")
CONDITIONS = ("layout", "wording", "both")
FAMILIES = ("bridge", "stairs", "tree", "timber", "tunnel", "ore")
SEEDS = (1901, 1902, 1903)
FIELDS = ("successes", "episodes", "correct", "steps")


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def curves(path):
    """Index rows and require a complete, balanced panel for every epoch shown."""
    index = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            key = (row["phase"], row["arm"], int(row["seed"]), int(row["epoch"]),
                   row["split"], row["condition"], row["family"])
            values = tuple(int(row[k]) for k in FIELDS)
            passed, episodes, correct, steps = values
            check(key not in index, f"Duplicate row {key}")
            check(0 <= passed <= episodes and 0 <= correct <= steps and steps > 0, f"Invalid counts {key}")
            index[key] = values

    expected = [("original", "v4", 1603, i, "validation") for i in range(1, 23)]
    expected.extend(("extension", arm, seed, epoch, "validation")
                    for arm, seed, epoch in product(ARMS, SEEDS, range(7)))
    expected.extend(("extension", arm, seed, 6, "test") for arm, seed in product(ARMS, SEEDS))
    rows = []
    for group, condition in product(expected, CONDITIONS):
        block = []
        for family in (*FAMILIES, "all"):
            key = (*group, condition, family)
            check(key in index, f"Missing row {key}")
            counts = index.pop(key)
            check(counts[1] == (432 if family == "all" else 72), f"Unexpected episode count {key}")
            rows.append((*key, *counts))
            block.append(counts)
        check(tuple(map(sum, zip(*block[:-1]))) == block[-1], f"Aggregate differs for {group} / {condition}")
    check(not index, f"Unexpected rows {list(index)[:2]}")
    return rows


def controls(path):
    """V4 was tested once before the extensions. Keep it separate from epoch curves."""
    groups = {c: {f: {} for f in FAMILIES} for c in CONDITIONS}
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if row["arm"] == "v4":
                group = groups[row["condition"]][row["family"]]
                check(row["id"] not in group and row["success"] in {"0", "1"}, "Bad V4 control")
                group[row["id"]] = int(row["success"])
    totals = {}
    for condition, families in groups.items():
        check(all(len(g) == 72 for g in families.values()), "Missing V4 test cases")
        passed = {f: sum(g.values()) for f, g in families.items()}
        totals[condition] = dict(passed, all=sum(passed.values()))
    return totals


def paired_case(case_id):
    """Read the actual prompt and paired outcomes from the post hoc run."""
    cases = json.loads((HERE / "live/supplement.json").read_text())["cases"]
    case, = (r for r in cases if r["id"] == case_id)
    with (HERE / "live/results/supplement/paired.csv").open(newline="") as file:
        row, = (r for r in csv.DictReader(file) if r["id"] == case_id)
    outcomes = {k: int(row[k]) for k in ("v4", *ARMS)}
    check(all(v in (0, 1) for v in outcomes.values()), f"Invalid outcomes for {case_id}")
    return dict(goal=case["fixture"]["goal"], live=outcomes)


def walkway():
    result = paired_case("test-bridge-01-g1")
    with (HERE / "results/test.csv").open(newline="") as file:
        runs = [r for r in csv.DictReader(file) if r["condition"] == "both" and
                r["family"] == "bridge" and r["wording"] == "1"]
    simulated = {}
    for model in result["live"]:
        trials = [r for r in runs if r["arm"] == model]
        check(len(trials) == (12 if model == "v4" else 36), "Missing walkway test cases")
        stairs = sum(r["actions"].split() == ["placeDown"] + ["up", "forward", "placeDown"] *
                     (int(r["length"]) - 1) + ["stop"] for r in trials)
        simulated[model] = dict(passed=sum(int(r["success"]) for r in trials),
                                cases=len(trials), stairs=stairs)
    return dict(result, simulated=simulated)


def collect():
    manifest = json.loads((HERE.parent / "models/unified.json").read_text())
    train = [[row["epoch"], row["original"] + row["added"], manifest["examples"]]
             for row in manifest["history"]]
    check([t[0] for t in train] == list(range(1, 23)), "Unexpected V4 training history")
    data = dict(rows=curves(HERE / "results/curve.csv"), train=train, seeds=SEEDS,
                arms=ARMS, families=FAMILIES, parameters=manifest["parameters"],
                decisions=manifest["teacher_steps"], examples=manifest["examples"])
    path = HERE / "results/test.csv"
    if path.is_file():
        data["control"] = controls(path)
    for run in ("pilot", "supplement"):
        path = HERE / "live/results" / run / "summary.json"
        if not path.is_file():
            continue
        live = json.loads(path.read_text())
        check(set(live["profiles"]) == {"v4", *ARMS}, "Unexpected live profiles")
        check(live["matched_starts"] == sum(live["cases_per_family"].values()), "Live starts disagree")
        check(live["sessions"] == len(live["profiles"]) * live["matched_starts"], "Live sessions disagree")
        for name, profile in live["profiles"].items():
            check(profile["cases"] == live["matched_starts"] and
                  profile["passed"] == sum(profile["by_family"].values()) and
                  all(0 <= profile["by_family"][fam] <= live["cases_per_family"][fam]
                      for fam in FAMILIES), f"Invalid live results for {name}")
        data[run] = live
    if "supplement" in data:
        data["walkway"] = walkway()
        data["tunnel"] = paired_case("test-tunnel-01-g1")
    return data


def render(data):
    template = (HERE / "review.template").read_text(encoding="utf-8")
    check(template.count("/*DATA*/") == 1, "Missing or duplicate data placeholder")
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    return template.replace("/*DATA*/", payload)


if __name__ == "__main__":
    data = collect()
    dest = HERE / "index.html"
    dest.write_text(render(data), encoding="utf-8")
    print(dest, len(data["rows"]), "curve rows,", data.get("pilot", {}).get("sessions", 0),
          "pilot sessions,", data.get("supplement", {}).get("sessions", 0),
          "supplement sessions,", dest.stat().st_size, "bytes")
