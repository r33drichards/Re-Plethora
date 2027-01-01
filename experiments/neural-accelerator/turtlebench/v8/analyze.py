"""Paired V6/V7/V8 statistics from a verified five-suite archive, never used by training."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

import numpy as np

from ..v6.analyze import csv_write, holm, require, sign_flip, summarize_episode, summarize_model
from ..v7.analyze import META, align, match_twins, rules_summary
from .jobs import RESULTS

SIZES = {"original": 319, "contrast": 480, "sealed": 120, "rules": 160, "transfer": 128}
MODELS = ("v6", "v7", "v8")
PAIRS = (("v8", "v6"), ("v8", "v7"), ("v7", "v6"))
MATCHED = ("rules", "transfer")
DRAWS = 20_000
SEED = 81723


def read_profile(archive, suite, model, sessions, hashes):
    path = archive / suite / model / "combined.json"
    with path.open() as stream:
        data = json.load(stream)
    require(data["profile"] == model, f"Wrong profile in {path}")
    witness = model == "reference"
    require(data["score_type"] == ("witness" if witness else "logits"), f"Wrong score type in {path}")
    digest = data["checkpoint_sha256"]
    if witness:
        require(digest is None, "Reference must not use learned weights")
    else:
        require(re.fullmatch("[0-9a-f]{64}", digest) and
                hashes.setdefault(model, digest) == digest, f"Inconsistent checkpoint in {path}")
    if suite != "original":
        seal = data["benchmark_sha256"]
        require(re.fullmatch("[0-9a-f]{64}", seal) and
                hashes.setdefault(suite, seal) == seal, f"Different benchmark in {path}")
    rows = []
    for case in data["cases"]:
        row = summarize_episode(case, suite, model, sessions)
        # The longitudinal request index is not the turtle's selected inventory slot.
        row.update({k: case[k] if suite in MATCHED else None for k in META})
        if suite in MATCHED and not witness:
            row["_bits"] = bytes(case["trace"][0]["features"])
        rows.append(row)
    by_id = {r["id"]: r for r in rows}
    require(len(by_id) == len(rows) == SIZES[suite], f"Missing or duplicate task in {path}")
    metrics = data["metrics"].get("all", data["metrics"])
    require(metrics["cases"] == len(rows) and all(
        metrics[k] == sum(r[field] for r in rows)
        for k, field in (("passed", "success"), ("calls", "calls"), ("decisions", "decisions"))
    ), f"Totals disagree in {path}")
    return by_id


def bootstrap(profiles, clusters, stratify, rng, draws=DRAWS):
    """Use the same resampled clusters for every model, with the sampled denominator."""
    strata = defaultdict(list)
    for _, ids in sorted(clusters.items()):
        group = profiles["v6"][ids[0]]["group"] if stratify else "all"
        passed = [sum(profiles[m][k]["success"] for k in ids) for m in MODELS]
        strata[group].append([len(ids), *passed])
    totals = np.zeros((draws, len(MODELS)+1), dtype=np.int32)
    for group in sorted(strata):
        data = np.asarray(strata[group], dtype=np.int32)
        for start in range(0, draws, 512):
            batch = totals[start:start + 512]
            sample = rng.integers(0, len(data), size=(len(batch), len(data)))
            batch += data[sample].sum(axis=1)
    return {m: totals[:, i] / totals[:, 0] for i, m in enumerate(MODELS, 1)}


def contrast(profiles, rates, a, b):
    left, right = profiles[a], profiles[b]
    counts = Counter((left[k]["success"], right[k]["success"]) for k in left)
    wins, losses = counts[True, False], counts[False, True]
    interval = np.percentile(100 * (rates[a] - rates[b]), [2.5, 97.5])
    return dict(
        n=len(left), wins=wins, losses=losses, both=counts[True, True], neither=counts[False, False],
        delta_pp=round(100 * (wins - losses) / len(left), 4), ci95_pp=interval.round(4).tolist(),
    )


def paired(profiles, sites, clusters, stratify, rng):
    rates = bootstrap(profiles, clusters, stratify, rng)
    result = {}
    for a, b in PAIRS:
        def differences(units):
            return [sum(profiles[a][k]["success"] - profiles[b][k]["success"] for k in ids)
                    for ids in units.values()]

        by_site, by_cluster = differences(sites), differences(clusters)
        result[f"{a}-{b}"] = dict(
            **contrast(profiles, rates, a, b), p_swap=sign_flip(by_cluster),
            sites_better=sum(x > 0 for x in by_site), sites_worse=sum(x < 0 for x in by_site),
            clusters_better=sum(x > 0 for x in by_cluster), clusters_worse=sum(x < 0 for x in by_cluster),
        )
    return result


def matched_summary(summary, profiles, twins, families, suite, rng):
    identical = sum(profiles["v6"][a]["goal"] == profiles["v6"][b]["goal"] for a, b in twins.values())
    require(identical == (len(twins) if suite == "transfer" else 0),
            f"Unexpected {suite} matched wording count")
    summary.update(rules=len(families), identical_twin_prompts=identical)

    # A complete match requires successful runs on both states. Preserve all
    # four matched requests of a scene pair in each bootstrap sample.
    units = defaultdict(list)
    complete = {m: {} for m in MODELS}
    for key, ids in twins.items():
        units[key[0]].append(key)
        for m in MODELS:
            complete[m][key] = dict(success=all(profiles[m][k]["success"] for k in ids),
                                    group=profiles[m][ids[0]]["group"])
    rates = bootstrap(complete, units, True, rng)
    sensitivity = bootstrap(profiles, families, False, rng)
    for a, b in PAIRS:
        row = summary["paired"][f"{a}-{b}"]
        row["complete"] = contrast(complete, rates, a, b)
        row["family_sensitivity_ci95_pp"] = contrast(profiles, sensitivity, a, b)["ci95_pp"]


def summarize_suite(profiles, suite, rng):
    sites = align(profiles, suite)
    unmatched = [site for site, ids in sites.items() if len({
        runs[k]["_initial"] for runs in profiles.values() for k in ids
    }) != 1]
    if suite in MATCHED:
        clusters, twins, families = match_twins(profiles["v6"], sites)
        models = {m: rules_summary(profiles[m], sites, twins, families) for m in MODELS}
    else:
        clusters = sites
        models = {m: summarize_model(profiles[m], sites, suite != "original") for m in MODELS}
    summary = dict(
        n=len(profiles["v6"]), sites=len(sites), matched_sites=len(sites) - len(unmatched),
        unmatched_sites=sorted(unmatched), clusters=len(clusters), models=models,
        paired=paired(profiles, sites, clusters, suite != "original", rng),
    )
    if suite in MATCHED:
        matched_summary(summary, profiles, twins, families, suite, rng)
    if suite == "transfer":
        reference = profiles["reference"]
        summary["reference"] = rules_summary(reference, sites, twins, families)
        summary["reference"]["failed_ids"] = sorted(k for k in reference if not reference[k]["success"])
    return summary


def analyze(archive, out):
    sessions, hashes, outcomes, suites = set(), {}, [], {}
    rng = np.random.default_rng(SEED)
    for suite in SIZES:
        names = (*MODELS, "reference") if suite == "transfer" else MODELS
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
            interval="Paired 95% percentile intervals for the difference in task rates. "
                     "Original clusters identical starting layouts. Contrast and Sealed resample whole "
                     "four-goal sites within domain. Rules and Transfer resample two-site pairs within domain. "
                     "A sensitivity interval instead resamples whole rule families without stratification. "
                     "These diagnostics describe the observed clusters. Training and rerun variation are unmeasured.",
            tests="Exact two-sided label swaps by cluster under exchangeability. "
                  "Holm adjusts the 15 task-rate tests. Intervals are marginal.",
            counts="Wins and losses count requests. Multiple errors can affect one request. "
                   "A change in action or path does not establish success.",
            twins="Pair and slot identify a matched request across the two condition states. "
                  "Complete matches require success on each state. Slot here is the request index.",
            sensors="Identical opening features are compared as binary vectors for V6/V7 and raw bytes for V8. "
                    "A site pair counts only when all four requests have identical opening features across states. "
                    "Rules varies the phrasing and Transfer keeps it identical. Later readings can differ.",
            reference="Only Transfer has fresh witnesses. All tasks remain in the denominators.",
        ),
    )
    comparisons, rules = [], []
    for suite, summary in suites.items():
        for pair, row in summary["paired"].items():
            lo, hi = row["ci95_pp"]
            family = row.get("family_sensitivity_ci95_pp", (None, None))
            complete = row.get("complete", {})
            limits = complete.get("ci95_pp", (None, None))
            comparisons.append(dict(
                suite=suite, pair=pair, sites=summary["sites"], clusters=summary["clusters"],
                ci95_low_pp=lo, ci95_high_pp=hi,
                **{k:v for k,v in row.items() if k not in ("ci95_pp", "complete", "family_sensitivity_ci95_pp")},
                family_ci95_low_pp=family[0], family_ci95_high_pp=family[1],
                complete_ci95_low_pp=limits[0], complete_ci95_high_pp=limits[1],
                **{"complete_"+k:complete.get(k) for k in ("n","wins","losses","both","neither","delta_pp")}
            ))
        if suite in MATCHED:
            models = dict(summary["models"])
            if "reference" in summary:
                models["reference"] = summary["reference"]
            for m, result in models.items():
                for rule, row in result["by_rule"].items():
                    rules.append(dict(suite=suite, model=m, rule=rule,
                                      **{k:v for k,v in row.items() if k != "twins"},
                                      **{"twins_"+k:v for k,v in row["twins"].items()}))
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    csv_write(out / "paired.csv", comparisons)
    csv_write(out / "outcomes.csv", outcomes)
    csv_write(out / "rules.csv", rules)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=RESULTS / "v8live")
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()
    report = analyze(args.archive, args.out)
    for name, suite in report["suites"].items():
        print(name, *(f"{m} {v['passed']}/{suite['n']}" for m, v in suite["models"].items()))
        if name == "transfer":
            print("Failed reference IDs", suite["reference"]["failed_ids"])
