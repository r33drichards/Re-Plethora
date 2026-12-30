"""Assemble an offline post-training report from graded live sessions."""

import argparse
import csv
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..generalization.full.review import MODELS, check, compact, details, pack
from ..world import ACTIONS

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
ARCHIVES = {
    "contrast": (BENCH / "contrast/results/contrast480", 480),
    "original": (BENCH / "generalization/full/results/full319", 319),
}
PROFILES = ("v5", *MODELS)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def examples(manifest):
    """One deterministic example per domain, for inspection rather than scoring."""
    showcase = {}
    for split, stats in manifest["splits"].items():
        path = HERE / "data" / f"{split}.jsonl"
        check(digest(path) == manifest["sha256"][path.name], f"Changed data file {path}")
        rows = {}
        with path.open(encoding="utf-8") as source:
            for line in source:
                row = json.loads(line)
                rows.setdefault(row["domain"], row)
        check(set(rows) == set(stats["domains"]), f"Missing domain in {path}")
        showcase[split] = rows
    return showcase


def task(row, runs, seen):
    """Store small searchable outcomes eagerly, detailed records per episode on demand."""
    fixture = row["fixture"]
    names = {b[3] for b in fixture["blocks"] + fixture["drops"]}
    names.update(i[1] for i in fixture["items"])
    if "fuelChest" in fixture:
        names.add(fixture["fuelChest"][3])
    outcomes = {
        profile: dict(
            passed=r["success"],
            calls=r["calls"],
            path=[e["action"] for e in r["trace"]],
            failed=any(not e["ok"] for e in r["trace"]),
        )
        for profile, r in runs.items()
    }
    return dict(
        id=row["id"],
        group=row["group"],
        family=row["family"],
        site=row.get("site"),
        goal=fixture["goal"],
        seen=fixture["goal"] in seen,
        materials=sorted(names),
        models=outcomes,
        matched=len({tuple(r["trace"][0]["features"]) for r in runs.values()}) == 1,
        data=pack(runs),
    )


def suite(folder, key, seen, hashes):
    archive, expected = ARCHIVES[key]
    active = folder / key
    trials = {}
    for model in PROFILES:
        path = active / "combined.json" if model == "v5" else archive / model / "combined.json"
        data = read(path)
        check(data["profile"] == model and data["actions"] == ACTIONS, f"Unexpected protocol {path}")
        check(data["checkpoint_sha256"] == hashes[model], f"Wrong checkpoint {path}")
        rows = data["cases"]
        trials[model] = {r["id"]: r for r in rows}
        check(len(rows) == len(trials[model]) == expected, f"Wrong case count {path}")
        check(trials[model].keys() == trials["v5"].keys(), f"Unpaired cases {path}")
    result = []
    sessions = set()
    fields = ["id", "group", "family", "fixture"]
    if key == "contrast":
        fields.append("site")
    for case, row in trials["v5"].items():
        runs = {}
        for model, cases in trials.items():
            trial = cases[case]
            root = folder if model == "v5" else archive
            token = root, trial["archive"], trial["session"]
            check(token not in sessions, f"Reused session {token}")
            sessions.add(token)
            check(all(trial[k] == row[k] for k in fields), f"Unmatched {key} {case} {model}")
            check(trial["success"] is (not trial["errors"]), f"Wrong verdict {key} {case} {model}")
            runs[model] = details(root, model, trial, ACTIONS)
        result.append(task(row, runs, seen))
    if key == "contrast":
        check(set(Counter(t["site"] for t in result).values()) == {4}, "Missing four-goal site")
        check(not any(t["seen"] for t in result), "Overlap with V4 instructions")
    return result


