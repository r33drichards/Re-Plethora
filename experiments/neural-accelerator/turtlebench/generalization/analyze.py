"""Paired effects on the fixed final checkpoints. Run after the live trial."""

import argparse
import csv
import json
from functools import lru_cache
from itertools import product

import numpy as np

from ..world import verify
from .design import (
    ARMS,
    EPOCHS,
    HERE,
    PAIRS,
    RESULTS,
    SEEDS,
    WEIGHTS,
    check,
    digest,
    read,
    segment,
)
from .review import curves

CONDITIONS = ("layout", "wording", "both")
MODELS = ("v4", *ARMS)
REPS = 5000


def csv_rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def panel():
    """Regrade the saved action traces with no models and reconcile with every test total."""
    design = read(RESULTS / "design.json")
    meta = read(RESULTS / "training.json")
    check(meta["design_sha256"] == digest(RESULTS / "design.json"), "design hash")
    check(meta["parent_sha256"] == digest(WEIGHTS), "parent hash")
    expected = set(product(ARMS, SEEDS))
    for run in meta["runs"]:
        arm, seed = run["arm"], run["seed"]
        expected.remove((arm, seed))
        check(run["sha256"] == digest(HERE / "weights" / f"{arm}-{seed}.npz"), "weight hash")
    check(not expected, "missing model")
    cases = {
        (condition, row["id"] + f"-g{i}"): (row, goal)
        for condition in CONDITIONS
        for row, goals in segment(design["layouts"], design["wordings"], "test", condition)
        for i, goal in enumerate(goals)
    }
    positions = {family: (d, t) for d, pair in enumerate(PAIRS) for t, family in enumerate(pair)}
    # A single V4 baseline for each episode, broadcast only for paired differences.
    scores = {c: np.full((5, 3, 3, 12, 6, 2), np.nan) for c in CONDITIONS}
    totals, live_selection = {}, {}

    @lru_cache(None)
    def grade(c, identifier, path):
        row, _ = cases[c, identifier]
        return int(verify(row["fixture"], row["target"], path.split())["success"])

    for line in csv_rows(RESULTS / "test.csv"):
        name, seed, c, identifier = line["arm"], int(line["seed"]), line["condition"], line["id"]
        row, goal = cases[c, identifier]
        family = line["family"]
        site, word = int(line["site"]), int(line["wording"])
        passed, hits, steps = (int(line[k]) for k in ("success", "correct", "steps"))
        check(
            (row["family"], row["length"], row["site"], row["id"] + f"-g{word}")
            == (family, int(line["length"]), site, identifier),
            "episode index",
        )
        check(steps == len(row["plan"]) and 0 <= hits <= steps, "teacher denominator")
        check(passed == grade(c, identifier, line["actions"]), "terminal grade")
        d, t = positions[family]
        if name == "v4":
            check(seed == 1603, "unexpected V4 seed")
        index = (
            MODELS.index(name),
            slice(None) if name == "v4" else SEEDS.index(seed),
            d,
            site,
            word,
            t,
        )
        check(np.isnan(scores[c][index]).all(), "duplicate episode")
        scores[c][index] = passed
        for f in (family, "all"):
            totals.setdefault((name, seed, c, f), np.zeros(4, int))[:] += (passed, 1, hits, steps)
        if c == "both" and seed in (SEEDS[0], 1603):
            live_selection[name, identifier] = (line["actions"].split(), passed, goal, row)
    check(all(np.isfinite(v).all() for v in scores.values()), "missing episode")
    for phase, arm, seed, ep, split, c, f, *values in curves(RESULTS / "curve.csv"):
        if split == "test":
            check(
                ep == EPOCHS and totals.pop((arm, seed, c, f)).tolist() == values, "curve/test mismatch"
            )
    check(all(k[0] == "v4" for k in totals), "unaccounted test group")
    return scores, live_selection


