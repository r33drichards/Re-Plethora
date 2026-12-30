"""Pair V5's Minecraft trials with the three archived policies on both benchmarks."""

import argparse
import json
import re
from collections import Counter
from itertools import combinations, zip_longest
from random import Random

from ..contrast import sensitivity
from ..contrast.compare import (
    DOMAINS, LABELS, MODELS, REPS, SEED, csv_text, group_by, observation, pct, require,
)
from ..generalization.full.jobs import PROFILES
from ..mc_harbor.v4 import BENCH, digest, read
from ..world import ACTIONS, compact
from .jobs import BENCHMARK, PROFILES as NEW, RESULTS, datasets

ALL = (*MODELS, "v5")
NAMES = dict(LABELS, v5="V5")
ARCHIVES = {
    "original": BENCH / "generalization/full/results/full319",
    "contrast": BENCH / "contrast/results/contrast480",
}
DOMAINS_TEXT = {
    "building": "Construction", "industry": "Mining and fuel",
    "green": "Forestry and farming", "routes": "Navigation and logistics",
}
OUTCOMES = {(True, True): "both_pass", (True, False): "gain", (False, True): "loss", (False, False): "both_fail"}


def load_profile(path, name, specs, checkpoint, sessions):
    """The turn-only control is a separate top-level field in older files."""
    data = read(path)
    require(data["profile"] == name and data["actions"] == ACTIONS, f"Protocol mismatch in {path}")
    require(data["checkpoint_sha256"] == checkpoint, f"Wrong checkpoint in {path}")
    require([r["id"] for r in data["cases"]] == list(specs), f"Changed case list or order in {path}")
    if "site" in next(iter(specs.values())):
        require(data["benchmark_sha256"] == digest(BENCHMARK), f"Wrong benchmark in {path}")
    episodes = {}
    for r in data["cases"]:
        key = r["id"]
        spec = specs[key]
        location = f"{name}/{key}"
        identity = r["archive"], r["session"]
        require(identity not in sessions, f"Session reused at {location}")
        sessions.add(identity)
        for k in ("fixture", "group", "family", "site"):
            require(r.get(k) == spec.get(k), f"Different {k} at {location}")
        trace = r["trace"]
        require(trace and len(trace) == r["decisions"], f"Decision count at {location}")
        require(sum(e["action"] != "stop" for e in trace) == r["calls"], f"Call count at {location}")
        require(r["success"] is (not r["errors"]), f"Inconsistent verdict at {location}")
        for event in trace:
            require(event["request"] == spec["fixture"]["goal"] and event["action"] in ACTIONS,
                    f"Wrong request or action at {location}")
            require(len(event["features"]) == 197 and set(event["features"]) <= {0, 1},
                    f"Bad model input at {location}")
        episodes[key] = r
    metrics = data["metrics"].get("all", data["metrics"])
    require(metrics["cases"] == len(specs), f"Wrong total in {path}")
    for k, field in (("passed", "success"), ("decisions", "decisions"), ("calls", "calls")):
        require(sum(r[field] for r in episodes.values()) == metrics[k], f"{k} differs from {path}")
    return episodes


def check_frames(frames):
    """Return differing input fields. Never sort or reconstruct actual model features."""
    raw = [e["obs"] for e in frames]
    normalized = [observation(obs) for obs in raw]
    keys = set().union(*normalized)
    differs = sorted(k for k in keys if any(k not in obs or obs[k] != normalized[0].get(k) for obs in normalized))
    if any(e["features"] != frames[0]["features"] for e in frames):
        differs.append("features")
    order_only = not differs and any(obs != raw[0] for obs in raw)
    return differs, order_only


def first_failure(ep):
    return next((e["action"] for e in ep["trace"] if not e["ok"]), "")


