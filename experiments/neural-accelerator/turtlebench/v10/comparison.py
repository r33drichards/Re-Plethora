"""Fresh V9 versus V10. The predeclared comparison is all four episodes on Spatial."""
from collections import defaultdict
import json

import numpy as np

from ..lab.comparison import groups, paired, routing
from ..v6.analyze import summarize_episode, summarize_model
from ..v7.analyze import META, rules_summary
from ..v8.spatial import JOBS
from ..v9.comparison import assignments, order_stats, SIZES as OLD
from .jobs import PROFILES, V9_HASH, read, frozen

SIZES = dict(OLD, spatial=256)
SEED = 104201
QUADS = {"order","spatial"}


def profile(folder, suite, model, sessions, fingerprints):
    content = read(folder/suite/model/"combined.json")
    assert content["profile"] == model
    assert content["checkpoint_sha256"] == dict(v9=V9_HASH, v10=frozen(), reference=None)[model]
    if suite != "original":
        assert fingerprints.setdefault(suite, content["benchmark_sha256"]) == content["benchmark_sha256"]
    records = {}
    for case in content["cases"]:
        row = summarize_episode(case, suite, model, sessions)
        if suite in ("rules", "transfer", "blind", "order", "spatial"):
            row.update({k: case[k] for k in META})
        if model != "reference":
            first = case["trace"][0]
            r = first["routing"]
            row.update(route=r["route"], method=r.get("method", "v8"), job=r["job"],
                       options=r["alternatives"], branch=r["branch"], _bits=bytes(first["features"]))
        if suite in ("blind","order","spatial"):
            row.update(wanted=JOBS[case["job"]], opposite=JOBS[case["other"]], novel=case["novel"])
        if suite in QUADS:
            row.update({k:case[k] for k in ("assignment","order","binding","alternatives")})
        records[case["id"]] = row
    assert len(records)==len(content["cases"])==SIZES[suite]
    return records


def matched_units(profiles, units, rng):
    clusters = defaultdict(list)
    for key in units:
        clusters[key[0]].append(key)
    def complete(rows):
        return {unit:dict(success=all(rows[k]["success"] for k in ids),group=rows[ids[0]]["group"])
                for unit,ids in units.items()}
    return paired(complete(profiles["v9"]),complete(profiles["v10"]),clusters,True,rng)


def summarize(profiles, suite, rng):
    base = profiles["v9"]
    for name, rows in profiles.items():
        assert rows.keys()==base.keys()
        for key,r in rows.items():
            for field in ("group","family","site","_fixture","_initial",*META,"wanted","opposite",
                          "assignment","order","binding","alternatives"):
                assert r.get(field)==base[key].get(field), (suite, name, key, field)
    sites, clusters, twins, families = groups(base,"blind" if suite in QUADS else suite)
    quads = assignments(base) if suite in QUADS else None
    summary = dict(n=len(base), sites=len(sites), clusters=len(clusters), identical_openings=len(base),
                   controls="fresh", models={})
    for m, rows in profiles.items():
        data = (rules_summary(rows, sites, twins, families) if twins
                else summarize_model(rows, sites, suite!="original"))
        if m!="reference":
            data.update(routing(rows, twins, suite in ("blind","order","spatial")))
        if quads:
            data["order"] = order_stats(rows, quads)
        summary["models"][m] = data
    summary["episodes"] = paired(base,profiles["v10"],clusters,suite!="original",rng)
    if twins:
        summary["matches"] = matched_units(profiles, twins, rng)
    if quads:
        summary["all_four"] = matched_units(profiles, quads, rng)
    return summary


def compare(folder, write=False):
    rng = np.random.default_rng(SEED)
    sessions = set()
    fingerprints, suites = {}, {}
    for name in SIZES:
        labels = [*PROFILES,"reference"] if name=="spatial" else PROFILES
        profiles = {m:profile(folder,name,m,sessions,fingerprints) for m in labels}
        suites[name] = summarize(profiles,name,rng)
    assert len(sessions)==3886
    gates = dict(original=suites["original"]["episodes"]["delta_pp"]>=-2,
                 retention=sum(suites[s]["models"]["v10"]["passed"]-suites[s]["models"]["v9"]["passed"]
                               for s in OLD if s!="original")>=0,
                 order=suites["order"]["all_four"]["delta_pp"]>=0,
                 spatial=suites["spatial"]["all_four"]["delta_pp"]>0)
    report = dict(suites=suites, gates=gates, sessions=len(sessions),
                  benchmarks=fingerprints, checkpoints=dict(v9=V9_HASH,v10=frozen()),
                  method=dict(seed=SEED, draws=20000, primary="All four episodes per assignment on Spatial",
                              clusters="Resample whole layout pairs within group. Exact two-sided cluster swaps. "
                              "All other analyses descriptive."))
    path = folder/"comparison.json"
    if write:
        with path.open("x") as f:
            f.write(json.dumps(report, sort_keys=True, indent=2)+"\n")
    else:
        assert read(path)==report
    return report
