"""Audit Java ledgers and Harbor scores, then replay the three frozen policies."""

import argparse
from hashlib import sha256
import json
import math
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from ..generalization.full.collect import copy_evidence, counts
from ..mc_harbor.collect import read, validated
from ..mc_harbor.v4 import BENCH, check_server, check_targets, digest
from ..v5.collect import failed_attempt, runtime
from ..world import ACTIONS, compact
from .jobs import (
    BENCHMARK,
    PROFILES,
    RESULTS,
    SEALED,
    SUITE,
    WORLDS,
    datasets,
    deployment,
    partition,
    policies,
    predict,
)


# The offline check needs only the Python standard library. --replay additionally
# recomputes every input bit and score using the pinned TACT runtime.
SENSOR_WIDTH = {"v4": 197, "v5": 197, "v6": 330}
ORIGINAL_DIGEST = "d3f86fe0b09acc6757e5f998b68fa7ccb8d715e875110a993fe2329557d4ac83"
SEALED_DIGEST = "c805ee763896145bf2e322fa3a602e1d49d88f44dc708e183b4a299dd896ff5b"


def check_episode(profile, fixture, episode, models):
    """A mismatch in the trace or inputs is an audit error, never a model loss."""
    issues = ("reading mismatch", "command mismatch", "session or nonce", "case order",
              "starting ", "wrong world", "unmatched commands")
    assert not any(s.startswith(issues) for s in episode["errors"]), (
        episode["id"], episode["errors"]
    )
    assert episode["fixture"] == fixture["fixture"] and episode["id"] == fixture["id"]
    trace = episode["trace"]
    assert trace
    if profile == "reference":
        actions = [event["action"] for event in trace]
        assert actions == fixture["plan"][:len(trace)]
        if episode["success"]:
            assert actions == fixture["plan"]
        return
    goal = fixture["fixture"]["goal"]
    for event in trace:
        assert event["request"] == goal
        scores, bits = event["scores"], event["features"]
        assert len(scores) == len(ACTIONS) and all(math.isfinite(x) for x in scores)
        assert len(bits) == SENSOR_WIDTH[profile] and set(bits) <= {0, 1}
        best = max(scores)
        assert event["action"] == ACTIONS[scores.index(best)]
        prob = 1 / sum(math.exp(x - best) for x in scores)
        assert abs(event["confidence"] - prob) < 1e-5
        if models is not None:
            choice, _, data = predict(profile, models[profile], goal, event["obs"])
            assert choice == event["action"] and data["features"] == bits, episode["id"]
            assert all(
                math.isclose(x, y, abs_tol=2e-5, rel_tol=2e-5)
                for x, y in zip(data["scores"], scores, strict=True)
            ), episode["id"]


def check_stack(src, fast, archive, task):
    """Require the original V4 mod, observer, turtle and Docker verifier hashes."""
    if archive:
        paths = [src / "startup.lua", *sorted((src / "mods").glob("*.jar"))]
        hashes = {p.name: digest(p) for p in paths}
        hashes.update(
            {SUITE + "/" + p.name: digest(p) for p in (src / "tasks" / SUITE / "tests").iterdir()}
        )
    else:
        hashes = read(src / "sha256.json")
    prior = BENCH / "mc_harbor/results" / ("v4-1" if fast else "v4")
    old = read(prior / "sha256.json")
    observer = "bench-fast.jar" if fast else "bench.jar"
    for k in ("startup.lua", "neural.jar", "api.jar", "cc.jar", "gametest.jar", observer):
        assert hashes[k] == old[k], (src, k)
    assert hashes["startup.lua"] == digest(BENCH / "live/startup.lua")
    assert hashes["neural.jar"] == digest(BENCH / "speed/mods/neural.jar")
    assert hashes[observer] == digest(BENCH / "mc_harbor" / observer)
    assert hashes[SUITE + "/test.sh"] == old[("general-1" if fast else "build-v4") + "/test.sh"]
    check_targets(hashes, SUITE, task)
    return hashes