def paired_row(spec, runs):
    frames = {m: r["trace"][0] for m, r in runs.items()}
    differences, reordered = check_frames(list(frames.values()))
    row = dict(id=spec["id"], site=spec.get("site", ""), group=spec["group"], family=spec["family"],
               goal=spec["fixture"]["goal"], matched=not differences,
               input_differences=" ".join(differences), entity_order_only=reordered)
    for m, ep in runs.items():
        for field in ("archive", "session", "success", "calls", "decisions"):
            row[f"{m}_{field}"] = ep[field]
        row[f"{m}_errors"] = " | ".join(ep["errors"])
        row[f"{m}_first"] = frames[m]["action"]
        row[f"{m}_path"] = " ".join(e["action"] for e in ep["trace"])
        row[f"{m}_failed_command"] = first_failure(ep)
        row[f"{m}_opening_failed"] = not frames[m]["ok"]
    for m in MODELS:
        pair = "v5_vs_" + m
        row[pair] = OUTCOMES[row["v5_success"], row[m + "_success"]]
        row[pair + "_input_differences"] = " ".join(check_frames([frames["v5"], frames[m]])[0])
        v5, old = row["v5_path"].split(), row[m + "_path"].split()
        row[pair + "_first_difference"] = next(
            (i for i, (x, y) in enumerate(zip_longest(v5, old), 1) if x != y), None)
    return row


def totals(rows):
    result = {"cases": len(rows)}
    for m in ALL:
        passed = sum(r[m + "_success"] for r in rows)
        result[m] = dict(
            passed=passed, pct=pct(passed, len(rows)),
            decisions=sum(r[m + "_decisions"] for r in rows), calls=sum(r[m + "_calls"] for r in rows),
            command_failed=sum(bool(r[m + "_failed_command"]) for r in rows),
            failed_opening_refuel=sum(r[m + "_opening_failed"] and r[m + "_first"] == "refuel" for r in rows),
        )
    for m in MODELS:
        pair = "v5_vs_" + m
        counts = Counter(r[pair] for r in rows)
        net = counts["gain"] - counts["loss"]
        require(net == result["v5"]["passed"] - result[m]["passed"], f"Pairing error for {pair}")
        result[pair] = {k: counts[k] for k in OUTCOMES.values()}
        result[pair].update(
            net=net, delta_pp=pct(net, len(rows)),
            first_changed=sum(r[pair + "_first_difference"] == 1 for r in rows),
            paths_changed=sum(r[pair + "_first_difference"] is not None for r in rows),
        )
    return result


def wording_twins(rows, specs, episodes):
    """Pair original requests and rewrites with the same world, budget and target."""
    def signature(row):
        spec = specs[row["id"]]
        setup = {k: v for k, v in spec["fixture"].items() if k != "goal"}
        return compact([setup, spec["family"], spec["target"], bool(spec.get("flexible"))])

    regular = {signature(r): r for r in rows if r["group"] == "regular"}
    rewritten = {signature(r): r for r in rows if r["group"] == "blind"}
    expected = Counter(r["group"] for r in rows)
    require(regular and expected["regular"] == expected["blind"] == len(regular)
            and regular.keys() == rewritten.keys(), "Different rewrite fixtures")
    pairs = [(r, rewritten[key]) for key, r in regular.items() if r["v4_training_instruction"]]
    result = dict(pairs=len(pairs), mismatches={}, models={})
    for a, b in pairs:
        require(not b["v4_training_instruction"] and a["goal"] != b["goal"], "Familiar rewrite")
        frames = [episodes[m][r["id"]]["trace"][0] for r in (a, b) for m in ALL]
        differences, _ = check_frames(frames)
        if differences:
            result["mismatches"][a["id"]] = differences
        a["wording_twin"] = b["id"]
        b["wording_twin"] = a["id"]
    for m in ALL:
        result["models"][m] = dict(
            familiar=sum(a[m + "_success"] for a, _ in pairs),
            rewritten=sum(b[m + "_success"] for _, b in pairs),
            changed_first=sum(a[m + "_first"] != b[m + "_first"] for a, b in pairs),
            changed_path=sum(a[m + "_path"] != b[m + "_path"] for a, b in pairs),
        )
    return result


