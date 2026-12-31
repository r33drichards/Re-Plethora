"""Primary comparison on Boundary is V17 versus V14, all four episodes per assignment."""
from collections import defaultdict
import json

import numpy as np

from ..lab.comparison import groups, paired, routing
from ..v6.analyze import summarize_episode, summarize_model
from ..v7.analyze import META, rules_summary
from ..v8.spatial import JOBS
from ..v9.comparison import assignments, order_stats
from ..v11.comparison import SIZES as OLD
from .jobs import PROFILES, V14_HASH, CHALLENGER, FREEZE, read, frozen

SIZES = dict(OLD, boundary=256)
SEED = 174201
QUADS = {"order", "spatial", "grammar", "boundary"}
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
            row.update(wanted=JOBS[case["job"]], opposite=JOBS[case["other"]], novel=case["novel"])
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


def summarize(profiles, suite, seed):
    base = profiles["v14"]
    for name, rows in profiles.items():
        assert rows.keys() == base.keys()
        for key, r in rows.items():
            for field in ("group", "family", "site", "_fixture", "_initial", *META,
                          "wanted", "opposite", "novel", "assignment", "order", "binding", "alternatives"):
                assert r.get(field) == base[key].get(field), (suite, name, key, field)
    sites, clusters, twins, families = groups(base, "blind" if suite in QUADS else suite)
    quads = assignments(base) if suite in QUADS else None
    summary = dict(n=len(base), sites=len(sites), clusters=len(clusters), identical_openings=len(base),
                   controls="fresh", models={})
    for m, rows in profiles.items():
        data = (rules_summary(rows, sites, twins, families) if twins
                else summarize_model(rows, sites, suite != "original"))
        if m != "reference":
            data.update(routing(rows, twins, suite in SEMANTIC))
        if quads:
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
        return result

    summary.update(contrast(base, profiles["v17"]))
    summary["extra"] = {f"challenger_vs_{model}": contrast(profiles[model], profiles[CHALLENGER])
                        for model in ("v14", "v17")}
    return summary


def gates(suites, model):
    def gain(suite, key):
        stats = suites[suite]["models"]
        def count(m):
            return stats[m]["order"]["complete"] if key == "complete" else stats[m]["passed"]
        return count(model) - count("v14")

    return dict(original=100*gain("original", "passed") >= -2*SIZES["original"],
                retention=sum(gain(s, "passed") for s in OLD if s != "original") >= 0,
                order=gain("order", "complete") >= 0,
                spatial=gain("spatial", "complete") >= 0,
                grammar=gain("grammar", "complete") >= 0,
                boundary=gain("boundary", "complete") > 0)


def compare(folder, write=False):
    sessions = set()
    fingerprints, suites = {}, {}
    checkpoints = {"v14": V14_HASH, "v17": frozen(), CHALLENGER: read(FREEZE)["challenger_sha256"]}
    for i, name in enumerate(SIZES):
        labels = [*PROFILES, "reference"] if name == "boundary" else PROFILES
        profiles = {m: profile(folder, name, m, sessions, fingerprints, checkpoints) for m in labels}
        suites[name] = summarize(profiles, name, SEED+i)
    assert len(sessions) == 7237
    report = dict(suites=suites, gates=gates(suites, "v17"), sessions=len(sessions),
                  challenger=CHALLENGER, challenger_gates=gates(suites, CHALLENGER),
                  benchmarks=fingerprints, checkpoints=checkpoints,
                  method=dict(seed=SEED, draws=20000, primary="V17 vs V14, all four episodes per assignment on Boundary",
                              clusters="Resample whole layout pairs within group. Exact two-sided cluster swaps. "
                              "Other analyses, including both challenger comparisons, are descriptive."))
    path = folder/"comparison.json"
    if write:
        with path.open("x") as f:
            f.write(json.dumps(report, sort_keys=True, indent=2)+"\n")
    else:
        assert read(path) == report
    return report
