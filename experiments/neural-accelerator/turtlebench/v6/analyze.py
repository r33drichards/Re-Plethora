"""Paired analysis of the complete, independently verified V6 Minecraft archive.

Run after v6.collect. No inference, task generation or checkpoint selection.
CIs describe resampling the observed sites, with no repeated game or training seeds.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

import numpy as np


RESULTS = Path(__file__).resolve().parent / "results"
SIZES = {"original": 319, "contrast": 480, "sealed": 120}
MODELS = ("v4", "v5", "v6")
PAIRS = (("v6", "v4"), ("v6", "v5"), ("v5", "v4"))
DRAWS = 20_000
SEED = 61723


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def scene(fixture):
    """Match all prompts with the same physical start, including wording twins."""
    hardware = {k: v for k, v in fixture.items() if k not in ("goal", "budget")}
    for key in ("items", "blocks", "drops"):
        hardware[key] = sorted(hardware[key], key=canonical)
    return hashlib.sha256(canonical(hardware).encode()).hexdigest()


def summarize_episode(row, suite, profile, sessions):
    key = row["archive"], row["session"]
    label = f"{suite}/{profile}/{row['id']}"
    require(key not in sessions, f"Session reused at {label}")
    sessions.add(key)
    require(row["success"] is (not row["errors"]), f"Inconsistent grade at {label}")
    trace = row["trace"]
    require(trace and len(trace) == row["decisions"], f"Invalid trace at {label}")
    path = [event["action"] for event in trace]
    require(row["calls"] == len(path) - path.count("stop"), f"Wrong call count at {label}")
    fixture = row["fixture"]
    require(all(e["request"] == fixture["goal"] for e in trace), f"Request changed at {label}")
    # Only item entity order may vary in a matched initial sensor frame.
    initial = trace[0]["obs"]
    observed = canonical({**initial, "entities": sorted(initial["entities"], key=canonical)})
    state = scene(fixture)
    return dict(
        suite=suite, model=profile, id=row["id"], group=row["group"], family=row["family"],
        site=state if suite == "original" else row["site"], goal=fixture["goal"],
        archive=row["archive"], session=row["session"], success=row["success"],
        calls=row["calls"], decisions=row["decisions"], elapsed_ms=row["elapsed_ms"],
        first=path[0], path=" ".join(path), errors=row["errors"],
        _state=state, _initial=observed, _fixture=canonical(fixture),
    )


def read_profile(archive, suite, model, sessions, hashes):
    path = archive / suite / model / "combined.json"
    with path.open() as stream:
        data = json.load(stream)
    require(data["profile"] == model, f"Wrong profile in {path}")
    ref = model == "reference"
    require(data["score_type"] == ("witness" if ref else "logits"), f"Wrong score type in {path}")
    digest = data["checkpoint_sha256"]
    if ref:
        require(digest is None, "Reference must not use learned weights")
    else:
        require(re.fullmatch("[0-9a-f]{64}", digest) and
                hashes.setdefault(model, digest) == digest, f"Inconsistent checkpoint in {path}")
    if suite != "original":
        benchmark = data["benchmark_sha256"]
        require(re.fullmatch("[0-9a-f]{64}", benchmark) and
                hashes.setdefault(suite, benchmark) == benchmark, f"Different benchmark in {path}")
    rows = [summarize_episode(r, suite, model, sessions) for r in data["cases"]]
    by_id = {r["id"]: r for r in rows}
    require(len(by_id) == len(rows) == SIZES[suite], f"Missing or duplicate task in {path}")
    metrics = data["metrics"].get("all", data["metrics"])
    require(metrics["cases"] == len(rows) and all(
        metrics[k] == sum(r[field] for r in rows)
        for k, field in (("passed", "success"), ("calls", "calls"), ("decisions", "decisions"))
    ), f"Totals disagree in {path}")
    return by_id


def align(profiles, suite):
    """Align by task ID, retaining observations even if initial readings differ."""
    base = profiles["v4"]
    sites = defaultdict(list)
    for name, runs in profiles.items():
        require(runs.keys() == base.keys(), f"Different cases in {suite}/{name}")
        for key, row in runs.items():
            for field in ("site", "group", "family", "_fixture"):
                require(row[field] == base[key][field], f"Changed {field} in {suite}/{name}/{key}")
    for key, row in base.items():
        sites[row["site"]].append(key)
    if suite != "original":
        for site, ids in sites.items():
            require(len(ids) == len({base[k]["goal"] for k in ids}) == 4 and
                    all(len({base[k][f] for k in ids}) == 1 for f in ("_state", "group")),
                    f"Expected four distinct goals on one layout at {site}")
    return sites


def breakdown(rows, field):
    n = Counter(r[field] for r in rows)
    passed = Counter(r[field] for r in rows if r["success"])
    return {k: {"n": n[k], "passed": passed[k]} for k in sorted(n)}


def category(issue):
    if issue.startswith("inventory "):
        return "inventory"
    return re.sub(r" at [0-9]+$", "", issue)


def summarize_model(runs, sites, four):
    rows = list(runs.values())
    passed = sum(r["success"] for r in rows)
    errors = Counter()
    for row in rows:
        errors.update({category(e) for e in row["errors"]})
    result = dict(
        passed=passed, failed=len(rows) - passed, rate_pct=round(100 * passed / len(rows), 4),
        errors=dict(errors), calls=sum(r["calls"] for r in rows),
        decisions=sum(r["decisions"] for r in rows), by_group=breakdown(rows, "group"),
        by_family=breakdown(rows, "family"), all_four=None,
    )
    if four:
        histogram = Counter(sum(runs[k]["success"] for k in ids) for ids in sites.values())
        result.update(
            all_four=histogram[4], site_pass_histogram=[histogram[i] for i in range(5)],
            **{"distinct_" + field: sum(
                len({runs[k][field] for k in ids}) > 1 for ids in sites.values()
            ) for field in ("first", "path")}
        )
    return result


def sign_flip(deltas):
    """Exact two-sided randomization tail under independent site label swaps."""
    counts = Counter({0: 1})
    for delta in deltas:
        if delta:
            next_counts = Counter()
            for value, n in counts.items():
                next_counts[value + delta] += n
                next_counts[value - delta] += n
            counts = next_counts
    observed = abs(sum(deltas))
    return sum(n for x, n in counts.items() if abs(x) >= observed) / sum(counts.values())


def holm(comparisons):
    """Step-down family-wise adjustment across all suite-by-model comparisons."""
    high = 0
    for i, row in enumerate(sorted(comparisons, key=lambda r: r["p_swap"])):
        high = max(high, (len(comparisons) - i) * row["p_swap"])
        row["p_holm"] = min(1.0, high)


def paired(profiles, sites, stratify, rng, draws=DRAWS):
    """Draw whole sites jointly across models and always use the sampled case count."""
    strata = defaultdict(list)
    for site, ids in sorted(sites.items()):
        group = profiles["v4"][ids[0]]["group"] if stratify else "all"
        totals = [sum(profiles[m][k]["success"] for k in ids) for m in MODELS]
        strata[group].append([len(ids), *totals])
    totals = np.zeros((draws, 1 + len(MODELS)), dtype=np.int32)
    for group in sorted(strata):
        data = np.asarray(strata[group], dtype=np.int32)
        # Batches bound memory with hundreds of sites and many draws.
        for start in range(0, draws, 512):
            batch = totals[start:start + 512]
            sample = rng.integers(0, len(data), size=(len(batch), len(data)))
            batch += data[sample].sum(axis=1)
    estimates = {m: totals[:, j] / totals[:, 0] for j, m in enumerate(MODELS, 1)}
    output = {}
    for a, b in PAIRS:
        left, right = profiles[a], profiles[b]
        counts = Counter((left[k]["success"], right[k]["success"]) for k in left)
        wins, losses = counts[True, False], counts[False, True]
        diff = [sum(left[k]["success"] - right[k]["success"] for k in ids)
                for ids in sites.values()]
        interval = np.percentile((estimates[a] - estimates[b]) * 100, [2.5, 97.5])
        output[f"{a}-{b}"] = dict(
            wins=wins, losses=losses, both=counts[True, True], neither=counts[False, False],
            delta_pp=round(100 * (wins - losses) / len(left), 4),
            ci95_pp=interval.round(4).tolist(), p_swap=sign_flip(diff),
            sites_better=sum(x > 0 for x in diff), sites_worse=sum(x < 0 for x in diff),
        )
    return output


def summarize_suite(profiles, suite, rng):
    sites = align(profiles, suite)
    four = suite != "original"
    unmatched = [site for site, ids in sites.items() if len({
        runs[k]["_initial"] for runs in profiles.values() for k in ids
    }) != 1]
    summary = dict(
        n=len(profiles["v4"]), sites=len(sites), matched_sites=len(sites) - len(unmatched),
        unmatched_sites=sorted(unmatched),
        models={m: summarize_model(profiles[m], sites, four) for m in MODELS},
        paired=paired(profiles, sites, four, rng),
    )
    if suite == "sealed":
        reference = profiles["reference"]
        summary["reference"] = summarize_model(reference, sites, True)
        summary["reference"]["failed_ids"] = sorted(k for k in reference if not reference[k]["success"])
    return summary


def csv_write(dest, rows):
    with dest.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(archive, out):
    sessions, hashes, outcomes, suites = set(), {}, [], {}
    rng = np.random.default_rng(SEED)
    for suite in SIZES:
        names = (*MODELS, "reference") if suite == "sealed" else MODELS
        profiles = {m: read_profile(archive, suite, m, sessions, hashes) for m in names}
        suites[suite] = summarize_suite(profiles, suite, rng)
        for model in names:
            for row in profiles[model].values():
                public = {k: v for k, v in row.items() if not k.startswith("_")}
                public["errors"] = " | ".join(row["errors"])
                outcomes.append(public)
    holm([r for s in suites.values() for r in s["paired"].values()])
    report = dict(
        suites=suites, sha256=hashes, sessions=len(sessions),
        method=dict(
            draws=DRAWS, seed=SEED,
            interval="Paired 95% percentile bootstrap of task-rate differences. "
                     "Original bundles identical initial layouts excluding prompt and budget. "
                     "Four-goal suites resample sites within group. No game or training seed variation.",
            tests="Exact two-sided sign flips of net gains by site under exchangeability. "
                  "Holm adjusts the nine suite-by-pair tests. Intervals are marginal.",
            counts="Wins and losses are tasks. Errors count affected sessions per category and may overlap. "
                   "A changed action or path does not establish success.",
            reference="Live witness runs only on sealed tasks. Retain all tasks even if a witness fails.",
        ),
    )
    comparisons = []
    for suite, summary in suites.items():
        for pair, row in summary["paired"].items():
            lo, hi = row["ci95_pp"]
            comparisons.append(dict(
                suite=suite, pair=pair, n=summary["n"], sites=summary["sites"],
                ci95_low_pp=lo, ci95_high_pp=hi, **{k: v for k, v in row.items() if k != "ci95_pp"}
            ))
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    csv_write(out / "paired.csv", comparisons)
    csv_write(out / "outcomes.csv", outcomes)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=RESULTS / "v6live")
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()
    report = analyze(args.archive, args.out)
    for name, suite in report["suites"].items():
        print(name, *(f"{m} {v['passed']}/{suite['n']}" for m, v in suite["models"].items()))
        if name == "sealed":
            print("Failed reference IDs", suite["reference"]["failed_ids"])
