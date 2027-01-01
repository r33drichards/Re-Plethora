"""Post-freeze matched comparisons. Historical V8 traces are pinned across trials."""
from collections import Counter, defaultdict
import json

import numpy as np

from ..v6.analyze import breakdown, holm, require, sign_flip, summarize_episode, summarize_model
from ..v7.analyze import META, rules_summary
from ..v8.analyze import SIZES as PUBLISHED
from ..v8.jobs import RESULTS as OLD
from ..v8.spatial import JOBS
from .jobs import PROFILES, V8_HASH, digest, read


DRAWS = 20_000
SEED = 91123
MATCHED = ("rules", "transfer", "blind")
SIZES = {**PUBLISHED, "blind": 96}
ARCHIVED = {
    "original": "e1adab74f41381023952dfb88f354f69287f00a9b28905991e2b5a04adaa98d7",
    "contrast": "260446fbe909990f65b81235ba3ed2183f8a9d0466ba28adf64401dfb404a16b",
    "sealed": "9daa33163249cbd4e4aab409265f0bc8ee78ecd032741706b8f0ac72ef645988",
    "rules": "755eecbfed940d23d26e5bdfc60ba83f9ad915f715d526d7d6a8cb450185bed2",
    "transfer": "0b9fb93c78c9fbce7dd3dfbf09dca8c1bbcb34ecfc84acdb5d13886a45406a4c",
}


def paired(before, after, units, stratify, rng):
    """Pair outcomes by ID. Resample whole clusters jointly, preserving domain counts."""
    outcomes = Counter((after[k]["success"], before[k]["success"]) for k in before)
    wins, losses = outcomes[True, False], outcomes[False, True]
    strata, deltas = defaultdict(list), []
    for _, ids in sorted(units.items()):
        delta = sum(after[k]["success"] - before[k]["success"] for k in ids)
        deltas.append(delta)
        group = before[ids[0]]["group"] if stratify else "all"
        strata[group].append([len(ids), delta])
    totals = np.zeros((DRAWS, 2), dtype=np.int32)
    for name in sorted(strata):
        rows = np.asarray(strata[name], dtype=np.int32)
        for start in range(0, DRAWS, 512):
            block = totals[start:start+512]
            sample = rng.integers(0, len(rows), size=(len(block), len(rows)))
            block += rows[sample].sum(axis=1)
    interval = np.percentile(100 * totals[:,1] / totals[:,0], [2.5, 97.5])
    return dict(n=len(before), wins=wins, losses=losses, both=outcomes[True, True],
                neither=outcomes[False, False], delta_pp=round(100*(wins-losses)/len(before), 4),
                ci95_pp=interval.round(4).tolist(), p_swap=sign_flip(deltas))


def profile(folder, suite, name, sessions, hashes):
    historical = name == "v8" and suite != "blind"
    path = (OLD / "v8live" if historical else folder) / suite / name / "combined.json"
    if historical:
        require(digest(path) == ARCHIVED[suite], f"Historical V8 result changed at {suite}")
    data = read(path)
    require(data["profile"] == name, str(path))
    if name != "reference":
        sha = data["checkpoint_sha256"]
        require(hashes.setdefault(name, sha) == sha and (name != "v8" or sha == V8_HASH),
                f"Different checkpoint at {path}")
    if suite != "original":
        sha = data["benchmark_sha256"]
        require(hashes.setdefault(suite, sha) == sha, f"Different benchmark at {path}")
    rows = {}
    for case in data["cases"]:
        row = summarize_episode(case, suite, name, sessions[historical])
        row.update({k: case[k] for k in META if suite in MATCHED})
        if name != "reference":
            first = case["trace"][0]
            route = first["routing"]
            row.update(route=route["route"], method=route.get("method", "v8"),
                       job=route.get("job"), branch=route.get("branch"),
                       options=route.get("alternatives", []), _bits=bytes(first["features"]))
        if suite == "blind":
            row.update(wanted=JOBS[case["job"]], opposite=JOBS[case["other"]], novel=case["novel"])
        rows[row["id"]] = row
    require(len(rows) == len(data["cases"]) == SIZES[suite], f"Wrong coverage in {path}")
    return rows


def groups(base, suite):
    sites, clusters, twins, rules = (defaultdict(list) for _ in range(4))
    for key, row in base.items():
        sites[row["site"]].append(key)
        if suite in MATCHED:
            clusters[row["pair"]].append(key)
            twins[row["pair"],row["slot"]].append(key)
            rules[row["rule"]].append(key)
    if suite != "original":
        for site, ids in sites.items():
            require(len(ids) == len({base[k]["goal"] for k in ids}) == 4 and
                    len({base[k]["_state"] for k in ids}) == 1, f"Invalid layout {site}")
    for name, ids in clusters.items():
        require(len(ids) == 8 and len({base[k]["site"] for k in ids}) == 2 and
                len({base[k]["group"] for k in ids}) == 1, f"Invalid pair {name}")
    for a,b in twins.values():
        x,y = base[a], base[b]
        require(x["truth"] != y["truth"] and x["rule"] == y["rule"] and
                (x["goal"] == y["goal"]) == (suite != "rules"), f"Bad match at {a}")
        if suite == "blind":
            require(x["wanted"] == y["opposite"] and x["opposite"] == y["wanted"] and
                    x["wanted"] != y["wanted"], f"Inconsistent jobs at {a}")
    return sites, clusters or sites, twins, rules