def compare_live(selection, trial, manifest, count):
    root = HERE / "live/results" / trial
    spec = {r["id"]: r for r in read(HERE / "live" / manifest)["cases"]}
    actual = read(root / "generalization/submission.json")
    live_scores = {
        (r["profile"], r["id"]): {"True": 1, "False": 0}[r["success"]]
        for r in csv_rows(root / "sessions.csv")
    }
    check(set(live_scores) == set(product(MODELS, spec)) and len(spec) == count, "missing live cases")
    different_actions, different_scores = [], []
    confusion = {model: [] for model in MODELS}
    other = {a: b for x, y in PAIRS for a, b in ((x, y), (y, x))}
    for name, episodes in actual.items():
        for episode in episodes:
            identifier = episode["id"]
            path, passed, goal, case = selection[name, identifier]
            check(
                spec[identifier]["fixture"] == dict(case["fixture"], goal=goal)
                and spec[identifier]["target"] == case["target"],
                "unmatched live fixture",
            )
            actual_actions = [e["action"] for e in episode["trace"]]
            alternate = identifier.replace(case["family"], other[case["family"]])
            if (
                not live_scores[name, identifier]
                and actual_actions == selection[name, alternate][3]["plan"]
            ):
                confusion[name].append(identifier)
            if path != actual_actions:
                different_actions.append([name, identifier])
            if passed != live_scores.pop((name, identifier)):
                different_scores.append([name, identifier])
    check(not live_scores, "missing live score")
    return dict(
        n=count * len(MODELS),
        action_path_differences=different_actions,
        pass_fail_differences=different_scores,
        failures_matching_other_plan=confusion,
    )


def paired(scores):
    # Resample sites and prompt indices independently within each domain. Keep paired
    # intents, arms and training seeds together. No claim that seeds are independent tasks.
    rng = np.random.default_rng(611)
    sites = rng.integers(12, size=(REPS, 3, 12, 1))
    words = rng.integers(6, size=(REPS, 3, 1, 6))
    domains = np.arange(3)[None, :, None, None]
    v4, replay, layout, wording, both = scores
    effects = dict(
        wording_vs_layout=wording - layout,
        wording_vs_replay=wording - replay,
        layout_vs_replay=layout - replay,
        both_vs_replay=both - replay,
        both_vs_wording=both - wording,
        wording_vs_v4=wording - v4,
        wording_main=((wording - replay) + (both - layout)) / 2,
        layout_main=((layout - replay) + (both - wording)) / 2,
        interaction=both - wording - layout + replay,
    )
    output = {}
    for name, delta in effects.items():
        cell_means = delta.mean(axis=(0, 4))
        sample = cell_means[domains, sites, words].mean(axis=(1, 2, 3)) * 100
        output[name] = dict(
            pp=round(float(delta.mean() * 100), 3),
            by_seed_pp=(100 * delta.mean(axis=(1, 2, 3, 4))).round(3).tolist(),
            interval_pp=np.percentile(sample, [2.5, 97.5]).round(3).tolist(),
        )
    return output


def analyze():
    scores, selection = panel()
    summary = dict(
        seed_order=list(SEEDS),
        episodes_per_condition=432,
        bootstrap=dict(
            replicates=REPS,
            random_seed=611,
            percentiles=[2.5, 97.5],
            unit="Sites and wording indices crossed within domain, paired across arms and intents, averaged across seeds",
        ),
        live_crosscheck=dict(
            pilot=compare_live(selection, "pilot", "job.json", 24),
            supplement=compare_live(selection, "supplement", "supplement.json", 12),
        ),
        test={},
    )
    for cond, x in scores.items():
        out = {}
        for name, results in zip(MODELS, x):
            if name == "v4":
                results = results[:1]
            out[name] = dict(
                passed=results.sum(axis=(1, 2, 3, 4)).astype(int).tolist(),
                mean_pct=round(100 * float(results.mean()), 3),
                by_family_pct={
                    f: round(100 * float(results[:, d, :, :, t].mean()), 3)
                    for d, p in enumerate(PAIRS)
                    for t, f in enumerate(p)
                },
            )
        summary["test"][cond] = dict(models=out, effects=paired(x))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    dest = RESULTS / "analysis.json"
    result = analyze()
    if args.check:
        check(read(dest) == result, "analysis differs")
    else:
        dest.write_text(json.dumps(result, indent=2) + "\n")
    print(result["test"]["both"]["effects"]["wording_vs_layout"])
    print(result["live_crosscheck"])
