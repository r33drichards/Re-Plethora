"""Reconcile all archived Harbor task occurrences with verified Minecraft sessions.

Run from the repository root with python -B -m turtlebench.mc_harbor.coverage.
This is an offline audit. It reads no oracle plans and never sends model inputs.
"""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET

from . import build, collect, extra
from ..world import compact

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
RESULTS = HERE / "results"
ONBOARD = BENCH / "harbor_onboard"
# Before reserve/stress, the same verifier lacked the flexible fuel option.
BASE_GRADER = "17f9376eb0dd70ab38a07f39a647e842aaf9a38a57c914891d50585c48a41839"
SENSOR_KEYS = {"pos", "facing", "slot", "fuel", "items", "blocks", "entities", "floor", "fuel_chest", "previous"}
PUBLIC_KEYS = {"facing", "items", "blocks", "drops", "fuel", "fuelChest", "goal", "budget"}


def digest(data):
    return sha256(data).hexdigest()


def file_hash(path):
    return digest(path.read_bytes())


def read(path):
    return json.loads(path.read_text())


def check(value, why):
    if not value:
        raise ValueError(why)


def original_tasks(suites):
    """Recover the source IDs only after matching each published fixture and target."""
    lookup = {extra.signature(row): row for name in ("selected", "remaining") for row in suites[name][0]}
    check(len(lookup) == 102, "Base cases are missing or repeated")
    sources = {}
    for directory in sorted((BENCH / "tasks").glob("*/task.toml")):
        folder = directory.parent.relative_to(BENCH).as_posix()
        rows = sources[folder] = []
        for item in extra.read_task(folder):
            item = dict(item, family=directory.parent.name)
            parent = lookup[extra.signature(item)]
            rows.append(dict(item, source=folder, id=parent["id"], flexible=False))
        check(len(rows) == 6, f"Expected six public fixtures in {folder}")
    check(len(sources) == 17 and {r["id"] for cases in sources.values() for r in cases} ==
          {r["id"] for r in lookup.values()}, "Base task set differs from source folders")
    for cases, profiles in extra.groups().values():
        check(profiles == ["v3"], "Unexpected policy for extra suites")
        sources[cases[0]["source"]] = cases
    published = {p.parent.relative_to(BENCH).as_posix() for directory in
                 ("tasks", "cal_tasks", "follow_tasks", "range_tasks")
                 for p in (BENCH / directory).glob("*/task.toml")}
    check(set(sources) == published and len(sources) == 25, "Unexpected source directory set")
    return sources


def manifest_inputs(sources):
    files = {}
    for folder in [*sources, "harbor_onboard/tasks/return-for-coal"]:
        root = BENCH / folder
        for path in [root / "task.toml", root / "instruction.md", *sorted((root / "tests").glob("*"))]:
            if path.is_file():
                files[path.relative_to(BENCH).as_posix()] = file_hash(path)
    for path in (BENCH / "beacon/case.py", BENCH / "world.py", BENCH / "live/startup.lua",
                 BENCH / "models/calibrated.npz", BENCH / "beacon/builder.npz",
                 HERE / "extra.py", HERE / "coverage.py", HERE / "grade.py", HERE / "collect.py"):
        files[path.relative_to(BENCH).as_posix()] = file_hash(path)
    for name in ("onboard.jsonl", "sensors.jsonl", "fixture.json", "payload.json", "before.json", "after.json", "build-hashes.txt"):
        p = BENCH / "speed/results/baseline" / name
        files[p.relative_to(BENCH).as_posix()] = file_hash(p)
    return files


