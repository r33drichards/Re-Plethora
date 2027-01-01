"""Archive full runs, verify Docker scores against Java ledgers and replay every model decision."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
from pathlib import Path

from ...mc_harbor.collect import read, validated
from ...mc_harbor.v4 import (
    BENCH,
    CONTROL,
    check_server,
    check_targets,
    digest,
    verify_run,
)
from ...world import ACTIONS, compact
from ..live.task import SUITE, deployment, inputs, policies, predict
from .jobs import PROFILES, RESULTS, WORLDS, source_rows, specifications


def copy_evidence(runtime, dest, trial, hashes):
    dest.mkdir(parents=True)
    for filename in ("gametest.xml", "run.log", "spec.json", "tick_ms"):
        if (runtime / filename).is_file():
            shutil.copy2(runtime / filename, dest / filename)
    shutil.copytree(runtime / "ledger", dest / "ledger")
    saved = dest / SUITE
    saved.mkdir()
    shutil.copy2(trial.parent / "result.json", saved / "job.json")
    shutil.copy2(trial / "result.json", saved / "trial.json")
    for name in (
        "agent/model.json",
        "agent/submission.json",
        "verifier/outcomes.json",
        "verifier/reward.json",
        "verifier/test-stdout.txt",
    ):
        shutil.copy2(trial / name, saved / Path(name).name)
    (dest / "sha256.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")


def replay_episode(model, run):
    for event in run["trace"]:
        choice, _, data = predict(model, run["fixture"]["goal"], event["obs"])
        assert choice == event["action"] and data["features"] == event["features"], run["id"]
        assert all(
            math.isclose(x, y, abs_tol=2e-5, rel_tol=2e-5)
            for x, y in zip(data["scores"], event["scores"], strict=True)
        ), run["id"]


def world(run_id, index, spec, archive, models):
    dest = RESULTS / run_id / f"world-{index}"
    src = BENCH.parent / "deps" / f"mc-harbor-{run_id}-{index}" if archive else dest
    check_server(src, index != 0)
    assert "Game test server shutting down" in (src / "run.log").read_text()
    assert read(src / "spec.json") == spec, "job differs from original fixtures or models"
    paths, rows = inputs(spec)
    task = rows, sorted(paths)
    job = src / "jobs" / SUITE if archive else src / SUITE
    trial, scored = validated(SUITE, job, src / "ledger", task, archived=not archive)
    status = read(job / ("result.json" if archive else "job.json"))
    assert status["stats"]["n_completed_trials"] == status["n_total_trials"] == 1
    assert read(trial / ("result.json" if archive else "trial.json"))["task_name"] == SUITE
    assert read(trial / ("agent/model.json" if archive else "model.json")) == deployment(paths)
    if archive:
        hashes = {
            p.name: digest(p) for p in [src / "startup.lua", *sorted((src / "mods").glob("*.jar"))]
        }
        hashes.update(
            {SUITE + "/" + p.name: digest(p) for p in (src / "tasks" / SUITE / "tests").iterdir()}
        )
    else:
        hashes = read(src / "sha256.json")
    # Compare the real game stack and Docker verifier to the previous V4 run.
    prior = BENCH / "mc_harbor/results" / ("v4-1" if index else "v4")
    old = read(prior / "sha256.json")
    for k in (
        "startup.lua",
        "neural.jar",
        "api.jar",
        "cc.jar",
        "gametest.jar",
        "bench-fast.jar" if index else "bench.jar",
    ):
        assert hashes[k] == old[k], (index, k)
    assert hashes["startup.lua"] == digest(BENCH / "live/startup.lua")
    assert hashes["neural.jar"] == digest(BENCH / "speed/mods/neural.jar")
    observer = "bench-fast.jar" if index else "bench.jar"
    assert hashes[observer] == digest(BENCH / "mc_harbor" / observer)
    assert hashes[SUITE + "/test.sh"] == old[("general-1" if index else "build-v4") + "/test.sh"]
    check_targets(hashes, SUITE, task)
    sessions = set()
    for name, episodes in scored.items():
        for fixture, episode in zip(rows, episodes, strict=True):
            sid = episode["session"]
            assert sid not in sessions
            sessions.add(sid)
            assert episode["fixture"] == fixture["fixture"] and episode["id"] == fixture["id"]
            verify_run(episode)
            if models:
                replay_episode(models[name], episode)
            episode.update(archive=dest.name, suite=SUITE)
    assert {p.name for p in (src / "ledger").glob("*.jsonl")} == {f"{s}.jsonl" for s in sessions}
    if archive:
        copy_evidence(src, dest, trial, hashes)
    return scored


def counts(rows):
    return dict(
        cases=len(rows),
        passed=sum(r["success"] for r in rows),
        calls=sum(r["calls"] for r in rows),
        decisions=sum(r["decisions"] for r in rows),
    )


def combine(name, records, original):
    rows = []
    for suite, spec in original:
        row = records.pop(spec["id"])
        row.update(group=spec["group"], source_suite=suite)
        if suite == CONTROL:
            control = row
        else:
            rows.append(row)
    assert not records and len(rows) == len({r["id"] for r in rows}) == 319
    assert rows[0]["family"] == "beacon-build" and control["family"] == "turn-only"
    assert rows[0]["trace"][0]["obs"] == control["trace"][0]["obs"]
    groups = ("construction", "regular", "blind", "intent", "reserve", "stress")
    metrics = {"all": counts(rows)}
    metrics.update({group: counts([r for r in rows if r["group"] == group]) for group in groups})
    assert [v["cases"] for v in metrics.values()] == [319, 1, 102, 102, 18, 36, 60]
    return dict(
        profile=name,
        actions=ACTIONS,
        score_type="logits",
        metrics=metrics,
        checkpoint_sha256=digest(BENCH / PROFILES[name]),
        cases=rows,
        control=control,
        control_matches_expected=[e["action"] for e in control["trace"]] == ["turnLeft", "stop"],
    )


def collect(run_id, archive=False, replay=False):
    if not __debug__:
        raise RuntimeError("Omit -O during auditing")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,42}", run_id):
        raise ValueError("Invalid run ID")
    dest = RESULTS / run_id
    if archive and dest.exists():
        raise FileExistsError(dest)
    jobs = specifications()
    models = policies(PROFILES) if replay else None
    runs = {p: {} for p in PROFILES}
    for i in WORLDS:
        scored = world(run_id, i, jobs[i], archive, models)
        for name, rows in scored.items():
            for row in rows:
                assert row["id"] not in runs[name]
                runs[name][row["id"]] = row
    original = source_rows()
    total = 0
    for name, records in runs.items():
        combined = combine(name, records, original)
        out = dest / name / "combined.json"
        if archive:
            out.parent.mkdir()
            with out.open("x") as f:
                f.write(compact(combined) + "\n")
        else:
            assert read(out) == combined, out
        total += combined["metrics"]["all"]["decisions"] + combined["control"]["decisions"]
        print(name, combined["metrics"]["all"], "control", combined["control"]["success"], flush=True)
    print(f"Verified 960 Minecraft sessions, {total} decisions. Replayed logits: {replay}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", nargs="?", default="full319")
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    collect(args.run_id, args.archive, args.replay)
