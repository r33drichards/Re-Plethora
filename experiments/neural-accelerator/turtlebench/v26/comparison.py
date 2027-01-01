"""Primary comparison on supported Math is V26 versus V23, all four episodes per assignment."""
from collections import Counter, defaultdict
import json

import numpy as np

from ..lab.comparison import groups, paired, routing
from ..v6.analyze import summarize_episode, summarize_model
from ..v7.analyze import META, rules_summary
from ..v8.spatial import JOBS
from ..v9.comparison import assignments, order_stats
from ..v17.comparison import SIZES as OLD
from .jobs import PROFILES, V23_HASH, CHALLENGER, FREEZE, read, frozen

SIZES = dict(OLD, math=256)
SEED = 264201
QUADS = {"order", "spatial", "grammar", "boundary", "math"}
SEMANTIC = QUADS | {"blind"}
MATCHED = SEMANTIC | {"rules", "transfer"}


def profile(folder, suite, model, sessions, fingerprints, checkpoints):
    content = read(folder/suite/model/"combined.json")
    assert content["profile"] == model
    assert content["checkpoint_sha256"] == (None if model == "reference" else checkpoints[model])
    if suite != "original":
        stamp = content["benchmark_sha256"]
        assert fingerprints.setdefault(suite, stamp) == stamp
    records = {}
    for case in content["cases"]:
        row = summarize_episode(case, suite, model, sessions)
        if suite in MATCHED:
            row.update({k: case[k] for k in META})
        if model != "reference":
            first = case["trace"][0]
            r = first["routing"]
            row.update(route=r["route"], method=r.get("method", "v8"), job=r["job"],
                       options=r["alternatives"], branch=r["branch"], _bits=bytes(first["features"]))
        if suite in SEMANTIC:
            row.update(wanted=JOBS[case["job"]] if case["job"] >= 0 else "stop",
                       opposite=JOBS[case["other"]] if case["other"] >= 0 else "stop",
                       novel=case["novel"])
        if suite in QUADS:
            row.update({k: case[k] for k in ("assignment", "order", "binding", "alternatives")})
        records[case["id"]] = row
    assert len(records) == len(content["cases"]) == SIZES[suite]
    return records


def matched_units(before, after, units, rng):
    """Keep every assignment or wording from the same pair in one resampling unit."""
    clusters = defaultdict(list)
    for key in units:
        clusters[key[0]].append(key)

    def complete(rows):
        return {unit: dict(success=all(rows[k]["success"] for k in ids), group=rows[ids[0]]["group"])
                for unit, ids in units.items()}

    return paired(complete(before), complete(after), clusters, True, rng)


def math_groups(base):
    """Match by physical site on no-op requests. These have no boolean truth label."""
    sites, _, _, _ = groups(base, "contrast")
    clusters, twins, quads = (defaultdict(list) for _ in range(3))
    for k, row in base.items():
        assert (row["group"] == "unsupported") == (row["truth"] is None)
        clusters[row["pair"]].append(k)
        twins[row["pair"], row["slot"]].append(k)
        quads[row["pair"], row["assignment"]].append(k)
    assert (len(sites), len(clusters), len(twins), len(quads)) == (64, 32, 128, 64)
    for keys in clusters.values():
        assert len(keys) == 8 and len({base[k]["site"] for k in keys}) == 2
        assert len({base[k]["group"] for k in keys}) == 1
    for a, b in twins.values():
        x, y = base[a], base[b]
        assert x["site"] != y["site"] and x["_initial"] != y["_initial"]
        assert x["rule"] == y["rule"] and x["goal"] == y["goal"]
        assert x["wanted"] == y["opposite"] and x["opposite"] == y["wanted"]
        if x["truth"] is None:
            assert x["wanted"] == x["opposite"] == "stop"
        else:
            assert x["truth"] != y["truth"] and x["wanted"] != y["wanted"]
    for keys in quads.values():
        batch = [base[k] for k in keys]
        assert len(batch) == 4 and len({r["rule"] for r in batch}) == 1
        assert len({tuple(r["alternatives"]) for r in batch}) == 1
        for site in {r["site"] for r in batch}:
            a, b = (r for r in batch if r["site"] == site)
            assert {a["order"], b["order"]} == {"positive-first", "negative-first"}
            assert a["wanted"] == b["wanted"] and a["_initial"] == b["_initial"]
    assert len(subset(base, quads, True)) == 48
    return sites, clusters, twins, quads


def subset(rows, quads, supported):
    return {unit: keys for unit, keys in quads.items() if (rows[keys[0]]["truth"] is not None) == supported}


def math_order(rows, quads):
    completed = [keys for keys in quads.values() if all(rows[k]["success"] for k in keys)]
    pairs = defaultdict(list)
    for key, r in rows.items():
        pairs[r["site"], r["assignment"]].append(key)
    return dict(n=len(quads), complete=len(completed),
                passes_by_order={order: sum(r["order"] == order and r["success"] for r in rows.values())
                                 for order in ("positive-first", "negative-first")},
                order_pairs_both=sum(rows[a]["success"] and rows[b]["success"] for a, b in pairs.values()),
                group_complete=dict(Counter(rows[keys[0]]["group"] for keys in completed)))


