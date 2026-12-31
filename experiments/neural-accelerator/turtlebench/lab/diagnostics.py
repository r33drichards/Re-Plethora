"""Diagnose the frozen 96 Minecraft requests. This module never calls a policy."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
import re

from ..v8.spatial import JOBS
from ..world import compact
from .blind.sites import FAMILIAR, NOVEL, SETTINGS
from .collect import combine, runtime, world
from .jobs import BLIND_HASH, HERE, RESULTS, datasets, digest, partition, read

OUT = HERE / "diagnostics.json"
# Gold comparisons in blind/verifier.py, independent of each policy's parse.
RELATION = {
    name: op for op, rules in {
        "gt": ("gold-total", "glass-total", "left-diamond", "combined-metals"),
        "lt": ("diamond-iron", "farthest-gold", "stock-gap"),
        "eq": ("equal-stacks", "nearest-iron", "middle-gold", "stock-sum", "stock-panel"),
    }.items() for name in rules
}


def reports(use_runtime):
    """Read the same rotated sessions from the finished world or published archive."""
    root = RESULTS / "lablive"
    sources = datasets()
    src = runtime("lablive", 3) if use_runtime else root / "world-3"
    audited = world(src, partition(sources)[3], 3, archived=not use_runtime)
    result = {}
    for model, rows in audited.items():
        report = combine("blind", sources["blind"], model, {r["id"]: r for r in rows})
        if not use_runtime:
            assert report == read(root / "blind" / model / "combined.json")
        result[model] = report
    assert result["trial"]["checkpoint_sha256"] == read(HERE / "freeze.json")["checkpoint_sha256"]
    return result


def wording(row):
    """Recover the author's template, preserving shuffled slots. For analysis only."""
    condition = SETTINGS[row["rule"]][0]
    forms = NOVEL if row["novel"] else FAMILIAR
    matches = []
    for pair in forms:
        for index, form in enumerate(pair):
            prefix = form.format(p=condition, a="@", b="@", A="@", B="@")
            if re.match(re.escape(prefix).replace("@", r"[^.]+") + " ", row["fixture"]["goal"]):
                matches.append((form, ("true_first", "false_first")[index]))
    assert len(matches) == 1, row["id"]
    return matches[0]


def decode(row):
    route = row["trace"][0]["routing"]
    wanted, other = JOBS[row["job"]], JOBS[row["other"]]
    options, job = route["alternatives"], route["job"]
    assert route["route"] == "conditional" and options[route["branch"]] == job
    return dict(options=options, job=job, offered=wanted in options,
                exact=set(options) == {wanted, other}, chosen=job == wanted, passed=row["success"])


def records(data):
    indexed = {m: {r["id"]: r for r in d["cases"]} for m, d in data.items()}
    assert set(indexed["trial"]) == set(indexed["v8"]) == set(indexed["reference"])
    assert len(indexed["trial"]) == 96
    for key, row in indexed["trial"].items():
        baseline = indexed["v8"][key]
        witness = indexed["reference"][key]
        assert row["fixture"] == baseline["fixture"] == witness["fixture"]
        assert row["trace"][0]["obs"] == baseline["trace"][0]["obs"] == witness["trace"][0]["obs"]
        trial, v8 = decode(row), decode(baseline)
        route = row["trace"][0]["routing"]
        program = route.get("program")
        assert route["method"] == ("program" if program else "v8")
        template, order = wording(row)
        r = dict(id=key, goal=row["fixture"]["goal"], match=(row["pair"], row["slot"]), truth=row["truth"],
                 wanted=JOBS[row["job"]], other=JOBS[row["other"]], group=row["group"], rule=row["rule"],
                 relation=RELATION[row["rule"]], template=template, order=order,
                 wording="novel" if row["novel"] else "familiar", reference=witness["success"],
                 trial=trial, v8=v8, path="program" if program else "fallback")
        if program:
            # Separate comparator output from the assignment of jobs to true and false.
            predicted = not (route["branch"] ^ program["reverse"])
            assert [JOBS[i] for i in program["jobs"]] == trial["options"]
            r.update(program=program, values=route["values"], predicate=predicted == row["truth"],
                     assigned=trial["options"][int(not row["truth"]) ^ program["reverse"]] == r["wanted"])
        yield r


def groups(rows, key):
    out = defaultdict(list)
    for r in rows:
        out[key(r)].append(r)
    return out


def paired(left, right):
    return dict(n=len(left), v8=sum(left), trial=sum(right),
                gains=sum(b and not a for a, b in zip(left, right, strict=True)),
                losses=sum(a and not b for a, b in zip(left, right, strict=True)))


def summarize(rows):
    twins = list(groups(rows, lambda r: r["match"]).values())
    for a, b in twins:
        assert a["truth"] != b["truth"] and a["wanted"] == b["other"] and a["goal"] == b["goal"]
        assert a["template"] == b["template"] and a.get("program") == b.get("program")

    def passes(m):
        return [r[m]["passed"] for r in rows]

    def both(m):
        return [a[m]["passed"] and b[m]["passed"] for a, b in twins]

    return dict(requests=paired(passes("v8"), passes("trial")),
                matches=paired(both("v8"), both("trial")),
                compiled=sum(a["path"] == "program" for a, _ in twins))