def world(run_id, index, spec, archive, models, folder):
    dest = folder / f"world-{index}"
    src = runtime(run_id, index) if archive else dest
    check_server(src, index != 0)
    assert "Game test server shutting down" in (src / "run.log").read_text()
    assert read(src / "spec.json") == spec, "job differs from original fixtures or models"
    rows, profiles = task = spec["cases"], spec["profiles"]
    job = src / "jobs" / SUITE if archive else src / SUITE
    trial, scored = validated(SUITE, job, src / "ledger", task, archived=not archive)
    status = read(job / ("result.json" if archive else "job.json"))
    assert status["stats"]["n_completed_trials"] == status["n_total_trials"] == 1
    assert read(trial / ("result.json" if archive else "trial.json"))["task_name"] == SUITE
    recorded = read(trial / ("agent/model.json" if archive else "model.json"))
    assert recorded == deployment(spec["weights"]), "deployment source or checkpoint changed"
    hashes = check_stack(src, index != 0, archive, task)
    sessions = set()
    for profile in profiles:
        for fixture, episode in zip(rows, scored[profile], strict=True):
            sid = episode["session"]
            assert sid not in sessions
            sessions.add(sid)
            check_episode(profile, fixture, episode, models)
            episode.update(archive=dest.name, suite=SUITE)
    assert {p.name for p in (src / "ledger").glob("*.jsonl")} == {f"{s}.jsonl" for s in sessions}
    if archive:
        copy_evidence(src, dest, trial, hashes)
    return scored


def combine(name, source, profile, records):
    rows = []
    for spec in source:
        row = records.pop(spec["id"])
        row["group"] = spec["group"]
        if name == "original":
            row["source_suite"] = spec["source_suite"]
        else:
            row["site"] = spec["site"]
        rows.append(row)
    actual = profile != "reference"
    result = dict(
        profile=profile,
        actions=ACTIONS,
        cases=rows,
        metrics=counts(rows),
        score_type="logits" if actual else "witness",
        checkpoint_sha256=digest(BENCH / PROFILES[profile]) if actual else None,
    )
    if name == "original":
        groups = ("construction", "regular", "blind", "intent", "reserve", "stress")
        metrics = {"all": result["metrics"]}
        metrics.update({g: counts([r for r in rows if r["group"] == g]) for g in groups})
        assert [v["cases"] for v in metrics.values()] == [319, 1, 102, 102, 18, 36, 60]
        result["metrics"] = metrics
    else:
        result["benchmark_sha256"] = digest(BENCHMARK if name == "contrast" else SEALED)
    return result


def check_attempts(run_id, folder, archive):
    path = folder / "aborted-starts.json"
    if archive:
        entries = []
        for i in WORLDS:
            src = runtime(run_id, i)
            for prior in sorted(src.parent.glob(src.name + "-aborted*")):
                entries.append(dict(world=i, **failed_attempt(prior)))
        path.write_text(json.dumps(entries, indent=2, sort_keys=True) + "\n")
    for entry in read(path):
        assert entry["world"] in WORLDS and entry["exception"]["exception_type"]
        assert digest(folder / f"world-{entry['world']}" / "spec.json") == entry["spec_sha256"]


def validate_all(run_id, folder, archive, replay):
    sources = datasets()
    assert sha256(compact(sources["original"]).encode()).hexdigest() == ORIGINAL_DIGEST
    assert digest(SEALED) == SEALED_DIGEST
    specs = partition(sources)
    models = policies(PROFILES) if replay else None
    records = {p: {} for p in [*PROFILES, "reference"]}
    sessions = set()
    for i in WORLDS:
        scored = world(run_id, i, specs[i], archive, models, folder)
        for profile, episodes in scored.items():
            for row in episodes:
                key = (row["archive"], row["session"])
                assert key not in sessions and row["id"] not in records[profile]
                sessions.add(key)
                records[profile][row["id"]] = row
    check_attempts(run_id, folder, archive)
    assert len(sessions) == 2877
    total = 0
    for name, source in sources.items():
        for profile, items in records.items():
            if profile == "reference" and name != "sealed":
                continue
            result = combine(name, source, profile, items)
            out = folder / name / profile / "combined.json"
            if archive:
                out.parent.mkdir(parents=True)
                with out.open("x") as stream:
                    stream.write(compact(result) + "\n")
            else:
                assert read(out) == result, out
            info = counts(result["cases"])
            if profile != "reference":
                total += info["decisions"]
            print(name, profile, info, flush=True)
    assert not any(records.values())
    print(f"Verified {len(sessions)} Minecraft sessions, {total} model decisions. Replay: {replay}")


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
    for i in WORLDS:
        src = runtime(run_id, i)
        log = src / "run.log"
        if not log.is_file() or "Game test server shutting down" not in log.read_text():
            raise RuntimeError(f"World {i} has not finished")
        if read(src / "jobs" / SUITE / "result.json")["stats"]["n_errored_trials"]:
            raise RuntimeError(f"Failed Harbor job in world {i}")
    RESULTS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=RESULTS) as staging:
        dest = Path(staging) / run_id
        validate_all(run_id, dest, True, replay)
        dest.rename(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", nargs="?", default="v6live")
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    collect(args.run_id, args.archive, args.replay)
