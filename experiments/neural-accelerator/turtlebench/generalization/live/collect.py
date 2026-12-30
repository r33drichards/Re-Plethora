"""Regrade the real server ledger, then optionally replay the checkpoint scores."""
import argparse
import csv
from hashlib import sha256
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
import shutil

from ...mc_harbor.collect import read, validated
from ...mc_harbor.v4 import BENCH, check_server, check_targets, digest, verify_run
from ...world import compact
from .task import HERE, SUITE, deployment, inputs, policies, predict


def archive_trial(src, destination, trial):
    destination.mkdir(parents=True)
    for filename in ("gametest.xml", "tick_ms", "run.log", "spec.json"):
        shutil.copy2(src / filename, destination / filename)
    shutil.copytree(src / "ledger", destination / "ledger")
    saved = destination / SUITE
    saved.mkdir()
    shutil.copy2(trial.parent / "result.json", saved / "job.json")
    shutil.copy2(trial / "result.json", saved / "trial.json")
    for name in ("agent/model.json", "agent/submission.json", "verifier/outcomes.json",
                 "verifier/reward.json", "verifier/test-stdout.txt"):
        shutil.copy2(trial / name, saved / Path(name).name)


def summarize(profiles, records, families):
    # Every input is a fresh independent MC observation. Check that the initial
    # readings match before reporting the within-case differences.
    paired = StringIO()
    pairs = csv.writer(paired, lineterminator="\n")
    pairs.writerow(["id", "family", *profiles])
    for matched in zip(*(records[p] for p in profiles), strict=True):
        assert len({compact(episode["trace"][0]["obs"]) for episode in matched}) == 1
        assert len({episode["id"] for episode in matched}) == 1
        pairs.writerow([matched[0]["id"], matched[0]["family"], *(int(r["success"]) for r in matched)])
    comparisons = []
    for a, b in combinations(profiles, 2):
        outcomes = [(x["success"], y["success"]) for x, y in zip(records[a], records[b], strict=True)]
        comparisons.append(dict(a=a, b=b, a_only=outcomes.count((True, False)),
                                b_only=outcomes.count((False, True)), both=outcomes.count((True, True)),
                                neither=outcomes.count((False, False))))
    metrics = {}
    csv_out = StringIO()
    keys = ["profile", "family", "id", "session", "success", "decisions", "calls", "errors"]
    writer = csv.DictWriter(csv_out, fieldnames=keys, lineterminator="\n")
    writer.writeheader()
    for profile in profiles:
        rows = records[profile]
        metrics[profile] = dict(
            cases=len(rows), passed=sum(r["success"] for r in rows),
            calls=sum(r["calls"] for r in rows), decisions=sum(r["decisions"] for r in rows),
            by_family={family: sum(r["success"] for r in rows if r["family"] == family)
                       for family in families})
        for row in rows:
            writer.writerow(dict(profile=profile, **{k: row[k] for k in keys[1:-1]},
                                 errors=", ".join(row["errors"])))
    return metrics, csv_out.getvalue(), comparisons, paired.getvalue()


def audit(name, save=False, replay=False):
    folder = HERE / "results" / name
    if save and folder.exists():
        raise FileExistsError(folder)
    root = BENCH.parent / "deps" / ("mc-harbor-pilot-" + name) if save else folder
    check_server(root, True)
    spec = read(root / "spec.json")
    if spec != read(HERE / "job.json"):
        from .supplement import build
        assert name != "pilot" and spec == read(HERE / "supplement.json") == build()
    else:
        assert name != "supplement"
    paths, rows = inputs(spec)
    profiles = sorted(paths)
    task = (rows, profiles)
    job = root / "jobs" / SUITE if save else root / SUITE
    trial, results = validated(SUITE, job, root / "ledger", task, archived=not save)
    status = read(job / ("result.json" if save else "job.json"))
    assert status["stats"]["n_completed_trials"] == status["n_total_trials"] == 1
    assert read(trial / ("result.json" if save else "trial.json"))["task_name"] == SUITE
    assert read(trial / ("agent/model.json" if save else "model.json")) == deployment(paths)
    if save:
        hashes = {p.name: digest(p) for p in [root / "startup.lua", *sorted((root / "mods").glob("*.jar"))]}
        hashes.update({SUITE + "/" + p.name: digest(p)
                       for p in (root / "tasks" / SUITE / "tests").iterdir()})
    else:
        hashes = read(folder / "sha256.json")
    assert hashes["startup.lua"] == digest(BENCH / "live/startup.lua")
    assert hashes["neural.jar"] == digest(BENCH / "speed/mods/neural.jar")
    assert hashes["bench-fast.jar"] == digest(BENCH / "mc_harbor/bench-fast.jar")
    assert hashes[SUITE + "/test.sh"] == sha256(b"#!/bin/sh\nset -eu\npython /tests/grade.py\n").hexdigest()
    check_targets(hashes, SUITE, task)
    sessions = set()
    models = policies(paths) if replay else None
    for profile, episodes in results.items():
        for i, episode in enumerate(episodes):
            assert episode["id"] == rows[i]["id"]
            assert episode["session"] not in sessions
            sessions.add(episode["session"])
            verify_run(episode)
            if replay:
                for event in episode["trace"]:
                    action, _, detail = predict(models[profile], episode["fixture"]["goal"], event["obs"])
                    assert action == event["action"]
                    assert detail["features"] == event["features"]
                    assert max(abs(a-b) for a, b in zip(detail["scores"], event["scores"], strict=True)) < .001
    assert {p.name for p in (root / "ledger").glob("*.jsonl")} == {f"{s}.jsonl" for s in sessions}
    families = {key: sum(r["family"] == key for r in rows) for key in sorted({r["family"] for r in rows})}
    metrics, table, comparisons, paired = summarize(profiles, results, families)
    report = dict(sessions=len(sessions), matched_starts=len(rows), cases_per_family=families,
                  profiles=metrics, comparisons=comparisons)
    if save:
        archive_trial(root, folder, trial)
        (folder / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
        (folder / "sessions.csv").write_text(table)
        (folder / "paired.csv").write_text(paired)
        (folder / "sha256.json").write_text(json.dumps(hashes, indent=2) + "\n")
    else:
        assert report == read(folder / "summary.json")
        assert table == (folder / "sessions.csv").read_text()
        assert paired == (folder / "paired.csv").read_text()
    print("Verified", len(sessions), "live sessions", "and replayed all decisions" if replay else "")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Do not disable assertions in the evidence audit.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if not args.run_id.replace("-", "").replace("_", "").isalnum():
        parser.error("Invalid run ID")
    audit(args.run_id, args.archive, args.replay)
