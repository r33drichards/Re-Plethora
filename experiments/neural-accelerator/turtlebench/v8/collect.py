"""Verify the Java/CC ledgers and Harbor results for all five paired V8 suites.

An offline audit needs only the standard library. --replay also recomputes every
learned decision, including routing, all sensor features and 20 unnormalised scores.
"""
import argparse
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from ..generalization.full.collect import copy_evidence, counts
from ..mc_harbor.collect import read, validated
from ..mc_harbor.v4 import BENCH, check_server, digest
from ..v5.collect import failed_attempt, runtime
from ..v6.collect import check_stack
from ..v7.collect import OBS_KEYS, MANIFEST_DIGEST, SENSOR_WIDTH
from ..world import ACTIONS, compact
from .jobs import (
    BENCHMARK, PROFILES, RESULTS, RULES, RULE_DIGEST, SEALED, SUITE, TRANSFER, WORLDS,
    datasets, deployment, partition, policies, predict,
)


BENCHMARKS = {"contrast": BENCHMARK, "sealed": SEALED, "rules": RULES, "transfer": TRANSFER}
TRANSFER_HASH = "b20ee81dbe0268415233388032fac05ea3f58d55f4b4ce961ebd0b6cda8e2986"
TRANSFER_MANIFEST = "3131881a95b11b2dae4706ee0b45842cc5721dd77b551f476ee692329ad2c614"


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
    assert set(fixture["fixture"]) <= {"goal", "budget", "items", "fuel", "blocks", "facing", "drops", "fuelChest"}
    assert all(set(event["obs"]) == OBS_KEYS and event["request"] == fixture["fixture"]["goal"]
               for event in trace)
    if profile == "reference":
        actions = [event["action"] for event in trace]
        assert actions == fixture["plan"][:len(trace)]
        if episode["success"]:
            assert actions == fixture["plan"]
        return
    goal = fixture["fixture"]["goal"]
    if profile == "v8" and models is not None:
        models[profile].reset()
    for event in trace:
        scores, bits = event["scores"], event["features"]
        assert len(scores) == len(ACTIONS) and all(math.isfinite(x) for x in scores)
        if profile == "v8":
            # The spatial controller reads the structured observation. The trace
            # stores its canonical bytes, which also capture counts and identities.
            assert all(type(x) is int for x in bits)
            assert bits == list(compact(event["obs"]).encode("utf8"))
            assert isinstance(event["routing"], dict)
            json.dumps(event["routing"], allow_nan=False)
        else:
            assert len(bits) == SENSOR_WIDTH[profile] and set(bits) <= {0, 1}
            assert "routing" not in event
        best = max(scores)
        assert event["action"] == ACTIONS[scores.index(best)]
        prob = 1 / sum(math.exp(x - best) for x in scores)
        assert abs(event["confidence"] - prob) < 1e-5
        if models is not None:
            choice, _, data = predict(profile, models[profile], goal, event["obs"])
            assert choice == event["action"] and data["features"] == bits, episode["id"]
            if profile == "v8":
                assert data["routing"] == event["routing"], (episode["id"], "routing")
            assert all(
                math.isclose(x, y, abs_tol=2e-5, rel_tol=2e-5)
                for x, y in zip(data["scores"], scores, strict=True)
            ), episode["id"]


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
    assert recorded == deployment(spec["weights"], transfer=index >= 4), "deployment source or checkpoint changed"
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
    # Verify full trial order, including all rotations on the shared worlds.
    order = []
    for i in range(len(rows)):
        k = i % len(profiles)
        order.extend(scored[p][i]["session"] for p in profiles[k:] + profiles[:k])
    assert order == sorted(sessions), "unexpected trial order"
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
            if name in ("rules", "transfer"):
                # Independently validate the target from the first actual reading,
                # adding the hidden labels only after scoring.
                if name == "rules":
                    from ..v7.sealed.verifier import predicate, satisfies
                else:
                    from .sealed.verifier import predicate, satisfies
                obs = row["trace"][0]["obs"]
                observed = predicate(spec["rule"], obs)
                assert observed is spec["truth"], (profile, spec["id"], "wrong condition")
                assert satisfies(spec["rule"], spec["group"], spec["alternatives"],
                                 obs, spec["target"]["state"]), (profile, spec["id"], "wrong endpoint")
                for key in ("rule", "pair", "slot", "truth"):
                    row[key] = spec[key]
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
        result["benchmark_sha256"] = digest(BENCHMARKS[name])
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
    assert digest(RULES) == RULE_DIGEST
    assert digest(RULES.with_name("manifest.json")) == MANIFEST_DIGEST
    assert digest(TRANSFER) == TRANSFER_HASH
    assert digest(TRANSFER.with_name("manifest.json")) == TRANSFER_MANIFEST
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
    assert len(sessions) == 3 * (319 + 480 + 120 + 160 + 128) + 128
    total = 0
    for name, source in sources.items():
        for profile, items in records.items():
            if profile == "reference" and name != "transfer":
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
    parser.add_argument("run_id", nargs="?", default="v8live")
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    collect(args.run_id, args.archive, args.replay)
