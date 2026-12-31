"""Post-freeze comparisons. A cluster contains every trial sharing a pair of layouts."""
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from ..lab.comparison import ARCHIVED, SIZES as OLD, groups, paired, routing
from ..v6.analyze import holm, summarize_episode, summarize_model
from ..v7.analyze import META, rules_summary
from ..v8.spatial import JOBS
from .jobs import HERE, PROFILES, V8_HASH, LAB_HASH, digest, read, frozen

LAB = HERE.parent/"lab/results/lablive"
PREVIOUS = HERE.parent/"v8/results/v8live"
SIZES = dict(OLD, order=256)
SEED = 94102
ORDER = ("positive-first", "negative-first")
HISTORY = {
    "lab": {
        "original": "05f60ee07717289fb1be70d432ddeb28b5c57c2ea0d80d20e1a02cb4ad20b39a",
        "contrast": "668baf3319f29dcdfaa9af9fd1035ed2270b39ee2cc3ee1c0add5147afeb1656",
        "sealed": "79accb334339fd42bb79292f5ad735eb87feb8c6ebe0bcb812456d3679eaa4a0",
        "rules": "9d2eb2f725c99e7d8341f6c26551011ac421b7c46ded6cd8378fafbf32aae117",
        "transfer": "c456de5b4f81a1fcc334e365c16eb6e666bda8ab2ca1fd9903e6c30583041a1e",
        "blind": "58f837d9b239892c5c783d7b304d0dc0a1239004d049a02d902b79bfc2eb4fc3",
    },
    "v8": dict(ARCHIVED, blind="412d0fbffad56838f10785d2d85512b141ab17ffc904a48d43bfabe3c537f845"),
}


def source(folder, suite, model):
    if suite in OLD and model in HISTORY:
        directory = LAB if model=="lab" or suite=="blind" else PREVIOUS
        path = directory/suite/("trial" if model=="lab" else "v8")/"combined.json"
        assert digest(path)==HISTORY[model][suite], path
        return path
    return folder/suite/model/"combined.json"


def profile(folder, suite, model, sessions, fingerprints):
    file = source(folder, suite, model)
    content = read(file)
    archived = suite in OLD and model in HISTORY
    assert content["profile"] == ("trial" if archived and model=="lab" else model)
    assert content["checkpoint_sha256"] == dict(v8=V8_HASH, lab=LAB_HASH, v9=frozen(),
                                               reference=None)[model]
    if suite != "original":
        assert fingerprints.setdefault(suite, content["benchmark_sha256"]) == content["benchmark_sha256"]
    records = {}
    for case in content["cases"]:
        row = summarize_episode(case, suite, model, sessions[file.parents[2]])
        if suite in ("rules", "transfer", "blind", "order"):
            row.update({k: case[k] for k in META})
        if model != "reference":
            first = case["trace"][0]
            r = first["routing"]
            row.update(route=r["route"], method=r.get("method", "v8"), job=r["job"],
                       options=r["alternatives"], branch=r["branch"], _bits=bytes(first["features"]))
        if suite in ("blind","order"):
            row.update(wanted=JOBS[case["job"]], opposite=JOBS[case["other"]], novel=case["novel"])
        if suite=="order":
            row.update({k:case[k] for k in ("assignment","order","binding","alternatives")})
        records[case["id"]] = row
    assert len(records)==len(content["cases"])==SIZES[suite]
    return records


def assignments(rows):
    groups = defaultdict(list)
    for key, r in rows.items():
        groups[r["pair"],r["assignment"]].append(key)
    assert len(groups)==64
    for ids in groups.values():
        batch = [rows[k] for k in ids]
        assert len(batch)==4 and {(r["truth"],r["order"]) for r in batch} == {
            (t,o) for t in (True, False) for o in ORDER}
        assert len({tuple(r["alternatives"]) for r in batch})==1
        assert len({r["rule"] for r in batch})==1
        for t in (False, True):
            a,b = (r for r in batch if r["truth"] == t)
            assert a["wanted"]==b["wanted"] and a["_initial"]==b["_initial"] and a["goal"]!=b["goal"]
        for o in ORDER:
            a,b = (r for r in batch if r["order"]==o)
            assert a["goal"]==b["goal"] and a["wanted"]==b["opposite"]
            assert a["_initial"]!=b["_initial"]
    return groups