def funnel(rows, model):
    outputs = [r[model] for r in rows]
    twins = [(a[model], b[model]) for a, b in groups(rows, lambda r: r["match"]).values()]
    return dict(requests=len(rows), exact_alternatives=sum(d["exact"] for d in outputs),
                target_offered=sum(d["offered"] for d in outputs),
                correct_job=sum(d["chosen"] for d in outputs),
                correct_job_failed=sum(d["chosen"] and not d["passed"] for d in outputs),
                wrong_job_passed=sum(not d["chosen"] and d["passed"] for d in outputs),
                passed=sum(d["passed"] for d in outputs), matches=len(twins),
                changed_job=sum(a["job"] != b["job"] for a, b in twins),
                correct_job_both=sum(a["chosen"] and b["chosen"] for a, b in twins),
                both_passed=sum(a["passed"] and b["passed"] for a, b in twins),
                neither_passed=sum(not a["passed"] and not b["passed"] for a, b in twins))


def compare_wording(rows):
    """Match each familiar prompt to a novel prompt with the same two candidate jobs."""
    def key(r):
        return r["match"][0], tuple(sorted([r["wanted"], r["other"]]))

    matches, requests = [], []
    for group in groups(rows, key).values():
        by_style = groups(group, lambda r: r["wording"])
        familiar, novel = [sorted(by_style[w], key=lambda r: r["wanted"]) for w in ("familiar", "novel")]
        assert len(familiar) == len(novel) == 2
        for a, b in zip(familiar, novel, strict=True):
            assert a["wanted"] == b["wanted"] and a["truth"] != b["truth"]
            requests.append(([a], [b]))
        matches.append((familiar, novel))

    def comparison(m, pairs):
        outcomes = [(all(r[m]["passed"] for r in a), all(r[m]["passed"] for r in b)) for a, b in pairs]
        return dict(n=len(pairs), both=outcomes.count((True, True)), neither=outcomes.count((False, False)),
                    familiar_only=outcomes.count((True, False)), novel_only=outcomes.count((False, True)))

    return {m: dict(requests=comparison(m, requests), matches=comparison(m, matches))
            for m in ("v8", "trial")}


def analyze(data):
    rows = list(records(data))
    paths = groups(rows, lambda r: r["path"])
    compiled = paths["program"]

    def partition_by(key):
        return {k: summarize(v) for k, v in groups(rows, key).items()}

    return dict(
        notes=[
            "Post-freeze descriptions of the 96 live requests in 12 scene pairs. No model reruns.",
            "A match requires passing both worlds of one verbatim instruction. Compiled counts instructions, not requests.",
            "Gains and losses are trial relative to V8. Template groups are small and share scenes.",
            "Wording comparisons match scene pairs and both candidate jobs. A given job is requested on opposite worlds. Wording effects therefore include job reassignment.",
            "Target offered bounds correct job selection with fixed proposals. It cannot establish execution of untried jobs.",
            "Program predicate compares the recorded Boolean with the gold condition. Assignment uses gold truth with recorded jobs and reversal.",
            "Fallback means no complete program. Rejected token tags were not recorded.",
        ],
        benchmark_sha256=BLIND_HASH, freeze_sha256=digest(HERE / "freeze.json"),
        combined_sha256={m: sha256((compact(d) + "\n").encode()).hexdigest() for m, d in data.items()},
        reference_passed=sum(r["reference"] for r in rows), overall=summarize(rows),
        by_path=partition_by(lambda r: r["path"]), by_group=partition_by(lambda r: r["group"]),
        by_relation=partition_by(lambda r: r["relation"]), by_rule=partition_by(lambda r: r["rule"]),
        by_wording=partition_by(lambda r: r["wording"]),
        by_wording_path=partition_by(lambda r: r["wording"] + "." + r["path"]),
        by_order=partition_by(lambda r: r["wording"] + "." + r["order"]),
        by_template=partition_by(lambda r: r["wording"] + " " + r["template"]),
        paired_wording=compare_wording(rows),
        funnel={m: funnel(rows, m) for m in ("v8", "trial")},
        trial_by_path={k: funnel(v, "trial") for k, v in paths.items()},
        fallback_same_job_as_v8=sum(r["v8"]["job"] == r["trial"]["job"] for r in paths["fallback"]),
        program=dict(requests=len(compiled), predicate_correct=sum(r["predicate"] for r in compiled),
                     assignment_correct=sum(r["assigned"] for r in compiled),
                     failures=[dict(id=r["id"], wanted=r["wanted"], chosen=r["trial"]["job"],
                                    values=r["values"], relation=r["program"]["relation"],
                                    truth=r["truth"], reverse=r["program"]["reverse"], order=r["order"],
                                    predicate_correct=r["predicate"], assignment_correct=r["assigned"])
                               for r in compiled if not r["trial"]["passed"]]),
        gains=[r["id"] for r in rows if r["trial"]["passed"] and not r["v8"]["passed"]],
        losses=[r["id"] for r in rows if not r["trial"]["passed"] and r["v8"]["passed"]],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the checked-in report without writing")
    parser.add_argument("--runtime", action="store_true", help="Audit completed world 3 before archival")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("The audit requires Python assertions")
    data = analyze(reports(args.runtime))
    result = json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.check:
        if OUT.read_text() != result:
            raise ValueError("Diagnostics differ from the archived records")
    else:
        OUT.write_text(result)
    print(data["overall"], data["funnel"])


if __name__ == "__main__":
    main()