def routing(rows, twins, blind):
    runs = list(rows.values())
    result = dict(routes=dict(Counter(r["route"] for r in runs)), by_route=breakdown(runs, "route"),
                  by_method=breakdown(runs, "method"))
    if twins:
        result["changed_job"] = sum(rows[a]["job"] != rows[b]["job"] for a,b in twins.values())
        result["changed_branch"] = sum(rows[a]["route"] == rows[b]["route"] == "conditional"
                                       and rows[a]["branch"] != rows[b]["branch"] for a,b in twins.values())
    if blind:
        result.update(
            target_offered=sum(r["wanted"] in r["options"] for r in runs),
            both_options=sum(set(r["options"]) == {r["wanted"],r["opposite"]} for r in runs),
            correct_job=sum(r["job"] == r["wanted"] for r in runs),
            correct_job_failed=sum(r["job"] == r["wanted"] and not r["success"] for r in runs),
            both_jobs_correct=sum(all(rows[k]["job"] == rows[k]["wanted"] for k in ids)
                                  for ids in twins.values()),
            by_phrasing={k: dict(n=len(xs), passed=sum(r["success"] for r in xs))
                         for k, xs in (("novel", [r for r in runs if r["novel"]]),
                                       ("familiar", [r for r in runs if not r["novel"]]))},
        )
    return result


def summarize(profiles, suite, rng):
    base, trial = profiles["v8"], profiles["trial"]
    for model, rows in profiles.items():
        require(rows.keys() == base.keys(), f"Unpaired IDs in {suite}/{model}")
        for key in base:
            for field in ("site", "group", "family", "_fixture", *META, "wanted", "opposite", "novel"):
                require(rows[key].get(field) == base[key].get(field), f"Changed {field} at {key}")
    sites, clusters, twins, rules = groups(base, suite)
    delta = paired(base, trial, clusters, suite != "original", rng)
    summary = dict(
        n=len(base), sites=len(sites), clusters=len(clusters), historical_v8=suite != "blind",
        same_opening=sum(base[k]["_initial"] == trial[k]["_initial"] for k in base),
        route_changes=sum(base[k]["route"] != trial[k]["route"] for k in base),
        first_action_changes=sum(base[k]["first"] != trial[k]["first"] for k in base),
        path_changes=sum(base[k]["path"] != trial[k]["path"] for k in base),
        transitions=dict(Counter(f"{base[k]['route']} to {trial[k]['route']}" for k in base)),
        models={}, paired={"trial-v8": delta},
    )
    for model, rows in profiles.items():
        metrics = (rules_summary(rows, sites, twins, rules) if twins else
                   summarize_model(rows, sites, suite != "original"))
        if model == "reference":
            summary["reference"] = dict(metrics, failed_ids=sorted(k for k,r in rows.items() if not r["success"]))
        else:
            summary["models"][model] = dict(metrics, **routing(rows, twins, suite == "blind"))
    if twins:
        units = defaultdict(list)
        for key in twins:
            units[key[0]].append(key)

        def complete(rows):
            return {t: dict(group=rows[ids[0]]["group"], success=all(rows[k]["success"] for k in ids))
                    for t,ids in twins.items()}

        delta["complete"] = paired(complete(base), complete(trial), units, True, rng)
    return summary


def compare(folder, write=False):
    sessions, hashes, suites = defaultdict(set), {}, {}
    rng = np.random.default_rng(SEED)
    for name in SIZES:
        models = [*PROFILES, "reference"] if name == "blind" else PROFILES
        runs = {m: profile(folder, name, m, sessions, hashes) for m in models}
        suites[name] = summarize(runs, name, rng)
    holm([s["paired"]["trial-v8"] for s in suites.values()])
    gates = dict(
        blind_pairs_improved=suites["blind"]["paired"]["trial-v8"]["complete"]["delta_pp"] > 0,
        original_within_two_pp=suites["original"]["paired"]["trial-v8"]["delta_pp"] >= -2,
        published_holdouts_preserved=sum(suites[s]["models"]["trial"]["passed"] -
                                         suites[s]["models"]["v8"]["passed"]
                                         for s in PUBLISHED if s != "original") >= 0,
    )
    report = dict(
        sessions=len(sessions[False]), archived_v8_sessions=len(sessions[True]),
        archived_v8_sha256=ARCHIVED, sha256=hashes, suites=suites, gates=gates,
        method=dict(draws=DRAWS, seed=SEED,
            history="Published suites compare new trial episodes to pinned V8 runs from v8live. "
                    "The blind suite rotates three fresh profiles in one world.",
            comparison="Positive changes favor trial. Paired 95% percentile intervals resample whole "
                       "layouts for original, sites within domain for contrast and sealed, and paired "
                       "sites within domain for rules, transfer and blind. Complete requires both states. "
                       "These intervals exclude training and game rerun variation.",
            tests="Two-sided exact cluster swaps under exchangeability. Holm adjusts the six "
                  "task-level tests. Complete-match tests are exploratory.",
            routing="Routes and jobs refer to opening commitments. Move labels encode direction only. "
                    "A job match alone does not establish a successful episode."),
    )
    path = folder / "comparison.json"
    if write:
        with path.open("x") as stream:
            stream.write(json.dumps(report, sort_keys=True, indent=2)+"\n")
    else:
        require(read(path) == report, "Stale comparison report")
    return report