def math_stats(rows, quads):
    # The route measures intentional abstention independently of an incidental
    # stop from any older controller. Passes also require an unaltered endpoint.
    result = {}
    for supported, name in [(True, "supported"), (False, "unsupported")]:
        units = subset(rows, quads, supported)
        runs = [rows[k] for keys in units.values() for k in keys]
        assert all(r["path"] == "stop" for r in runs if r.get("route") == "abstain")
        result[name + "_passed"] = sum(r["success"] for r in runs)
        result[name + "_complete"] = sum(all(rows[k]["success"] for k in keys) for keys in units.values())
        result[name + "_stops"] = sum(r["path"] == "stop" for r in runs)
        result["false_alarm" if supported else "detected"] = sum(r.get("route") == "abstain" for r in runs)
    return result


def math_contrasts(before, after, quads, rng):
    outcome = {}
    for supported, name in ((True, "supported"), (False, "unsupported")):
        units = subset(before, quads, supported)
        outcome[name + "_four"] = matched_units(before, after, units, rng)
        ids = [k for keys in units.values() for k in keys]
        clusters = defaultdict(list)
        for k in ids:
            clusters[before[k]["pair"]].append(k)
        outcome[name + "_episodes"] = paired({k: before[k] for k in ids}, {k: after[k] for k in ids},
                                              clusters, True, rng)
    return outcome


def summarize(profiles, suite, seed):
    base = profiles["v23"]
    for name, rows in profiles.items():
        assert rows.keys() == base.keys()
        for key, r in rows.items():
            for field in ("group", "family", "site", "_fixture", "_initial", *META,
                          "wanted", "opposite", "novel", "assignment", "order", "binding", "alternatives"):
                assert r.get(field) == base[key].get(field), (suite, name, key, field)
    math = suite == "math"
    if math:
        sites, clusters, twins, quads = math_groups(base)
    else:
        sites, clusters, twins, families = groups(base, "blind" if suite in QUADS else suite)
        quads = assignments(base) if suite in QUADS else None
    summary = dict(n=len(base), sites=len(sites), clusters=len(clusters), identical_openings=len(base),
                   controls="fresh", models={})
    for m, rows in profiles.items():
        data = (rules_summary(rows, sites, twins, families) if twins and not math
                else summarize_model(rows, sites, suite != "original"))
        if m != "reference":
            data.update(routing(rows, twins, suite in SEMANTIC and not math))
        if math:
            data["order"] = math_order(rows, quads)
            data["math"] = math_stats(rows, quads)
        elif quads:
            data["order"] = order_stats(rows, quads)
        summary["models"][m] = data

    def contrast(before, after):
        # Every contrast receives the same cluster draws within a suite.
        rng = np.random.default_rng(seed)
        result = dict(episodes=paired(before, after, clusters, suite != "original", rng))
        if twins:
            result["matches"] = matched_units(before, after, twins, rng)
        if quads:
            result["all_four"] = matched_units(before, after, quads, rng)
        if math:
            result.update(math_contrasts(before, after, quads, rng))
        return result

    summary.update(contrast(base, profiles["v26"]))
    summary["extra"] = {f"challenger_vs_{model}": contrast(profiles[model], profiles[CHALLENGER])
                        for model in ("v23", "v26")}
    return summary


def gates(suites, model):
    def gain(suite, key):
        stats = suites[suite]["models"]
        def count(m):
            return stats[m]["order"]["complete"] if key == "complete" else stats[m]["passed"]
        return count(model) - count("v23")

    math = suites["math"]["models"]
    current, baseline = math[model]["math"], math["v23"]["math"]
    return dict(original=100*gain("original", "passed") >= -2*SIZES["original"],
                retention=sum(gain(s, "passed") for s in OLD if s != "original") >= 0,
                order=gain("order", "complete") >= 0,
                spatial=gain("spatial", "complete") >= 0,
                grammar=gain("grammar", "complete") >= 0,
                boundary=gain("boundary", "complete") >= 0,
                math=current["supported_complete"] > baseline["supported_complete"],
                unsupported=100*current["unsupported_passed"] >= 90*64,
                false_alarm=100*current["false_alarm"] <= 5*192)


def compare(folder, write=False):
    sessions = set()
    fingerprints, suites = {}, {}
    checkpoints = {"v23": V23_HASH, "v26": frozen(), CHALLENGER: read(FREEZE)["challenger_sha256"]}
    for i, name in enumerate(SIZES):
        labels = [*PROFILES, "reference"] if name == "math" else PROFILES
        profiles = {m: profile(folder, name, m, sessions, fingerprints, checkpoints) for m in labels}
        suites[name] = summarize(profiles, name, SEED+i)
    assert len(sessions) == 8005
    assert suites["math"]["models"]["reference"]["passed"] == 256
    report = dict(suites=suites, gates=gates(suites, "v26"), sessions=len(sessions),
                  challenger=CHALLENGER, challenger_gates=gates(suites, CHALLENGER),
                  benchmarks=fingerprints, checkpoints=checkpoints,
                  method=dict(seed=SEED, draws=20000, primary="V26 vs V23, all four episodes per supported assignment on Math",
                              clusters="Resample whole layout pairs within group. Exact two-sided cluster swaps. "
                              "Other analyses, including both challenger comparisons, are descriptive."))
    path = folder/"comparison.json"
    if write:
        with path.open("x") as f:
            f.write(json.dumps(report, sort_keys=True, indent=2)+"\n")
    else:
        assert read(path) == report
    return report