def collect(run_name):
    folder = HERE / "results" / run_name
    manifest = read(HERE / "data/manifest.json")
    replay = BENCH / "training_data/v4.jsonl"
    check(digest(replay) == manifest["replay_sha256"], "Unexpected V4 source")
    check(
        digest(BENCH / "contrast/benchmark.json") == manifest["frozen480_sha256"],
        "Unexpected contrast suite",
    )
    old = [json.loads(line) for line in replay.read_text().splitlines()]
    seen = {g for item in old for g in item["goals"]}
    replay_counts = dict(
        decisions=sum(len(r["plan"]) for r in old),
        repeated=sum(len(r["plan"]) * len(r["goals"]) for r in old),
    )
    hashes = {name: digest(model) for name, model in MODELS.items()}
    hashes["v5"] = digest(HERE / "policy.npz")
    suites = {key: suite(folder, key, seen, hashes) for key in ARCHIVES}
    analysis = read(folder / "comparison.json")
    check(analysis["checkpoint_sha256"] == hashes, "Stale analysis checkpoints")
    check(analysis["benchmark_sha256"] == manifest["frozen480_sha256"], "Changed contrast benchmark")
    diagnostics = {}
    starts = {}
    for key, cases in suites.items():
        audit = analysis[key]
        starts[key] = audit["starts"]
        diagnostics[key] = {}
        for c in cases:
            c["matched"] = c["matched"] and c["id"] not in starts[key]["mismatches"]
        for m in PROFILES:
            source = folder / key if m == "v5" else ARCHIVES[key][0] / m
            check(audit["source_sha256"][m] == digest(source / "combined.json"), f"Stale {key} {m}")
            passed = sum(c["models"][m]["passed"] for c in cases)
            outcomes = audit["diagnostics"][m]["outcomes"]
            check(
                passed == audit["all"][m]["passed"] and sum(outcomes.values()) == len(cases),
                f"Wrong totals for {key} {m}",
            )
            diagnostics[key][m] = outcomes
    contrast = analysis["contrast"]
    twins = analysis["original"]["wording_twins"]
    with (folder / "original.csv").open(encoding="utf-8", newline="") as source:
        links = {r["id"]: r["wording_twin"] for r in csv.DictReader(source) if r["wording_twin"]}
    check(len(links) == 2 * twins["pairs"] and all(links[v] == k for k, v in links.items()),
          "Incomplete wording pairs")
    refuel = set(contrast["diagnostics"]["v4"]["failed_opening_refuel"]["ids"])
    recovered = [r for r in suites["contrast"] if r["id"] in refuel and r["models"]["v5"]["passed"]]
    other = {m: contrast["sensitivity"][m]["sibling_matches"]["targets"] for m in PROFILES}
    training = read(HERE / "training.json")
    check(
        training["checkpoint_sha256"] == hashes["v5"] and training["parent_sha256"] == hashes["v4"],
        "Wrong training checkpoints",
    )
    check(training["actions"] == ACTIONS, "Different action set")
    check(
        training["sources"]["manifest"] == digest(HERE / "data/manifest.json"),
        "Stale demonstration data",
    )
    history = training["history"]
    epochs = [r["epoch"] for r in history]
    check(
        epochs[0] == 0 and epochs == sorted(set(epochs)) and training["selected_epoch"] in epochs,
        "Invalid validation history",
    )
    for row in history:
        for metric in (
            "train_action",
            "replay_path",
            "validation_first",
            "replay_action",
            "validation_action",
            "validation_path",
            "unseen_path",
            "unseen_first",
            "validation_invalid",
        ):
            check(0 <= row[metric] <= 1, f"Invalid {metric} at epoch {row['epoch']}")
    return dict(
        run=run_name,
        suites=suites,
        hashes=hashes,
        actions=ACTIONS,
        manifest=manifest,
        replay=replay_counts,
        examples=examples(manifest),
        training=training,
        diagnostics=diagnostics,
        rewrites=dict(links=links, **twins),
        refuel=dict(previous=len(refuel), passed=len(recovered),
                    failed=contrast["diagnostics"]["v5"]["failed_opening_refuel"]["count"]),
        starts=starts,
        bootstrap=contrast["bootstrap"],
        other=other,
    )


def render(data):
    template = (HERE / "review.template").read_text(encoding="utf-8")
    check(template.count("/*DATA*/") == 1, "Missing report placeholder")
    return template.replace("/*DATA*/", compact(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="post799")
    parser.add_argument("--out", type=Path, default=HERE / "index.html")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Expected a run ID")
    data = collect(args.run)
    page = render(data)
    if args.check:
        check(args.out.read_text(encoding="utf-8") == page, f"Stale report {args.out}")
    else:
        args.out.write_text(page, encoding="utf-8")
    for name, cases in data["suites"].items():
        print(name, len(cases), {m: sum(c["models"][m]["passed"] for c in cases) for m in PROFILES})
