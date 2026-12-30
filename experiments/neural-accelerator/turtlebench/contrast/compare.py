"""Audit four-goal site comparisons after the independent Minecraft ledger regrade."""

import argparse
import csv
import io
import json
import re
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations, zip_longest
from pathlib import Path
from random import Random

from ..generalization.full.jobs import PROFILES
from ..world import ACTIONS, compact

HERE = Path(__file__).resolve().parent
MODELS = ("v4", "wording", "both")
ALL = (*MODELS, "reference")
PAIRS = (("wording", "v4"), ("both", "v4"), ("both", "wording"))
DOMAINS = ("building", "green", "industry", "routes")
LABELS = {"v4": "V4", "wording": "Wording", "both": "Combined", "reference": "Witness"}
LENGTHS = ("0-2", "3-5", "6-9", "10+")
REPS, SEED = 5000, 21973


def require(test, detail):
    if not test:
        raise ValueError(detail)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def csv_text(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()


def group_by(rows, field):
    groups = defaultdict(list)
    for row in rows:
        groups[row[field]].append(row)
    return dict(sorted(groups.items()))


def load(folder):
    manifest = read(HERE / "benchmark.json")
    frozen = sha256((HERE / "benchmark.json").read_bytes()).hexdigest()
    specs = {s["id"]: s for s in manifest["cases"]}
    require(manifest["profiles"] == PROFILES, "Unexpected checkpoint paths")
    require(len(specs) == len(manifest["cases"]) == 480, "Expected 480 unique cases")
    prompts = {re.sub("[^a-z0-9]", "", s["fixture"]["goal"].lower()) for s in specs.values()}
    require(len(prompts) == 480 and "" not in prompts, "Repeated or blank instruction")
    records, hashes, sessions = {}, {}, set()
    for name in ALL:
        data = read(folder / name / "combined.json")
        require(data["profile"] == name and data["actions"] == ACTIONS, f"Protocol mismatch on {name}")
        require(data["benchmark_sha256"] == frozen, f"Benchmark changed for {name}")
        expected = sha256((HERE.parent / PROFILES[name]).read_bytes()).hexdigest() if name in MODELS else None
        require(data["checkpoint_sha256"] == expected, f"Wrong checkpoint for {name}")
        hashes[name] = expected
        rows = {r["id"]: r for r in data["cases"]}
        require(rows.keys() == specs.keys() and len(data["cases"]) == len(specs), f"Incomplete {name} run")
        for key, r in rows.items():
            source = specs[key]
            location = f"{name}/{key}"
            session = r["archive"], r["session"]
            require(session not in sessions, f"Session reused at {location}")
            sessions.add(session)
            for field in ("site", "group", "family", "fixture"):
                require(r[field] == source[field], f"Unmatched {field} at {location}")
            trace = r["trace"]
            actions = tuple(e["action"] for e in trace)
            require(
                trace and len(trace) == r["decisions"] and sum(a != "stop" for a in actions) == r["calls"],
                f"Bad counts at {location}",
            )
            require(r["success"] is (not r["errors"]), f"Inconsistent verdict at {location}")
            require(
                all(e["request"] == source["fixture"]["goal"] and e["action"] in ACTIONS for e in trace),
                f"Wrong goal or action at {location}",
            )
            if name == "reference":
                require(
                    list(actions) == source["plan"][: len(actions)]
                    and (not r["success"] or len(actions) == len(source["plan"])),
                    f"Witness changed at {location}",
                )
            else:
                bits = trace[0]["features"]
                require(len(bits) == 197 and set(bits) <= {0, 1}, f"Bad input vector at {location}")
            r["actions"] = actions
        records[name] = rows
    return specs, records, hashes


def observation(obs):
    # Multiple item entities can be returned in a different order.
    return {**obs, "entities": sorted(obs["entities"], key=compact)}


def paired_case(spec, records):
    key = spec["id"]
    row = {k: spec[k] for k in ("id", "site", "group", "family")}
    row["goal"] = spec["fixture"]["goal"]
    row["witness_first"] = spec["plan"][0]
    # Use planned length even if the executor or witness stops early.
    calls = sum(a != "stop" for a in spec["plan"])
    row["planned_calls"] = calls
    row["length_band"] = LENGTHS[sum(calls >= cutoff for cutoff in (3, 6, 10))]
    paths = {}
    for name in ALL:
        trial = records[name][key]
        path = paths[name] = trial["actions"]
        for field in ("archive", "session", "success", "calls", "decisions"):
            row[f"{name}_{field}"] = trial[field]
        row[f"{name}_errors"] = " | ".join(trial["errors"])
        row[f"{name}_first"] = path[0]
        row[f"{name}_path"] = " ".join(path)
        if name in MODELS:
            row[f"{name}_same_first_as_witness"] = path[0] == row["witness_first"]
            row[f"{name}_same_path_as_witness"] = list(path) == spec["plan"]
    outcomes = {
        (True, True): "both_pass",
        (True, False): "gain",
        (False, True): "loss",
        (False, False): "both_fail",
    }
    for a, b in PAIRS:
        pair = f"{a}_vs_{b}"
        row[pair] = outcomes[row[f"{a}_success"], row[f"{b}_success"]]
        row[pair + "_first_difference"] = next(
            (j for j, (x, y) in enumerate(zip_longest(paths[a], paths[b]), 1) if x != y), None
        )
    return row


def describe_site(rows, specs, records):
    site = rows[0]["site"]
    require(len(rows) == 4 and len({r["group"] for r in rows}) == 1, f"Unbalanced site {site}")
    keys = [r["id"] for r in rows]
    hardware = {
        compact({k: v for k, v in specs[key]["fixture"].items() if k not in ("goal", "budget")}) for key in keys
    }
    require(
        len(hardware) == 1 and len({compact(specs[k]["target"]) for k in keys}) == 4,
        f"Unmatched hardware or repeated objective at {site}",
    )
    frames = {(name, k): records[name][k]["trace"][0] for k in keys for name in ALL}
    raw = {compact(e["obs"]) for e in frames.values()}
    normalized = {compact(observation(e["obs"])) for e in frames.values()}
    vectors = {bytes(int(x) for x in e["features"]) for (name, _), e in frames.items() if name in MODELS}
    match = len(normalized) == len(vectors) == 1
    out = dict(
        site=site,
        group=rows[0]["group"],
        ids=" ".join(keys),
        matched=match,
        initial_observations=len(raw),
        canonical_observations=len(normalized),
        initial_vectors=len(vectors),
        entity_order_only=len(raw) > 1 and len(normalized) == 1,
    )
    for r in rows:
        r["site_matched"] = match
    for name in ALL:
        paths = [r[f"{name}_path"] for r in rows]
        out[name + "_passed"] = sum(r[name + "_success"] for r in rows)
        out[name + "_unique_first"] = len({r[f"{name}_first"] for r in rows})
        out[name + "_unique_paths"] = len(set(paths))
        out[name + "_identical_pairs"] = sum(a == b for a, b in combinations(paths, 2))
    return out, vectors


def pct(n, d):
    return round(100 * n / d, 4) if d else None


def totals(rows):
    """Pass counts always use the independent Minecraft verdict."""
    result = {"cases": len(rows)}
    for name in ALL:
        n = sum(r[f"{name}_success"] for r in rows)
        metrics = dict(
            passed=n,
            pct=pct(n, len(rows)),
            calls=sum(r[f"{name}_calls"] for r in rows),
            decisions=sum(r[f"{name}_decisions"] for r in rows),
            first_actions=dict(Counter(r[f"{name}_first"] for r in rows)),
        )
        if name in MODELS:
            metrics.update(
                same_first_as_witness=sum(r[name + "_same_first_as_witness"] for r in rows),
                same_path_as_witness=sum(r[name + "_same_path_as_witness"] for r in rows),
                passed_other_path=sum(
                    r[name + "_success"] and not r[name + "_same_path_as_witness"] for r in rows
                ),
            )
        result[name] = metrics
    for a, b in PAIRS:
        pair = f"{a}_vs_{b}"
        counts = Counter(r[pair] for r in rows)
        net = counts["gain"] - counts["loss"]
        require(net == result[a]["passed"] - result[b]["passed"], "Paired margins differ")
        changed = sum(r[pair + "_first_difference"] is not None for r in rows)
        result[pair] = {k: counts[k] for k in ("gain", "loss", "both_pass", "both_fail")}
        result[pair].update(
            net=net,
            delta_pp=pct(net, len(rows)),
            paths_same=len(rows) - changed,
            paths_changed=changed,
            first_changed=sum(r[pair + "_first_difference"] == 1 for r in rows),
        )
    return result


def four_goal_summary(sites):
    result = {"sites": len(sites)}
    for name in ALL:
        counts = {}
        for field, lo in (("passed", 0), ("unique_first", 1), ("unique_paths", 1)):
            h = Counter(s[name + "_" + field] for s in sites)
            counts[field] = {str(i): h[i] for i in range(lo, 5)}
        counts["identical_goal_pairs"] = sum(s[name + "_identical_pairs"] for s in sites)
        result[name] = counts
    return result


def bootstrap(rows):
    """Resample sites within each domain, keeping all arms and eligible goals together."""
    if not rows:
        return {}
    rng = Random(SEED)
    domains = []
    for group in group_by(rows, "group").values():
        sites = []
        for members in group_by(group, "site").values():
            sites.append(tuple(sum(r[name + "_success"] for r in members) / len(members) for name in MODELS))
        domains.append(sites)
    distributions = [[] for _ in PAIRS]
    n = sum(map(len, domains))
    # The point estimate gives one vote to each represented site, even in
    # the witness-passed subset where some sites may have fewer than four goals.
    means = [sum(v[i] for domain in domains for v in domain) / n for i in range(3)]
    for _ in range(REPS):
        draws = [s for domain in domains for s in rng.choices(domain, k=len(domain))]
        v, w, b = (sum(x[i] for x in draws) for i in range(3))
        for dist, delta in zip(distributions, (w - v, b - v, b - w), strict=True):
            dist.append(100 * delta / n)
    out = {
        "sites": n,
        "site_mean_pct": {name: round(100 * m, 4) for name, m in zip(MODELS, means, strict=True)},
    }
    for (a, b), dist in zip(PAIRS, distributions, strict=True):
        dist.sort()
        out[f"{a}_vs_{b}"] = dict(
            delta_pp=round(100 * (means[MODELS.index(a)] - means[MODELS.index(b)]), 4),
            interval_pp=[round(dist[int(q * (REPS - 1))], 4) for q in (0.025, 0.975)],
        )
    return out


def by_length(rows):
    return {k: totals([r for r in rows if r["length_band"] == k]) for k in LENGTHS}


def panel(rows, sites):
    return dict(
        all=totals(rows),
        by_group={k: totals([r for r in rows if r["group"] == k]) for k in DOMAINS},
        by_length=by_length(rows),
        by_group_and_length={k: by_length([r for r in rows if r["group"] == k]) for k in DOMAINS},
        by_family={k: totals(g) for k, g in group_by(rows, "family").items()},
        four_goals=four_goal_summary(sites),
        paired_site_bootstrap=bootstrap(rows),
        changed_cases={
            f"{a}_vs_{b}": {
                outcome: [r["id"] for r in rows if r[f"{a}_vs_{b}"] == outcome] for outcome in ("gain", "loss")
            }
            for a, b in PAIRS
        },
    )


def analyze(specs, records, hashes):
    rows = [paired_case(spec, records) for spec in specs.values()]
    sites, all_vectors = [], set()
    for group in group_by(rows, "site").values():
        info, vectors = describe_site(group, specs, records)
        sites.append(info)
        all_vectors.update(vectors)
    require(Counter(s["group"] for s in sites) == {d: 30 for d in DOMAINS}, "Wrong domain sizes")
    eligible = [r for r in rows if r["reference_success"]]
    complete = [s for s in sites if s["reference_passed"] == 4]
    raw = panel(rows, sites)
    validated = panel(eligible, complete) if len(eligible) != len(rows) else raw
    comparison = dict(
        benchmark_sha256=sha256((HERE / "benchmark.json").read_bytes()).hexdigest(),
        checkpoint_sha256=hashes,
        total_sessions=len(rows) * len(ALL),
        bootstrap=dict(seed=SEED, draws=REPS, unit="physical site", strata="domain"),
        starts=dict(
            sites=len(sites),
            matched=sum(s["matched"] for s in sites),
            observed_feature_vectors=len(all_vectors),
            entity_order_only=[s["site"] for s in sites if s["entity_order_only"]],
            mismatches=[s["site"] for s in sites if not s["matched"]],
        ),
        reference_failures=[r["id"] for r in rows if not r["reference_success"]],
        raw=raw,
        reference_validated=validated,
    )
    return rows, sites, comparison


def markdown(data):
    raw, valid = data["raw"], data["reference_validated"]
    starts = data["starts"]
    lines = [
        "# Four instructions per Minecraft site",
        "",
        f"Harbor scored {data['total_sessions']:,} live sessions. The scripted witness passed "
        f"{valid['all']['cases']}/{raw['all']['cases']} instructions. Each model used its own turtle. "
        "Only the game verifier determines success. A model can pass with a different action sequence.",
        "",
        f"At {starts['matched']}/{starts['sites']} sites the 16 initial observations agreed after sorting "
        "loose items, and all 12 initial model feature vectors agreed. The witness emits no neural features. "
        f"Entity order alone varied at {len(starts['entity_order_only'])} sites. "
        f"The game produced {starts['observed_feature_vectors']} distinct 197-value starting vectors.",
        "",
    ]
    if starts["mismatches"]:
        lines += [
            "**Warning.** Initial observations or features differed on these sites. The reports retain "
            "these cases and flag the sites for review. " + ", ".join(starts["mismatches"]),
            "",
        ]
    if data["reference_failures"]:
        lines += [
            "The witness-passed subset excludes these failed witness attempts. Such a failure does "
            "not establish that the task is impossible. " + ", ".join(data["reference_failures"]),
            "",
        ]
    lines += [
        "## Whole tasks passed",
        "",
        "| Cases | Count | V4 | Wording | Combined | Witness |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    names = dict(building="Construction", green="Forestry and farming", industry="Mining and fuel",
                 routes="Navigation and logistics")
    groups = [("All", raw["all"])] + [(names[k], v) for k, v in raw["by_group"].items()]
    panels = [("All", raw)]
    if data["reference_failures"]:
        groups.append(("Witness passed", valid["all"]))
        if valid["all"]["cases"]:
            panels.append(("Witness passed", valid))
    for label, group in groups:
        cells = " | ".join(str(group[m]["passed"]) for m in ALL)
        lines.append(f"| {label} | {group['cases']} | {cells} |")
    if data["reference_failures"]:
        for label, g in valid["by_group"].items():
            cells = " | ".join(str(g[m]["passed"]) for m in ALL)
            lines.append(f"| Witness passed, {names[label]} | {g['cases']} | {cells} |")
    lines += [
        "",
        "## Planned turtle calls",
        "",
        "Count actions before stop in the frozen witness, including turns and slot changes. "
        "A shorter model attempt stays in its original band. Length alone cannot establish difficulty.",
        "",
        "| Calls | Set | Cases | V4 | Wording | Combined |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for key in LENGTHS:
        for label, cohort in panels:
            g = cohort["by_length"][key]
            cells = " | ".join(str(g[m]["passed"]) for m in MODELS)
            lines.append(f"| {key} | {label} | {g['cases']} | {cells} |")
    lines += [
        "",
        "## Matched differences",
        "",
        "Gains and losses compare the first model with the second on the same instruction. "
        "Equal paths include every action through termination. Percentage point differences give "
        "each site equal weight, averaging the eligible goals within it.",
        "",
        "| Cases | Comparison | Gains | Losses | Equal paths | Changed paths | Difference (pp) | 95% range (pp) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for label, cohort in panels:
        for a, b in PAIRS:
            key = f"{a}_vs_{b}"
            scores = cohort["all"][key]
            stats = cohort["paired_site_bootstrap"][key]
            low, high = stats["interval_pp"]
            lines.append(
                f"| {label} | {LABELS[a]} vs {LABELS[b]} | {scores['gain']} | {scores['loss']} | "
                f"{scores['paths_same']} | {scores['paths_changed']} | {stats['delta_pp']:+.2f} | "
                f"{low:+.2f} to {high:+.2f} |"
            )
    lines += [
        "",
        f"Ranges are percentile intervals from {REPS:,} paired bootstrap samples within the four domains. "
        "Each draw keeps all eligible instructions and models at a sampled site together. "
        "These ranges describe sensitivity to the sites tested. They exclude retraining variation.",
        "",
        "## Four-goal sites",
        "",
        "The first five columns count sites by number of successful goals. The final columns count "
        "sites on which all four instructions led to one first action or one complete action sequence. "
        "Different goals can legitimately begin with the same action.",
        "",
        "| Model | 0 | 1 | 2 | 3 | 4 | Same first action | Same path |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for m in ALL:
        info = raw["four_goals"][m]
        hist = " | ".join(str(info["passed"][str(i)]) for i in range(5))
        lines.append(f"| {LABELS[m]} | {hist} | {info['unique_first']['1']} | {info['unique_paths']['1']} |")
    lines += [
        "",
        "The next table counts sites by how many distinct action sequences each controller chose in "
        "response to the four instructions. Each site contributes to one column per controller.",
        "",
        "| Model | 1 path | 2 paths | 3 paths | 4 paths |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for m in ALL:
        hist = " | ".join(str(raw["four_goals"][m]["unique_paths"][str(i)]) for i in range(1, 5))
        lines.append(f"| {LABELS[m]} | {hist} |")
    lines += [
        "",
        "## First actions and alternative routes",
        "",
        "Matches are against the planned witness. The paired CSV records the actual first action of "
        "each run. The first difference uses one-based action indices. A blank difference means agreement.",
        "",
        "| Model | Same first action | Same planned path | Passed another way | Turtle calls |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for m in MODELS:
        scores = raw["all"][m]
        lines.append(
            f"| {LABELS[m]} | {scores['same_first_as_witness']} | {scores['same_path_as_witness']} | "
            f"{scores['passed_other_path']} | {scores['calls']} |"
        )
    lines += [
        "",
        "[Paired outcomes and calls](paired.csv) · [Site diagnostics](sites.csv) · "
        "[All counts, domain contrasts and changed cases](comparison.json)",
        "",
    ]
    return "\n".join(lines)


def compare(folder):
    rows, sites, summary = analyze(*load(folder))
    return {
        "paired.csv": csv_text(rows),
        "sites.csv": csv_text(sites),
        "comparison.json": json.dumps(summary, indent=2, sort_keys=True) + "\n",
        "summary.md": markdown(summary),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="contrast480")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]+", args.run):
        parser.error("Expected a run ID")
    folder = HERE / "results" / args.run
    files = compare(folder)
    for filename, text in files.items():
        dest = folder / filename
        if args.check:
            require(dest.read_text(encoding="utf-8") == text, f"Different {filename}")
        else:
            dest.write_text(text, encoding="utf-8")
    print(files["summary.md"])