def diagnostics(episodes):
    # Keep the failure taxonomy identical to the earlier four-goal report.
    stats = sensitivity.breakdown(episodes, 0)
    errors = Counter()
    first = Counter()
    failed_refuel = []
    for key, ep in episodes.items():
        opening = ep["trace"][0]
        first[opening["action"]] += 1
        if opening["action"] == "refuel" and not opening["ok"]:
            failed_refuel.append(key)
        errors.update({re.sub(r" at [0-9]+$", "", issue) for issue in ep["errors"]})
    return dict(
        outcomes=stats["outcomes"], failed_commands=stats["failed_commands"],
        failed_first_calls=stats["failed_first_calls"], first_actions=dict(first),
        failed_opening_refuel=sensitivity.counted(failed_refuel), verifier_issues=dict(errors),
    )


def site_data(rows, episodes):
    """All four goals and all four policies should see one physical start per site."""
    sites = []
    for key, members in group_by(rows, "site").items():
        frames = [episodes[m][r["id"]]["trace"][0] for r in members for m in ALL]
        differs, reordered = check_frames(frames)
        site = dict(site=key, group=members[0]["group"], matched=not differs,
                    differences=differs, entity_order_only=reordered)
        for r in members:
            r["site_matched"] = site["matched"]
        for m in ALL:
            site[m + "_passed"] = sum(r[m + "_success"] for r in members)
            for field in ("first", "path"):
                site[f"{m}_unique_{field}"] = len({r[f"{m}_{field}"] for r in members})
        sites.append(site)
    return sites


def responses(rows, sites):
    """Separate variation across instructions from variation between checkpoints."""
    result = dict(sites=len(sites))
    for m in ALL:
        item = result[m] = {}
        for field in ("passed", "unique_first", "unique_path"):
            hist = Counter(site[f"{m}_{field}"] for site in sites)
            item[field] = {str(i): hist[i] for i in range(0 if field == "passed" else 1, 5)}
    # Six unordered pairs per site. Do not interpret changed behavior as success.
    pairs = [pair for group in group_by(rows, "site").values() for pair in combinations(group, 2)]
    require(len(pairs) == 6 * len(sites), "Incomplete matched goal pairs")
    result["goal_pairs"] = len(pairs)
    for base in MODELS:
        compare = result["v5_vs_" + base] = {}
        for field in ("first", "path"):
            transitions = Counter(
                (a[f"{base}_{field}"] == b[f"{base}_{field}"], a[f"v5_{field}"] == b[f"v5_{field}"])
                for a, b in pairs
            )
            compare[field] = dict(
                both_same=transitions[True, True], both_different=transitions[False, False],
                v5_separates=transitions[True, False], v5_collapses=transitions[False, True],
            )
    return result


def bootstrap(sites, draws=REPS, seed=SEED):
    """Paired differences in pass rate, resampling sites within each domain."""
    strata = [
        [tuple(s["v5_passed"] - s[m + "_passed"] for m in MODELS) for s in group]
        for group in group_by(sites, "group").values()
    ]
    rng = Random(seed)
    samples = {m: [] for m in MODELS}
    n = len(sites) * 4
    for _ in range(draws):
        draw = [d for group in strata for d in rng.choices(group, k=len(group))]
        for m, changes in zip(MODELS, zip(*draw), strict=True):
            samples[m].append(pct(sum(changes), n))
    result = dict(seed=seed, draws=draws, unit="site", strata="domain", sites=len(sites))
    for m, dist in samples.items():
        dist.sort()
        delta = sum(s["v5_passed"] - s[m + "_passed"] for s in sites)
        result["v5_vs_" + m] = dict(
            delta_pp=pct(delta, n), interval_pp=[dist[int(q * (draws - 1))] for q in (0.025, 0.975)])
    return result


