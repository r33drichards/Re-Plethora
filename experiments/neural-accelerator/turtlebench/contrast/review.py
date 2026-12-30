"""Generate the offline four-goal Minecraft report from regraded Harbor runs."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from ..generalization.full.review import check, compact, details, pack
from ..world import ACTIONS, command
from .compare import ALL, DOMAINS, MODELS, describe_site, group_by, load, paired_case

HERE = Path(__file__).resolve().parent


def witness(folder, row):
    """References have real receipts and observations, but no neural outputs."""
    session = row["session"]
    path = folder / row["archive"] / "ledger" / f"{session}.jsonl"
    log = [json.loads(line) for line in path.read_text().splitlines()]
    first, *calls, last = log
    check(
        first["request"]["profile"] == "reference" and first["request"]["id"] == row["id"],
        f"Wrong reference in {path}",
    )
    check(all(r["response"]["session"] == session for r in log), f"Mixed sessions in {path}")
    check(
        last["request"]["kind"] == "finish" and last["response"]["after"] == row["after"],
        f"Wrong end in {path}",
    )
    events = [t for t in row["trace"] if t["action"] != "stop"]
    check(len(events) == row["calls"] == len(calls), f"Missing calls in {path}")
    check(len(row["trace"]) == row["decisions"], f"Wrong reference length in {path}")
    states = [first["response"]["initial"]]
    for t, r in zip(events, calls, strict=True):
        (cc,) = r["response"]["steps"]
        check(
            r["request"]["commands"] == [command(t["action"])] and t["ok"] == cc["ok"],
            f"Wrong command in {path}",
        )
        states.append(cc)
    return dict(row, cc=states, settle_ticks=last["response"]["ticks"])


def collect(run_name):
    folder = HERE / "results" / run_name
    specs, records, hashes = load(folder)
    for name, rows in records.items():
        for key, row in rows.items():
            if name == "reference":
                rows[key] = witness(folder, row)
            else:
                rows[key] = details(folder, name, row, ACTIONS)
    data = bundle(specs, records, hashes, run_name)
    audit = json.loads((folder / "sensitivity.json").read_text())
    data["diagnostics"] = {}
    for name in MODELS:
        profile = audit["profiles"][name]
        check(profile["passed"] == sum(r["success"] for r in records[name].values()), "Stale audit")
        data["diagnostics"][name] = dict(
            **profile["diagnostic"], other_targets=profile["sibling_matches"]["targets"]
        )
    return data


def bundle(specs, records, hashes, run_name):
    """Keep only small outcome fields in memory when the HTML opens."""
    sites, starts = [], set()
    rows = [paired_case(spec, records) for spec in specs.values()]
    for name, members in group_by(rows, "site").items():
        info, vectors = describe_site(members, specs, records)
        starts.update(vectors)
        fixture = specs[members[0]["id"]]["fixture"]
        physical = {k: v for k, v in fixture.items() if k not in ("goal", "budget")}
        cases = []
        for member in members:
            key = member["id"]
            trials = {name: records[name][key] for name in ALL}
            models = {
                model: dict(passed=r["success"], calls=r["calls"], path=r["actions"])
                for model, r in trials.items()
            }
            cases.append(
                dict(
                    id=key,
                    family=member["family"],
                    group=member["group"],
                    goal=member["goal"],
                    models=models,
                    data=pack(dict(trials, target=specs[key]["target"])),
                )
            )
        sites.append(
            dict(name=name, group=info["group"], matched=info["matched"], fixture=physical, cases=cases)
        )
    check(Counter(s["group"] for s in sites) == {k: 30 for k in DOMAINS}, "Incomplete set of sites")
    return dict(
        sites=sites,
        run=run_name,
        hashes={m: hashes[m] for m in MODELS},
        actions=ACTIONS,
        distinct_starts=len(starts),
    )


def render(data):
    template = (HERE / "review.template").read_text(encoding="utf-8")
    check(template.count("/*DATA*/") == 1, "Missing report placeholder")
    return template.replace("/*DATA*/", compact(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="contrast480")
    parser.add_argument("--out", type=Path, default=HERE / "index.html")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Expected a run ID")
    data = collect(args.run)
    page = render(data)
    if args.check:
        check(args.out.read_text(encoding="utf-8") == page, f"Stale report {args.out}")
    else:
        args.out.write_text(page, encoding="utf-8")
    counts = Counter()
    for site in data["sites"]:
        for row in site["cases"]:
            if row["models"]["reference"]["passed"]:
                counts.update(p for p in ALL if row["models"][p]["passed"])
    print(args.out, len(data["sites"]), "four-goal sites, passes", dict(counts))
