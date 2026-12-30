"""Verify the new benchmark using real GameTest ledgers and all submitted observations."""

import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from ..generalization.full.collect import copy_evidence, counts, replay_episode
from ..generalization.live.task import inputs, policies
from ..mc_harbor.collect import read, validated
from ..mc_harbor.v4 import BENCH, check_server, check_targets, digest, verify_run
from ..world import ACTIONS, compact
from .jobs import (
    HERE,
    LABELS,
    PROFILES,
    RESULTS,
    SUITE,
    WORLDS,
    deployment,
    specifications,
)


def world(run_id, index, spec, archive, models, folder):
    dest = folder / f"world-{index}"
    src = BENCH.parent / "deps" / f"mc-harbor-{run_id}-{index}" if archive else dest
    check_server(src, index != 0)
    assert "Game test server shutting down" in (src / "run.log").read_text()
    assert read(src / "spec.json") == spec, "job differs from original fixtures or models"
    paths, rows = inputs(spec)
    task = rows, LABELS
    job = src / "jobs" / SUITE if archive else src / SUITE
    trial, scored = validated(SUITE, job, src / "ledger", task, archived=not archive)
    status = read(job / ("result.json" if archive else "job.json"))
    assert status["stats"]["n_completed_trials"] == status["n_total_trials"] == 1
    assert read(trial / ("result.json" if archive else "trial.json"))["task_name"] == SUITE
    assert read(trial / ("agent/model.json" if archive else "model.json")) == deployment()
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
            if name == "reference":
                sequence = [e["action"] for e in episode["trace"]]
                assert sequence == fixture["plan"][: len(sequence)], fixture["id"]
                if episode["success"]:
                    assert sequence == fixture["plan"]
            else:
                verify_run(episode)
                if models:
                    replay_episode(models[name], episode)
            episode.update(archive=dest.name, suite=SUITE, site=fixture["site"], group=fixture["group"])
    assert {p.name for p in (src / "ledger").glob("*.jsonl")} == {f"{s}.jsonl" for s in sessions}
    if archive:
        copy_evidence(src, dest, trial, hashes)
    return scored


def attempts(run_id, folder, archive):
    """Preserve failed batch launches separately, without mixing their sessions into scores."""
    dest = folder / "aborted-starts.json"
    if archive:
        entries = []
        for i in WORLDS:
            pattern = f"mc-harbor-{run_id}-{i}-aborted-*"
            for base in sorted((BENCH.parent / "deps").glob(pattern)):
                trial = next((base / "jobs" / SUITE).glob(SUITE + "__*"))
                failure = read(trial / "result.json")["exception_info"]
                progress = base / "progress.jsonl"
                entries.append(dict(
                    world=i, spec_sha256=digest(base / "spec.json"),
                    completed_sessions=len(progress.read_text().splitlines()) if progress.exists() else 0,
                    exception={k: failure[k] for k in ("exception_type", "exception_message")},
                    trial_sha256=digest(trial / "result.json"),
                    server_sha256=digest(base / "run.log"),
                ))
        dest.write_text(json.dumps(entries, indent=2, sort_keys=True) + "\n")
    for entry in read(dest):
        assert entry["world"] in WORLDS and entry["completed_sessions"] >= 0
        final = folder / f"world-{entry['world']}" / "spec.json"
        assert digest(final) == entry["spec_sha256"], "The retry changed the evaluation"


def collect(run_id, archive=False, replay=False):
    if not __debug__:
        raise RuntimeError("Audit requires assertions")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,42}", run_id):
        raise ValueError("Invalid run ID")
    folder = RESULTS / run_id
    if not archive:
        return validate_all(run_id, folder, False, replay)
    if folder.exists():
        raise FileExistsError(folder)
    # Harbor can exit with a failed trial. Do not leave a partial archive behind.
    for i in WORLDS:
        runtime = BENCH.parent / "deps" / f"mc-harbor-{run_id}-{i}"
        if "Game test server shutting down" not in (runtime / "run.log").read_text():
            raise RuntimeError(f"World {i} is still running")
        result = read(runtime / "jobs" / SUITE / "result.json")
        if result["stats"]["n_errored_trials"]:
            raise RuntimeError(f"Failed Harbor job in world {i}")
    RESULTS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=RESULTS) as staging:
        dest = Path(staging) / run_id
        validate_all(run_id, dest, True, replay)
        dest.rename(folder)


def validate_all(run_id, folder, archive, replay):
    jobs = specifications()
    models = policies(PROFILES) if replay else None
    # Each model starts with an empty private cache during replay. Verify that
    # sharing the goal embeddings during live inference did not change logits.
    records = {p: {} for p in LABELS}
    sessions = set()
    for i in WORLDS:
        result = world(run_id, i, jobs[i], archive, models, folder)
        for model, rows in result.items():
            for row in rows:
                key = row["archive"], row["session"]
                assert key not in sessions and row["id"] not in records[model]
                sessions.add(key)
                records[model][row["id"]] = row
    attempts(run_id, folder, archive)
    order = [r["id"] for r in read(HERE / "benchmark.json")["cases"]]
    assert len(sessions) == 1920 and len(set(order)) == 480
    total = 0
    for model, items in records.items():
        assert set(items) == set(order)
        rows = [items[k] for k in order]
        info = counts(rows)
        actual = model != "reference"
        combined = dict(
            profile=model,
            actions=ACTIONS,
            cases=rows,
            metrics=info,
            benchmark_sha256=digest(HERE / "benchmark.json"),
            checkpoint_sha256=digest(BENCH / PROFILES[model]) if actual else None,
        )
        dest = folder / model / "combined.json"
        if archive:
            dest.parent.mkdir()
            with dest.open("x") as f:
                f.write(compact(combined) + "\n")
        else:
            assert read(dest) == combined, dest
        if actual:
            total += info["decisions"]
        print(model, info, flush=True)
    print(f"Validated {len(sessions)} live sessions, {total} model decisions. Numeric replay: {replay}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="contrast480")
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    collect(args.run, args.archive, args.replay)