def analyze_suite(folder, suite, cases, hashes, v5_sessions):
    specs = {r["id"]: r for r in cases}
    paths = {m: ARCHIVES[suite] / m / "combined.json" for m in MODELS}
    paths["v5"] = folder / suite / "combined.json"
    old_sessions = set()
    episodes = {
        m: load_profile(path, m, specs, hashes[m], v5_sessions if m == "v5" else old_sessions)
        for m, path in paths.items()
    }
    rows = [paired_row(spec, {m: episodes[m][key] for m in ALL}) for key, spec in specs.items()]
    matched = [r for r in rows if r["matched"]]
    starts = dict(
        matched=len(matched),
        mismatches={r["id"]: r["input_differences"].split() for r in rows if not r["matched"]},
        entity_order_only=[r["id"] for r in rows if r["entity_order_only"]],
    )
    stats = dict(
        source_sha256={m: digest(path) for m, path in paths.items()},
        starts=starts, all=totals(rows),
        by_group={key: totals(group) for key, group in group_by(rows, "group").items()},
        by_family={key: totals(group) for key, group in group_by(rows, "family").items()},
        changed_cases={
            "v5_vs_" + base: {
                outcome: [r["id"] for r in rows if r["v5_vs_" + base] == outcome] for outcome in ("gain", "loss")
            } for base in MODELS
        },
        diagnostics={m: diagnostics(episodes[m]) for m in ALL},
    )
    if len(matched) != len(rows):
        stats["matched_only"] = totals(matched)
    if suite == "original":
        # A retrospective retention breakdown. Exact string overlap makes no
        # claim about whether a physical layout appeared in training.
        replay = BENCH / "training_data/v4.jsonl"
        manifest = read(BENCH / "v5/data/manifest.json")
        require(digest(replay) == manifest["replay_sha256"], "V4 replay data changed")
        with replay.open(encoding="utf-8") as source:
            seen = {g for line in source for g in json.loads(line)["goals"]}
        for row in rows:
            row["v4_training_instruction"] = row["goal"] in seen
            row["wording_twin"] = ""
        stats["wording_twins"] = wording_twins(rows, specs, episodes)
        stats["by_v4_instruction"] = {
            ("seen" if key else "other"): dict(
                distinct_instructions=len({r["goal"] for r in group}), **totals(group))
            for key, group in group_by(rows, "v4_training_instruction").items()
        }
        # Recover every verdict from its original snapshot and command receipts.
        for m, runs in episodes.items():
            root = folder if m == "v5" else ARCHIVES[suite]
            for key, ep in runs.items():
                verdict = sensitivity.verify_case(specs[key], m, ep, sensitivity.ledger(root, ep))
                require(all(ep[k] == v for k, v in verdict.items()), f"Ledger mismatch at {m}/{key}")
        return rows, stats

    grouped = group_by(cases, "site")
    for name, members in grouped.items():
        hardware = {
            compact({k: v for k, v in r["fixture"].items() if k not in ("budget", "goal")}) for r in members
        }
        require(len(members) == 4 and len(hardware) == 1 and len({r["group"] for r in members}) == 1,
                f"Inconsistent site {name}")
    sites = site_data(rows, episodes)
    require(Counter(s["group"] for s in sites) == {d: 30 for d in DOMAINS}, "Unexpected domain sizes")
    starts.update(
        matched_sites=sum(s["matched"] for s in sites),
        site_mismatches={s["site"]: s["differences"] for s in sites if not s["matched"]},
        site_entity_order_only=[s["site"] for s in sites if s["entity_order_only"]],
    )
    stats["sites"] = sites
    stats["four_goals"] = responses(rows, sites)
    stats["bootstrap"] = bootstrap(sites)
    if starts["site_mismatches"]:
        stats["matched_site_responses"] = responses(
            [r for r in rows if r["site_matched"]], [s for s in sites if s["matched"]])
    # Regrade actual ledger traces under the original and each sister contract.
    stats["sensitivity"] = {}
    for m, runs in episodes.items():
        root = folder if m == "v5" else ARCHIVES[suite]
        audit = stats["sensitivity"][m] = sensitivity.audit_profile(root, m, runs, specs, grouped)
        require(audit["passed"] == stats["all"][m]["passed"], f"Regrade mismatch for {m}")
        for r in rows:
            r[m + "_other_goals"] = " ".join(audit["sibling_matches"]["targets"].get(r["id"], []))
    return rows, stats