def order_stats(rows, quads):
    runs = list(rows.values())
    text_pairs = []
    for keys in quads.values():
        for truth in (False, True):
            a,b = [rows[k] for k in keys if rows[k]["truth"]==truth]
            text_pairs.append((a,b))
    result = dict(
        n=len(quads),
        complete=sum(all(rows[k]["success"] for k in ids) for ids in quads.values()),
        passes_by_order={order:sum(r["success"] for r in runs if r["order"]==order) for order in ORDER},
        order_pairs_both=sum(a["success"] and b["success"] for a,b in text_pairs),
        group_complete=dict(Counter(rows[ids[0]]["group"] for ids in quads.values()
                                    if all(rows[k]["success"] for k in ids))),
        by_binding={key:dict(n=sum(r["binding"]==key for r in runs),
                             passed=sum(r["binding"]==key and r["success"] for r in runs))
                    for key in sorted({r["binding"] for r in runs})},
    )
    if "job" in runs[0]:
        result["same_stated_job"] = sum(a["job"] is not None and a["job"]==b["job"] for a,b in text_pairs)
        result["by_path"] = {path:dict(n=len(x), correct=sum(r["job"]==r["wanted"] for r in x),
                                       passed=sum(r["success"] for r in x))
                             for path in sorted({r["method"] for r in runs})
                             for x in [[r for r in runs if r["method"]==path]]}
    return result


def matched_units(profiles, units, rng):
    clusters = defaultdict(list)
    for key in units:
        clusters[key[0]].append(key)
    def complete(rows):
        return {unit:dict(success=all(rows[k]["success"] for k in ids),group=rows[ids[0]]["group"])
                for unit,ids in units.items()}
    return {m:paired(complete(profiles[m]),complete(profiles["v9"]),clusters,True,rng)
            for m in ("v8","lab")}


def summarize(profiles, suite, rng):
    base = profiles["v9"]
    for name, rows in profiles.items():
        assert rows.keys()==base.keys()
        for key,r in rows.items():
            for field in ("group","family","site","_fixture","_initial",*META,"wanted","opposite",
                          "assignment","order","binding","alternatives"):
                assert r.get(field)==base[key].get(field), (suite, name, key, field)
    sites, clusters, twins, families = groups(base,"blind" if suite=="order" else suite)
    quads = assignments(base) if suite=="order" else None
    summary = dict(n=len(base), sites=len(sites), clusters=len(clusters), identical_openings=len(base),
                   controls="archived" if suite in OLD else "fresh", models={})
    for m, rows in profiles.items():
        data = (rules_summary(rows, sites, twins, families) if twins
                else summarize_model(rows, sites, suite!="original"))
        if m!="reference":
            data.update(routing(rows, twins, suite in ("blind","order")))
        if quads:
            data["order"] = order_stats(rows, quads)
        summary["models"][m] = data
    summary["episodes"] = {m:paired(profiles[m],base,clusters,suite!="original",rng) for m in HISTORY}
    if twins:
        summary["matches"] = matched_units(profiles, twins, rng)
    if quads:
        primary = matched_units(profiles, quads, rng)
        holm(list(primary.values()))
        summary["all_four"] = primary
    return summary


def compare(folder, write=False):
    rng = np.random.default_rng(SEED)
    sessions = defaultdict(set)
    fingerprints, suites = {}, {}
    for name in SIZES:
        labels = [*PROFILES,"reference"] if name=="order" else PROFILES
        profiles = {m:profile(folder,name,m,sessions,fingerprints) for m in labels}
        suites[name] = summarize(profiles,name,rng)
    assert len(sessions[folder])==2327 and len(sessions[LAB])+len(sessions[PREVIOUS])==2606
    gates = dict(original=suites["original"]["episodes"]["v8"]["delta_pp"]>=-2,
                 retention=sum(suites[s]["models"]["v9"]["passed"]-suites[s]["models"]["v8"]["passed"]
                               for s in ("contrast","sealed","rules","transfer"))>=0,
                 order=all(r["wins"]>r["losses"] for r in suites["order"]["all_four"].values()))
    report = dict(suites=suites, gates=gates, sessions=len(sessions[folder]), archived_sessions=2606,
                  benchmarks=fingerprints, controls=HISTORY, checkpoint=frozen(),
                  method=dict(seed=SEED, draws=20000, primary="All four episodes per assignment on Order",
                              clusters="Resample whole layout pairs within group. Exact two-sided cluster swaps. "
                              "Holm correction over the two primary tests. All other analyses descriptive."))
    path = folder/"comparison.json"
    if write:
        with path.open("x") as f:
            f.write(json.dumps(report, sort_keys=True, indent=2)+"\n")
    else:
        assert read(path)==report
    return report