def verify_archive(root, names, suites):
    """Replay Docker's verifier on each untouched Java ledger and bind the targets by SHA."""
    xml = ET.parse(root / "gametest.xml")
    tests = xml.findall(".//testcase")
    check(len(tests) == 1 and tests[0].get("name") == "livebench.episodes" and
          not xml.findall(".//failure") and not xml.findall(".//error"), f"GameTest failed in {root}")
    hashes = read(root / "sha256.json")
    for deployed, source in [
            ("calibrated.npz", BENCH / "models/calibrated.npz"),
            ("builder.npz", BENCH / "beacon/builder.npz"),
            ("startup.lua", BENCH / "live/startup.lua")]:
        check(hashes[deployed] == file_hash(source), f"{root.name} deployed {deployed} differs")
    pinned = {file: sha for sha, file in (line.split() for line in
              (BENCH / "speed/results/baseline/build-hashes.txt").read_text().splitlines())}
    for name in ("api.jar", "gametest.jar", "cc.jar"):
        check(hashes[name] == pinned[name], f"Unexpected {name} in {root.name}")
    summary = read(root / "summary.json")
    check(set(summary) == set(names), f"Wrong suites in {root}")
    sessions = set()
    for name in names:
        rows, profiles = suites[name]
        path = root / name
        job = read(path / "job.json")
        trial = read(path / "trial.json")
        check(job["n_total_trials"] == job["stats"]["n_completed_trials"] == 1 and
              trial["task_name"] == name, f"Wrong Harbor trial for {name}")
        targets = [{k: r[k] for k in ("id", "family", "fixture", "target", "flexible")
                    if k in r} for r in rows]
        target_file = (compact(dict(profiles=profiles, cases=targets)) + "\n").encode()
        prefix = name + "/tests/"
        check(hashes[prefix + "targets.json"] == digest(target_file),
              f"Published objectives differ from Docker grade inputs for {name}")
        for file in (BENCH / "world.py", BENCH / "beacon/case.py"):
            check(hashes[prefix + file.name] == file_hash(file), f"Wrong {name} verifier helper {file.name}")
        valid_graders = {file_hash(HERE / "grade.py")}
        if not any(r.get("flexible") for r in rows):
            valid_graders.add(BASE_GRADER)
        check(hashes[prefix + "grade.py"] in valid_graders, f"Unknown verifier for {name}")
        _, checked = collect.validated(name, path, root / "ledger", suites[name], archived=True)
        if hashes[prefix + "grade.py"] == BASE_GRADER:
            # This exact historical revision predates flexible fuel grading.
            # Refuse to execute any unrecognized script from an archive.
            old = root / "grade.py"
            check(file_hash(old) == BASE_GRADER, "Historical grader has changed")
            historical = runpy.run_path(str(old))["verify_case"]
            submissions = read(path / "submission.json")
            verdicts = read(path / "outcomes.json")
            for profile in profiles:
                for row, run, expected in zip(rows, submissions[profile], verdicts[profile], strict=True):
                    log = root / "ledger" / f"{run['session']}.jsonl"
                    records = [json.loads(line) for line in log.read_text().splitlines()]
                    check(historical(row, profile, run, records) == expected, "Original grader disagrees")
        check(summary[name] == checked, f"{name} summary and live receipts disagree")
        for profile, runs in checked.items():
            for row, run in zip(rows, runs, strict=True):
                session = run["session"]
                check(session not in sessions, f"Reused session in {root.name}")
                sessions.add(session)
                fixture = row["fixture"]
                check(set(fixture) <= PUBLIC_KEYS, f"Unexpected fields in {row['id']}")
                check(run["trace"] and all(t["request"] == fixture["goal"] and set(t["obs"]) == SENSOR_KEYS
                                          for t in run["trace"]),
                      f"Missing or altered policy prompt in {row['id']}")
                # A legitimate policy mistake is recorded as a failure. Missing
                # or inconsistent hardware evidence invalidates the audit.
                for problem in run["errors"]:
                    check(not problem.startswith(("reading mismatch", "command mismatch",
                        "session or nonce", "case order", "starting ", "wrong world", "unmatched commands")),
                        f"Unreliable evidence for {row['id']}: {problem}")
                yield name, profile, row, run
    check({x.name for x in (root / "ledger").glob("*.jsonl")} == {f"{s}.jsonl" for s in sessions},
          f"Unaccounted ledger in {root.name}")