def markdown(report):
    lines = [
        "# V5 on the two Minecraft benchmarks",
        "",
        "V5 ran on 799 cases. The archived V4, wording and combined runs used the same instructions "
        "and Minecraft fixtures. The turn-only control is excluded. Counts use the full Harbor verdict, "
        "including command receipts and final state. An alternative action sequence can pass.",
        "",
        "| Suite | Cases | V4 | Wording | Combined | V5 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    names = {"original": "Original", "contrast": "Four goals per site"}
    contrast = report["contrast"]
    for suite, title in names.items():
        row = report[suite]["all"]
        cells = " | ".join(f"{row[m]['passed']} ({row[m]['pct']:.1f}%)" for m in ALL)
        lines.append(f"| {title} | {row['cases']} | {cells} |")
    lines.append("")
    for suite, title in names.items():
        d = report[suite]
        starts = d["starts"]
        lines.append(
            f"**{title}** had {starts['matched']}/{d['all']['cases']} matched first observations and "
            f"197-value model inputs across the four policies. Loose item order alone varied in "
            f"{len(starts['entity_order_only'])} cases."
        )
        if starts["mismatches"]:
            lines.append("**Warning.** Full results retain mismatched cases. Matched-only totals are in "
                         "the JSON report. Affected IDs include " + ", ".join(list(starts["mismatches"])[:10]) + ".")
        lines.append("")
    lines += [
        "## Gains and losses",
        "",
        "A gain is a V5 pass where the other policy failed. A loss is the reverse. Changed paths "
        "count any difference in the complete action sequence. Differences are in percentage points.",
        "",
        "| Suite | V5 against | Gains | Losses | Net | Changed paths | Difference | 95% range |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for suite, title in names.items():
        for m in MODELS:
            pair = "v5_vs_" + m
            d = report[suite]["all"][pair]
            interval = "—"
            if suite == "contrast":
                lo, hi = contrast["bootstrap"][pair]["interval_pp"]
                interval = f"{lo:+.2f} to {hi:+.2f}"
            lines.append(
                f"| {title} | {NAMES[m]} | {d['gain']} | {d['loss']} | {d['net']:+} | {d['paths_changed']} "
                f"| {d['delta_pp']:+.2f} | {interval} |"
            )
    lines += [
        "",
        f"The ranges use {REPS:,} paired bootstrap draws. Each draw resamples physical sites within "
        "each domain and keeps each site's four goals and four policies together. The ranges describe "
        "sensitivity to site selection and exclude retraining variation. The original suite lacks "
        "this four-goal design.",
        "",
        "## Complete tasks by group",
        "",
        "| Suite | Group | Cases | V4 | Wording | Combined | V5 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for suite, title in names.items():
        for name, group in report[suite]["by_group"].items():
            cells = " | ".join(str(group[m]["passed"]) for m in ALL)
            lines.append(f"| {title} | {DOMAINS_TEXT.get(name, name.title())} | {group['cases']} | {cells} |")
    lines += [
        "",
        "### Original cases by V4 instruction overlap",
        "",
        "This retrospective split uses exact text matches against V4 replay. A match says nothing "
        "about the layout. Other requests can also differ in difficulty and task type.",
        "",
        "| Instruction in V4 replay | Distinct texts | Cases | V4 | Wording | Combined | V5 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, label in (("seen", "Yes"), ("other", "No")):
        group = report["original"]["by_v4_instruction"][key]
        cells = " | ".join(str(group[m]["passed"]) for m in ALL)
        lines.append(f"| {label} | {group['distinct_instructions']} | {group['cases']} | {cells} |")
    twin = report["original"]["wording_twins"]
    lines += [
        "",
        f"The {twin['pairs']} pairs below use the same fixture, budget and target. One request has "
        "the exact V4 training text and one uses a new phrasing. Both runs start fresh. "
        f"Initial observations differed across policies or wordings in {len(twin['mismatches'])} pairs. "
        "The original CSV links these pairs in the wording_twin column.",
        "",
        "| Model | Familiar passed | Rewrite passed | Different first action | Different path |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for m, counts in twin["models"].items():
        lines.append(f"| {NAMES[m]} | {counts['familiar']} | {counts['rewritten']} | "
                     f"{counts['changed_first']} | {counts['changed_path']} |")
    lines += [
        "",
        "## Where attempts ended",
        "",
        "Each failure appears once. A failed turtle command takes precedence over missing stop. "
        "Opening refuel failures are a subset of failed commands. Wrong stops followed at least one call.",
        "",
        "| Suite | Model | Command failed | Of those, refuel failed first | No stop | Immediate stop | Wrong stop |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for suite, title in names.items():
        for m in ALL:
            d = report[suite]["diagnostics"][m]
            c = Counter(d["outcomes"])
            lines.append(
                f"| {title} | {NAMES[m]} | {c['command_failed']} | {d['failed_opening_refuel']['count']} | "
                f"{c['loop_or_budget']} | {c['stopped_immediately']} | {c['stopped_incorrect']} |"
            )
    four = contrast["four_goals"]
    lines += [
        "",
        "## Four goals from the same start",
        "",
        f"At {contrast['starts']['matched_sites']}/{four['sites']} sites, all 16 runs shared the same "
        "initial observations and model features. Columns 0 through 4 count sites by goals passed.",
        "",
    ]
    if contrast["starts"]["site_mismatches"]:
        lines += [
            "**Warning.** These tables retain unmatched sites. See the JSON for the matched subset "
            "and flagged sites.", "",
        ]
    lines += [
        "| Model | 0 | 1 | 2 | 3 | 4 | Same opening on all four | Same path on all four |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for m in ALL:
        item = four[m]
        cells = " | ".join(str(item["passed"][str(n)]) for n in range(5))
        lines.append(f"| {NAMES[m]} | {cells} | {item['unique_first']['1']} | {item['unique_path']['1']} |")
    lines += [
        "",
        f"Each site contributes six pairs of goals, for {four['goal_pairs']} pairs total. A split means "
        "V5 took different paths where the earlier policy took identical paths. A merge means the "
        "reverse. Different goals can share a correct opening.",
        "",
        "| Compared with | Opening splits | Opening merges | Path splits | Path merges |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for m in MODELS:
        change = four["v5_vs_" + m]
        cells = " | ".join(str(change[f][k]) for f in ("first", "path") for k in ("v5_separates", "v5_collapses"))
        lines.append(f"| {NAMES[m]} | {cells} |")
    lines += [
        "",
        "### Did a failed attempt satisfy a different goal?",
        "",
        "The verifier checked each archived run against the three other goals at its site, retaining "
        "the original observations and commands. These checks include allowed edits, fuel, budget, "
        "stop and beacon settling. Each matching failure counts once. The shuffle column gives the "
        "expected number of passes if the four attempts were randomly assigned to the four goals.",
        "",
        "| Model | Passed assigned goal | Failed assigned goal | Passed another goal instead | Of those, stop only | Expected after shuffle |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for m in ALL:
        item = contrast["sensitivity"][m]
        shuffled = item["diagnostic"]["expected_passes_after_within_site_shuffle"]
        lines.append(
            f"| {NAMES[m]} | {item['passed']} | {item['failed']} | {item['sibling_matches']['count']} | "
            f"{item['stop_only_sibling_matches']['count']} | {shuffled:.2f} |"
        )
    lines += [
        "",
        "These diagnostics do not change the official grades. The JSON also reports failures where fuel "
        "was the only discrepancy and checks selected passes for cargo slot and placement order.",
        "",
        "[Original cases](original.csv) · [Four-goal cases](contrast.csv) · [Counts and diagnostics](comparison.json)",
        "",
    ]
    return "\n".join(lines)


def analyze(folder):
    hashes = {name: digest(BENCH / path) for name, path in (PROFILES | NEW).items()}
    summary = dict(checkpoint_sha256=hashes, benchmark_sha256=digest(BENCHMARK))
    outputs = {}
    sessions = set()
    for suite, cases in datasets().items():
        rows, summary[suite] = analyze_suite(folder, suite, cases, hashes, sessions)
        outputs[suite + ".csv"] = csv_text(rows)
    require(len(sessions) == 799, "Missing V5 sessions")
    outputs["comparison.json"] = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    outputs["summary.md"] = markdown(summary)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", nargs="?", default="post799")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]{1,42}", args.run_id):
        parser.error("Expected a run ID")
    folder = RESULTS / args.run_id
    files = analyze(folder)
    for name, text in files.items():
        path = folder / name
        if args.check:
            require(path.read_text(encoding="utf-8") == text, f"Different {name}")
        else:
            path.write_text(text, encoding="utf-8")
    print(files["summary.md"])


if __name__ == "__main__":
    main()
