"""Regrade Harbor submissions against the Java ledgers and replay the V5 policy."""

import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from ..generalization.full.collect import copy_evidence, counts, replay_episode
from ..generalization.live.task import SUITE, deployment, inputs, policies
from ..mc_harbor.collect import read, validated
from ..mc_harbor.v4 import BENCH, check_server, check_targets, digest, verify_run
from ..world import ACTIONS, compact
from .jobs import BENCHMARK, HERE, PROFILES, RESULTS, WORLDS, datasets, specifications


def runtime(run_id, index):
    return BENCH.parent / "deps" / f"mc-harbor-{run_id}-{index}"


def failed_attempt(src):
    """Only allow a full replacement of a single-trial job with a recorded exception."""
    if "Game test server shutting down" not in (src / "run.log").read_text():
        raise RuntimeError("The first world did not shut down")
    job = src / "jobs" / SUITE
    status = read(job / "result.json")
    if status["stats"]["n_errored_trials"] != 1 or status["n_total_trials"] != 1:
        raise RuntimeError("No errored Harbor trial")
    (trial,) = job.glob(SUITE + "__*/result.json")
    failure = read(trial)["exception_info"]
    if not failure or not failure.get("exception_type"):
        raise RuntimeError("Missing exception evidence")
    progress = src / "progress.jsonl"
    return dict(
        spec_sha256=digest(src / "spec.json"),
        completed_sessions=len(progress.read_text().splitlines()) if progress.exists() else 0,
        exception={k: failure[k] for k in ("exception_type", "exception_message")},
        trial_sha256=digest(trial),
        server_sha256=digest(src / "run.log"),
    )


def attempts(run_id, folder, archive):
    path = folder / "aborted-starts.json"
    if archive:
        entries = []
        for i in WORLDS:
            src = runtime(run_id, i)
            failed = src.with_name(src.name + "-aborted")
            if failed.exists():
                entries.append(dict(world=i, **failed_attempt(failed)))
        path.write_text(json.dumps(entries, indent=2, sort_keys=True) + "\n")
    entries = read(path)
    assert len({r["world"] for r in entries}) == len(entries)
    for entry in entries:
        assert entry["world"] in WORLDS and entry["exception"]["exception_type"]
        final = folder / f"world-{entry['world']}" / "spec.json"
        assert digest(final) == entry["spec_sha256"], "The retry changed the specification"


def world(run_id, index, spec, archive, models, folder):
    dest = folder / f"world-{index}"
    src = runtime(run_id, index) if archive else dest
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
    return scored["v5"]


def validate_all(run_id, folder, archive, replay):
    manifest = read(HERE / "training.json")
    assert manifest["checkpoint_sha256"] == digest(BENCH / PROFILES["v5"])
    assert manifest["sources"]["manifest"] == digest(HERE / "data/manifest.json")
    assert digest(BENCHMARK) == read(HERE / "data/manifest.json")["frozen480_sha256"]
    specs = specifications()
    models = policies(PROFILES) if replay else None
    records = {}
    sessions = set()
    for i in WORLDS:
        for row in world(run_id, i, specs[i], archive, models, folder):
            key = (row["archive"], row["session"])
            assert key not in sessions and row["id"] not in records
            sessions.add(key)
            records[row["id"]] = row
    attempts(run_id, folder, archive)
    assert len(sessions) == len(records) == 799

    total = 0
    for name, source in datasets().items():
        rows = []
        for spec in source:
            row = records.pop(spec["id"])
            row["group"] = spec["group"]
            if name == "original":
                row["source_suite"] = spec["source_suite"]
            else:
                row["site"] = spec["site"]
            rows.append(row)
        info = counts(rows)
        total += info["decisions"]
        result = dict(
            profile="v5",
            actions=ACTIONS,
            score_type="logits",
            checkpoint_sha256=digest(BENCH / PROFILES["v5"]),
            cases=rows,
            metrics=info,
        )
        # Keep the same metrics layout as the previous archives for each suite.
        if name == "original":
            result["metrics"] = {"all": info}
            for group in ("construction", "regular", "blind", "intent", "reserve", "stress"):
                result["metrics"][group] = counts([r for r in rows if r["group"] == group])
            assert [v["cases"] for v in result["metrics"].values()] == [319, 1, 102, 102, 18, 36, 60]
        else:
            result["benchmark_sha256"] = digest(BENCHMARK)
        out = folder / name / "combined.json"
        if archive:
            out.parent.mkdir()
            with out.open("x") as stream:
                stream.write(compact(result) + "\n")
        else:
            assert read(out) == result, out
        print(name, info, flush=True)
    assert not records
    print(f"Verified {len(sessions)} Minecraft sessions, {total} decisions. Replayed logits: {replay}")


def collect(run_id, archive=False, replay=False):
    if not __debug__:
        raise RuntimeError("Audit requires Python assertions")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,42}", run_id):
        raise ValueError("Invalid run ID")
    folder = RESULTS / run_id
    if not archive:
        return validate_all(run_id, folder, False, replay)
    if folder.exists():
        raise FileExistsError(folder)
    RESULTS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=RESULTS) as staging:
        dest = Path(staging) / run_id
        validate_all(run_id, dest, True, replay)
        dest.rename(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", nargs="?", default="post799")
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    collect(args.run_id, args.archive, args.replay)
