"""Paired V6/V7 statistics from a verified four-suite archive, never used by training."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

import numpy as np

from ..v6.analyze import csv_write, holm, require, sign_flip, summarize_episode, summarize_model

RESULTS = Path(__file__).resolve().parent / "results"
SIZES = {"original": 319, "contrast": 480, "sealed": 120, "rules": 160}
MODELS = ("v6", "v7")
DRAWS = 20_000
SEED = 71723
META = ("rule", "pair", "slot", "truth")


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
        row.update({k: case[k] if suite == "rules" else None for k in META})
        if suite == "rules" and not witness:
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


def align(profiles, suite):
    base = profiles["v6"]
    sites = defaultdict(list)
    for name, runs in profiles.items():
        require(runs.keys() == base.keys(), f"Different cases in {suite}/{name}")
        for key, row in runs.items():
            for field in ("site", "group", "family", "_fixture", *META):
                require(row[field] == base[key][field], f"Changed {field} in {suite}/{name}/{key}")
    for key, row in base.items():
        sites[row["site"]].append(key)
    if suite != "original":
        for site, ids in sites.items():
            require(len(ids) == len({base[k]["goal"] for k in ids}) == 4 and
                    all(len({base[k][f] for k in ids}) == 1 for f in ("_state", "group")),
                    f"Expected four distinct goals on one layout at {site}")
    return sites


def match_twins(base, sites):
    """Cluster at the matched-world level, pair individual requests within each cluster."""
    clusters, twins, families = defaultdict(list), defaultdict(list), defaultdict(list)
    for site, ids in sites.items():
        require(all(len({base[k][f] for k in ids}) == 1 for f in ("rule", "pair", "truth")),
                f"Mixed rule, pair or truth at {site}")
        require({base[k]["slot"] for k in ids} == {1, 2, 3, 4}, f"Bad request indices at {site}")
        for k in ids:
            row = base[k]
            require(type(row["truth"]) is bool, f"Missing truth label at {k}")
            clusters[row["pair"]].append(k)
            twins[row["pair"], row["slot"]].append(k)
            families[row["rule"]].append(k)
    for pair, ids in clusters.items():
        require(len(ids) == 8 and len({base[k]["site"] for k in ids}) == 2 and
                len({base[k]["_state"] for k in ids}) == 2 and
                all(len({base[k][f] for k in ids}) == 1 for f in ("rule", "group")),
                f"Expected two sites under one rule for {pair}")
    for pair_slot, ids in twins.items():
        require(len(ids) == 2 and {base[k]["truth"] for k in ids} == {True, False},
                f"Expected both outcomes for {pair_slot}")
    return clusters, twins, families


def twin_scores(runs, twins):
    histogram = Counter(sum(runs[k]["success"] for k in ids) for ids in twins.values())
    report = dict(
        n=len(twins), both=histogram[2], one=histogram[1], neither=histogram[0],
        changed_first=sum(runs[a]["first"] != runs[b]["first"] for a, b in twins.values()),
        changed_path=sum(runs[a]["path"] != runs[b]["path"] for a, b in twins.values()),
        site_pairs=len({pair for pair, slot in twins}),
        same_raw=sum(runs[a]["_initial"] == runs[b]["_initial"] for a, b in twins.values()),
        same_sensor_bits=None, same_sensor_site_pairs=None,
    )
    if "_bits" in next(iter(runs.values())):
        equal = Counter(pair for (pair, slot), (a, b) in twins.items()
                        if runs[a]["_bits"] == runs[b]["_bits"])
        report.update(same_sensor_bits=sum(equal.values()),
                      same_sensor_site_pairs=sum(n == 4 for n in equal.values()))
    return report


def rules_summary(runs, sites, twins, families):
    result = summarize_model(runs, sites, True)
    result["twins"] = twin_scores(runs, twins)
    detail = result["by_rule"] = {}
    for rule, ids in sorted(families.items()):
        tt = {t: keys for t, keys in twins.items() if runs[keys[0]]["rule"] == rule}
        local = [runs[k] for k in ids]
        detail[rule] = dict(
            n=len(ids), passed=sum(r["success"] for r in local),
            true_passed=sum(r["success"] and r["truth"] for r in local),
            false_passed=sum(r["success"] and not r["truth"] for r in local),
            sites=len({r["site"] for r in local}),
            twins=twin_scores(runs, tt),
        )
    return result


def interval(profiles, clusters, stratify, rng, draws=DRAWS):
    """Sample complete clusters jointly and track the varying task denominator."""
    strata = defaultdict(list)
    for _, ids in sorted(clusters.items()):
        group = profiles["v6"][ids[0]]["group"] if stratify else "all"
        delta = sum(profiles["v7"][k]["success"] - profiles["v6"][k]["success"] for k in ids)
        strata[group].append([len(ids), delta])
    totals = np.zeros((draws, 2), dtype=np.int32)
    for group in sorted(strata):
        data = np.asarray(strata[group], dtype=np.int32)
        for start in range(0, draws, 512):
            batch = totals[start:start + 512]
            sample = rng.integers(0, len(data), size=(len(batch), len(data)))
            batch += data[sample].sum(axis=1)
    ratio = 100 * totals[:, 1] / totals[:, 0]
    return np.percentile(ratio, [2.5, 97.5]).round(4).tolist()


def paired(profiles, sites, clusters, stratify, rng):
    left, right = profiles["v7"], profiles["v6"]
    counts = Counter((left[k]["success"], right[k]["success"]) for k in left)
    wins, losses = counts[True, False], counts[False, True]

    def differences(units):
        return [sum(left[k]["success"] - right[k]["success"] for k in ids)
                for ids in units.values()]

    by_site, by_cluster = differences(sites), differences(clusters)
    return {"v7-v6": dict(
        wins=wins, losses=losses, both=counts[True, True], neither=counts[False, False],
        delta_pp=round(100 * (wins - losses) / len(left), 4),
        ci95_pp=interval(profiles, clusters, stratify, rng), p_swap=sign_flip(by_cluster),
        sites_better=sum(x > 0 for x in by_site), sites_worse=sum(x < 0 for x in by_site),
        clusters_better=sum(x > 0 for x in by_cluster), clusters_worse=sum(x < 0 for x in by_cluster),
    )}


def summarize_suite(profiles, suite, rng):
    sites = align(profiles, suite)
    unmatched = [site for site, ids in sites.items() if len({
        runs[k]["_initial"] for runs in profiles.values() for k in ids
    }) != 1]
    if suite == "rules":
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
    if suite == "rules":
        reference = profiles["reference"]
        summary["reference"] = rules_summary(reference, sites, twins, families)
        summary["reference"]["failed_ids"] = sorted(k for k in reference if not reference[k]["success"])
        summary["rules"] = len(families)
        summary["family_sensitivity_ci95_pp"] = interval(profiles, families, False, rng)
        summary["identical_twin_prompts"] = sum(
            profiles["v6"][a]["goal"] == profiles["v6"][b]["goal"] for a, b in twins.values()
        )
    return summary


def analyze(archive, out):
    sessions, hashes, outcomes, suites = set(), {}, [], {}
    rng = np.random.default_rng(SEED)
    for suite in SIZES:
        names = (*MODELS, "reference") if suite == "rules" else MODELS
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
            interval="Paired 95% percentile intervals for the V7 minus V6 task rate. "
                     "Original clusters identical starting layouts. Contrast and Sealed resample whole "
                     "four-goal sites within domain. Rules resamples two-site pairs within domain. "
                     "A sensitivity interval instead resamples whole rule families without stratification. "
                     "These diagnostics describe the observed clusters, not new training seeds or reruns.",
            tests="Exact two-sided label swaps by cluster under exchangeability. "
                  "Holm adjusts the four suite tests. Intervals are marginal.",
            counts="Wins and losses count requests. Multiple errors can affect one request. "
                   "A change in action or path does not establish success.",
            twins="Pair and slot identify a matched request across the two condition states. "
                  "Both counts matches that succeeded on each state. Slot here is the request index.",
            sensors="Same sensor bits counts matched requests with identical first-step binary vectors. "
                    "Same sensor site pairs counts pairs where this holds for all four requests. "
                    "The goals are paraphrased and can differ across sites. Later readings may differ.",
            reference="Only Rules has live witnesses. All tasks remain in the denominators.",
        ),
    )
    comparisons, rules = [], []
    for suite, summary in suites.items():
        for pair, row in summary["paired"].items():
            lo, hi = row["ci95_pp"]
            comparisons.append(dict(
                suite=suite, pair=pair, n=summary["n"], sites=summary["sites"], clusters=summary["clusters"],
                ci95_low_pp=lo, ci95_high_pp=hi, **{k:v for k,v in row.items() if k != "ci95_pp"}
            ))
    summary = suites["rules"]
    for m, result in {**summary["models"], "reference": summary["reference"]}.items():
        for rule, row in result["by_rule"].items():
            rules.append(dict(model=m, rule=rule, **{k:v for k,v in row.items() if k != "twins"},
                              **{"twins_"+k:v for k,v in row["twins"].items()}))
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    csv_write(out / "paired.csv", comparisons)
    csv_write(out / "outcomes.csv", outcomes)
    csv_write(out / "rules.csv", rules)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=RESULTS / "v7live")
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()
    report = analyze(args.archive, args.out)
    for name, suite in report["suites"].items():
        print(name, *(f"{m} {v['passed']}/{suite['n']}" for m, v in suite["models"].items()))
        if name == "rules":
            print("Failed reference IDs", suite["reference"]["failed_ids"])