def occurrence(folder, index, row, profile, archive, suite, run, duplicate):
    return dict(folder=folder, index=index, id=row["id"], canonical_id=run["id"],
                family=row["family"], profile=profile, goal=row["fixture"]["goal"],
                archive=archive, suite=suite, session=run["session"], duplicate=duplicate,
                flexible=row.get("flexible", False), success=run["success"], errors=run["errors"],
                calls=run["calls"], decisions=run["decisions"], elapsed_ms=run["elapsed_ms"],
                setup_ms=run["setup_ms"], settling_ms=run["settling_ms"],
                actions=[s["action"] for s in run["trace"]],
                signature_sha256=digest(extra.signature(row, profile).encode()))


def onboard(job):
    """Run the independent onboard verifier again on the archived CC and server data."""
    trial, = job.glob("return-for-coal__*")
    task = ONBOARD / "tasks/return-for-coal"
    verifier = runpy.run_path(str(task / "tests/check.py"))
    data = read(trial / "agent/run.json")
    receipt = read(trial / "result.json")
    summary = read(job / "result.json")
    goal = (task / "instruction.md").read_text().strip()
    check(data["fixture.json"]["goal"] == data["onboard.jsonl"][1]["goal"] == goal,
          "Onboard instruction mismatch")
    check(data["run"] == (trial / "agent/run.txt").read_text().strip(), "Wrong onboard server run")
    check(summary["n_total_trials"] == summary["stats"]["n_completed_trials"] == 1 and
          summary["stats"]["n_errored_trials"] == 0, "Onboard job did not finish")
    check(receipt["task_name"] == "return-for-coal" and receipt["reward_valid"] and
          not receipt["exception_info"], "Onboard Harbor trial failed")
    stock = BENCH / "speed/results/baseline"
    expected = {k: read(stock / k) for k in ("fixture.json", "payload.json", "before.json", "after.json")}
    for name in ("onboard.jsonl", "sensors.jsonl"):
        expected[name] = [json.loads(line) for line in (stock / name).read_text().splitlines()]
    check(verifier["signatures"](expected) == read(task / "tests/stock.json"), "Wrong onboard stock reference")
    check(all("ComputerId:42," in data[k]["nbt"] for k in ("before.json", "after.json")),
          "Unexpected onboard computer")
    verdict = verifier["grade"](data)
    check(verdict == read(trial / "verifier/checks.json") and verdict["passed"],
          "Onboard verification did not reproduce")
    check(receipt["verifier_result"]["rewards"] == read(trial / "verifier/reward.json") ==
          {"reward": 1.0}, "Onboard Harbor reward differs")
    actions = [r["action"] for r in data["onboard.jsonl"] if r["event"] == "prediction"]
    return dict(folder="harbor_onboard/tasks/return-for-coal", index=0, id="return-for-coal",
                family="fuel-return", profile="onboard", goal=goal, canonical_id="return-for-coal",
                archive=job.name, suite="return-for-coal", session=42, duplicate=False,
                flexible=False, success=verdict["passed"], errors=[], decisions=len(actions),
                calls=verdict["actions"], elapsed_ms=verdict["elapsed_ms"], setup_ms=None,
                settling_ms=None, actions=actions,
                signature_sha256=digest(compact(verifier["signatures"](data)).encode()))


