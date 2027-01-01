"""Build a standalone Minecraft comparison page from the audited V6 archive."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from ..generalization.full.review import check, compact, pack
from ..world import ACTIONS, command
from .footprint import measure


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COUNTS = {"original": 319, "contrast": 480, "sealed": 120}
WEIGHTS = {"v4": ROOT / "models/unified.npz", "v5": ROOT / "v5/policy.npz", "v6": HERE / "policy.npz"}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def attach_sensors(folder, model, row):
    """Associate each decision with its preceding CC sensor report and ensuing reply."""
    path = folder / row["archive"] / "ledger" / f"{row['session']}.jsonl"
    first, *steps, last = [json.loads(line) for line in path.read_bytes().splitlines()]
    check(first["request"]["id"] == row["id"] and first["request"]["profile"] == model,
          f"Ledger does not match trial in {path}")
    check(all(r["response"]["session"] == row["session"] for r in (first, *steps, last)),
          f"Mixed sessions in {path}")
    check(last["request"]["kind"] == "finish" and last["response"]["after"] == row["after"],
          f"Unexpected endpoint in {path}")
    trace = row["trace"]
    check(trace and len(trace) == row["decisions"], f"Missing decisions in {path}")
    check(row["calls"] == len(steps) == sum(t["action"] != "stop" for t in trace),
          f"Wrong call count in {path}")
    sensors = [first["response"]["initial"]] + [r["response"]["steps"][0] for r in steps]
    for i, t in enumerate(trace):
        check(t["request"] == row["fixture"]["goal"], f"Wrong instruction in {path}")
        check(all(t["obs"][k] == sensors[i][k] for k in ("fuel", "slot")), f"Wrong frame in {path}")
        if model != "reference":
            check(t["action"] == ACTIONS[t["scores"].index(max(t["scores"]))],
                  f"Action and logits disagree in {path}")
        if t["action"] == "stop":
            check(i + 1 == len(trace), f"Action after stop in {path}")
        else:
            check(steps[i]["request"]["commands"] == [command(t["action"])]
                  and t["ok"] == sensors[i + 1]["ok"], f"Wrong CC receipt in {path}")
    return dict(row, cc=sensors)


def summarize(suite, trials):
    """Leave only fields needed to filter hundreds of scenes outside the compressed data."""
    row = trials["v4"]
    f = row["fixture"]
    materials = {b[3] for b in f["blocks"] + f["drops"]} | {s[1] for s in f["items"]}
    if "fuelChest" in f:
        materials.add(f["fuelChest"][3])
    outcomes = {
        model: dict(passed=t["success"], calls=t["calls"], first=t["trace"][0]["action"],
                    failed=any(not e["ok"] for e in t["trace"]))
        for model, t in trials.items()
    }
    return dict(suite=suite, id=row["id"], site=row.get("site"), family=row["family"],
                group=row["group"], goal=f["goal"], materials=sorted(materials),
                models=outcomes, data=pack(trials))


def check_summary(stats, trials, suite):
    n = COUNTS[suite]
    check(stats["n"] == n, f"Wrong sample size in {suite}")
    for model, rows in trials.items():
        count = stats["reference"] if model == "reference" else stats["models"][model]
        passed = sum(r["success"] for r in rows.values())
        check(count["passed"] == passed, f"Stale score in {suite} {model}")
    for model in ("v4", "v5"):
        paired = stats["paired"][f"v6-{model}"]
        changes = [r["success"] - trials[model][i]["success"] for i, r in trials["v6"].items()]
        check([paired["wins"], paired["losses"]] == [changes.count(1), changes.count(-1)],
              f"Stale paired results in {suite} vs {model}")


def collect(run_name, comparison):
    folder = HERE / "results" / run_name
    summary = read(comparison)
    hashes = {k: digest(p) for k, p in WEIGHTS.items()}
    training = read(HERE / "training.json")
    controls = read(HERE / "controls.json")
    check(controls["baseline"] == training["prior_dev"], "Control baseline mismatch")
    check([r for r in controls["screen"] if r["arm"] == "full"] == training["screen"],
          "Control experiment and frozen candidate differ")
    check(hashes["v6"] == training["checkpoint_sha256"], "V6 has changed")
    benchmarks = {"contrast": digest(ROOT / "contrast/benchmark.json"),
                  "sealed": digest(HERE / "sealed/benchmark.json")}
    check(benchmarks["sealed"] == read(HERE / "sealed/manifest.json")["sha256"], "Seal mismatch")
    check({**hashes, **benchmarks} == summary["sha256"], "Stale comparison fingerprints")
    sessions, seen, cases = set(), set(), []
    for suite, n in COUNTS.items():
        trials = {}
        models = [*WEIGHTS, "reference"] if suite == "sealed" else list(WEIGHTS)
        for model in models:
            path = folder / suite / model / "combined.json"
            data = read(path)
            check(data["profile"] == model and data["actions"] == ACTIONS, f"Wrong protocol in {path}")
            check(data["checkpoint_sha256"] == hashes.get(model), f"Wrong checkpoint in {path}")
            if suite in benchmarks:
                check(data["benchmark_sha256"] == benchmarks[suite], f"Suite mismatch in {path}")
            rows = data["cases"]
            trials[model] = {r["id"]: r for r in rows}
            check(len(rows) == len(trials[model]) == n, f"Wrong count in {path}")
            check(trials[model].keys() == trials["v4"].keys(), f"Unpaired cases in {path}")
        check_summary(summary["suites"][suite], trials, suite)
        for key, sample in trials["v4"].items():
            check(key not in seen, f"Case ID reused across suites {key}")
            seen.add(key)
            evidence = {}
            for model in models:
                row = trials[model][key]
                session = row["archive"], row["session"]
                check(session not in sessions, f"Reused session {session}")
                sessions.add(session)
                check(all(row.get(k) == sample.get(k) for k in ("family", "group", "site", "fixture")),
                      f"Unmatched case {key}")
                check(row["success"] is (not row["errors"]), f"Inconsistent verdict for {key}")
                evidence[model] = attach_sensors(folder, model, row)
            cases.append(summarize(suite, evidence))
    check(len(sessions) == summary["sessions"], "Stale session count")
    return dict(run=run_name, cases=cases, models=hashes, benchmarks=benchmarks, actions=ACTIONS,
                training=training, controls=controls, method=summary["method"], storage=measure(),
                checkpoint_bytes={m: p.stat().st_size for m, p in WEIGHTS.items()},
                summary=summary["suites"], sessions=len(sessions))


def render(data):
    template = (HERE / "review.template").read_text(encoding="utf-8")
    check(template.count("/*DATA*/") == 1, "Missing report placeholder")
    return template.replace("/*DATA*/", compact(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="v6live")
    parser.add_argument("--comparison", type=Path, default=HERE / "results/comparison.json")
    parser.add_argument("--out", type=Path, default=HERE / "index.html")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Expected a run ID")
    report = collect(args.run, args.comparison)
    page = render(report)
    if args.check:
        check(args.out.read_text(encoding="utf-8") == page, f"Stale report {args.out}")
    else:
        args.out.write_text(page, encoding="utf-8")
    print(len(report["cases"]), "instructions,", report["sessions"], "sessions,", len(page.encode()), "bytes")