def reconcile(archives, job):
    suites = build.groups()
    sources = original_tasks(suites)
    canonical = {}
    construction = []
    manifest = dict(inputs=manifest_inputs(sources), archives={})
    ticks = {job.name: 50}
    for root, names in archives:
        ticks[root.name] = int((root / "tick_ms").read_text()) if (root / "tick_ms").exists() else 50
        for name, profile, row, run in verify_archive(root, names, suites):
            if name == "construction":
                construction.append(occurrence("beacon/construction", 0, row, profile, root.name, name, run, False))
            else:
                key = extra.signature(row, profile)
                check(key not in canonical, f"Duplicate evaluation contract {row['id']}")
                canonical[key] = (root.name, name, run)
        manifest["archives"][root.name] = {p.relative_to(root).as_posix(): file_hash(p)
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}
    manifest["archives"][job.name] = {p.relative_to(job).as_posix(): file_hash(p)
        for p in sorted(job.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}
    seen = set()
    out = []
    for folder, rows in sources.items():
        for i, row in enumerate(rows):
            key = extra.signature(row)
            archive, suite, run = canonical[key]
            # Same policy, exact goal, fixture, edit set, target and fuel rule.
            # Only provenance fields may differ. The actual transcript remains unchanged.
            check(row["fixture"] == run["fixture"], f"Wrong goal/fixture in {folder} #{i}")
            out.append(occurrence(folder, i, row, "v3", archive, suite, run, key in seen))
            seen.add(key)
    check(seen == set(canonical) and len(seen) == 318 and len(out) == 750, "Incomplete source coverage")
    check({r["profile"] for r in construction} == {"v3", "reference", "specialist"} and
          len(construction) == 3, "Missing construction comparison")
    legacy = [r for r in out if not r["duplicate"]]
    summary = dict(legacy_folders=len(sources), legacy_occurrences=len(out), legacy_sessions=len(legacy),
                   legacy_passed=sum(r["success"] for r in legacy),
                   legacy_occurrences_passed=sum(r["success"] for r in out),
                   legacy_reused=len(out) - len(legacy))
    out += construction + [onboard(job)]
    summary.update(unique_sessions=len({(r["archive"], r["session"]) for r in out}),
                   unique_passed=sum(r["success"] for r in out if not r["duplicate"]),
                   task_folders=len(sources) + 2)
    check(summary["unique_sessions"] == 322, "Missing sessions or archive name collision")
    grouped = defaultdict(list)
    for r in out:
        r["tick_ms"] = ticks[r["archive"]]
        grouped[r["folder"], r["profile"]].append(r)
    folders = [dict(folder=folder, profile=profile, cases=len(rows), passed=sum(r["success"] for r in rows),
                    unique_sessions=len({(r["archive"], r["session"]) for r in rows}),
                    reused=sum(r["duplicate"] for r in rows))
               for (folder, profile), rows in grouped.items()]
    return dict(summary=summary, folders=folders, rows=out), manifest


def markdown(report):
    s = report["summary"]
    lines = ["# Minecraft coverage by original Harbor task", "",
        f"The V3 policy passed **{s['legacy_passed']}/{s['legacy_sessions']}** distinct evaluations "
        f"from {s['legacy_folders']} original folders. Counting every occurrence in source order gives "
        f"{s['legacy_occurrences_passed']}/{s['legacy_occurrences']}. "
        f"The archive reuses {s['legacy_reused']} results across repeated cases.", "",
        "The construction comparison adds three fresh sessions. The onboard fuel run adds one. "
        f"Together the ledgers cover **{s['unique_sessions']} distinct Minecraft sessions**.", "",
        "| Source | Policy | Passed | Cases | Reused |", "| --- | --- | ---: | ---: | ---: |"]
    for f in report["folders"]:
        lines.append(f"| `{f['folder']}` | {f['profile']} | {f['passed']} | {f['cases']} | {f['reused']} |")
    lines += ["", "## Reading the counts", "",
        "Each row in the [case map](coverage.csv) points to the archive and turtle session. "
        "The [JSON](coverage.json) includes the exact instructions and action lists. "
        "The [manifest](manifest.json) records SHA-256 hashes of source tasks, evidence and reports.",
        "",
        "Matching requires the same profile, family, instruction, initial world, inventory, "
        "fuel, budget, allowed edits, objective and fuel accounting rule. A source ID may differ. "
        "The first occurrence counts once. Later occurrences inherit its actual live outcome. "
        "For example, the fuel sweep at 11 fuel used a fresh session because it allows a flexible turnaround, "
        "while the original fuel-return task fixes the final fuel level.",
        "",
        "The live verifier checks the original target world against server observations and CC receipts. "
        "It compares inventory totals by item and checks the selected slot separately. "
        "Random vanilla copper and crop yields can exceed the original minimum. "
        "Flexible cases require one coal exactly when starting fuel is below the tunnel length. "
        "The selected, remaining and two extra Harbor batches ran the V3 policy. "
        "The construction reference is scripted and the specialist is a separate model. "
        "Only the onboard task runs inference on the turtle. Elapsed times from differently paced "
        "GameTest servers are recorded separately in the case map. "
        "The tick_ms column gives the configured minimum tick interval. "
        "Host policy elapsed_ms excludes setup and settling. Onboard elapsed_ms runs from Lua startup through stop.",
        "",
        "## Failures", ""]
    failures = [r for r in report["rows"] if not r["success"] and not r["duplicate"]]
    for r in failures:
        error = ", ".join(r["errors"])
        lines.append(f"- `{r['id']}` ({r['profile']}, {r['archive']}/{r['session']}) — {error}")
    if not failures:
        lines.append("All distinct sessions passed.")
    return "\n".join(lines) + "\n"


def exports(report, manifest):
    table = io.StringIO()
    writer = csv.DictWriter(table, fieldnames=list(report["rows"][0]), lineterminator="\n")
    writer.writeheader()
    for row in report["rows"]:
        writer.writerow(dict(row, errors=compact(row["errors"]), actions=compact(row["actions"])))
    outputs = {"coverage.csv": table.getvalue(), "coverage.json": compact(report)+"\n",
               "coverage.md": markdown(report)}
    manifest["reports"] = {name: digest(text.encode()) for name, text in outputs.items()}
    outputs["manifest.json"] = json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    return outputs


def archive(value):
    name = Path(value)
    return name if name.is_absolute() or name.parent != Path(".") else RESULTS / name


def main():
    if not __debug__:
        raise RuntimeError("The Harbor verifier requires assertions. Run without -O.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="fresh", help="Archive name or path for selected, remaining and construction")
    parser.add_argument("--extra1", default="fast1", help="Archive name or path for extra1")
    parser.add_argument("--extra2", default="fast2", help="Archive name or path for extra2")
    parser.add_argument("--onboard", type=Path, default=ONBOARD/"results/tb-onboard-fuel",
                        help="Path to the onboard Harbor job directory")
    parser.add_argument("--out", type=Path, default=RESULTS/"coverage")
    parser.add_argument("--check", action="store_true", help="Reaudit and compare the existing reports without writes")
    args = parser.parse_args()
    roots = [(archive(args.base), ("selected", "remaining", "construction")),
             (archive(args.extra1), ("extra1",)), (archive(args.extra2), ("extra2",))]
    paths = [root for root, _ in roots] + [args.onboard]
    check(len({p.name for p in paths}) == 4, "Evidence archive names must be distinct")
    for path in paths:
        check(path.is_dir(), f"Missing archive {path}")
        check(not args.out.resolve().is_relative_to(path.resolve()), "Output must be outside evidence archives")
    report, manifest = reconcile(roots, args.onboard)
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=True)
    for filename, text in exports(report, manifest).items():
        dest = args.out / filename
        if args.check:
            check(dest.read_bytes() == text.encode(), f"Report or evidence mismatch in {dest}")
        else:
            dest.write_bytes(text.encode())
    print(compact(report["summary"]))
    print(args.out / "coverage.md")


if __name__ == "__main__":
    main()
