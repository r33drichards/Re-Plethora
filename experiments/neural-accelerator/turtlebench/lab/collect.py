"""Audit whole Harbor jobs, archive the underlying Minecraft ledgers and replay frozen decisions."""
import argparse
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from ..generalization.full.collect import copy_evidence, counts
from ..mc_harbor.collect import read, validated
from ..mc_harbor.grade import initial_errors
from ..mc_harbor.v4 import BENCH, check_server, digest
from ..v5.collect import failed_attempt, runtime
from ..v6.collect import check_stack
from ..v8.collect import BENCHMARKS, OBS_KEYS, TRANSFER_MANIFEST
from ..world import ACTIONS, compact
from .jobs import (
    BLIND, PROFILES, RESULTS, SUITE, TRANSFER, WORLDS, datasets, deployment,
    partition, policies, predict, specifications,
)


def check_episode(profile, fixture, episode, models):
    """Reject instrumentation mismatches, retain ordinary failed actions as losses."""
    defects = ("reading mismatch", "command mismatch", "session or nonce", "case order",
               "starting ", "wrong world", "unmatched commands")
    assert not any(e.startswith(defects) for e in episode["errors"]), (episode["id"], episode["errors"])
    assert episode["fixture"] == fixture["fixture"] and episode["id"] == fixture["id"]
    trace = episode["trace"]
    goal = fixture["fixture"]["goal"]
    assert trace and all(set(e["obs"]) == OBS_KEYS and e["request"] == goal for e in trace)
    if profile == "reference":
        actions = [e["action"] for e in trace]
        assert actions == fixture["plan"][:len(trace)]
        assert not episode["success"] or actions == fixture["plan"]
        return
    if models is not None:
        models[profile].reset()
    for event in trace:
        scores = event["scores"]
        assert len(scores) == len(ACTIONS) and all(math.isfinite(x) for x in scores)
        assert all(type(x) is int for x in event["features"])
        assert event["features"] == list(compact(event["obs"]).encode())
        assert isinstance(event["routing"], dict) and isinstance(event["routing"]["route"], str)
        json.dumps(event["routing"], allow_nan=False)
        best = max(scores)
        assert event["action"] == ACTIONS[scores.index(best)]
        assert abs(event["confidence"] - 1/sum(math.exp(x-best) for x in scores)) < 1e-5
        if models is not None:
            choice, _, data = predict(models[profile], goal, event["obs"])
            assert choice == event["action"] and data["features"] == event["features"], episode["id"]
            assert data["routing"] == event["routing"], (episode["id"], "routing")
            assert all(math.isclose(x, y, abs_tol=2e-5, rel_tol=2e-5)
                       for x, y in zip(data["scores"], scores, strict=True)), episode["id"]


def check_openings(src, spec):
    """Check both the pre-boot snapshot and the first frame seen by the policy."""
    fixtures = {row["id"]: row for row in spec["cases"]}
    bad = []
    for path in sorted((src / "ledger").glob("*.jsonl")):
        with path.open() as stream:
            first = json.loads(stream.readline())
        request = first["request"]
        for point in ("before", "after"):
            errors = initial_errors(fixtures[request["id"]], first["response"][point])
            if errors:
                bad.append(dict(session=int(path.stem), id=request["id"], profile=request["profile"],
                                point=point, errors=errors))
    return bad


def world(src, spec, index, models=None, *, archived=False, dest=None, rejected=False):
    check_server(src, index != 0)
    assert "Game test server shutting down" in (src / "run.log").read_text()
    assert read(src / "spec.json") == spec, "job differs from the original fixtures or profiles"
    rows, profiles = task = spec["cases"], spec["profiles"]
    job = src / SUITE if archived else src / "jobs" / SUITE
    compromised = check_openings(src, spec)
    if compromised and not rejected:
        raise ValueError(f"Rejecting all of world {index}, invalid starting states {compromised}")
    if rejected and not compromised:
        raise ValueError(f"A completed world with valid starting states cannot be discarded: {src}")
    trial, scored = validated(SUITE, job, src / "ledger", task, archived=archived)
    status = read(job / ("job.json" if archived else "result.json"))
    assert status["stats"]["n_completed_trials"] == status["n_total_trials"] == 1
    assert read(trial / ("trial.json" if archived else "result.json"))["task_name"] == SUITE
    recorded = read(trial / ("model.json" if archived else "agent/model.json"))
    assert recorded == deployment(spec["weights"], index == 3), "deployment changed"
    hashes = check_stack(src, index != 0, not archived, task)
    order = []
    for i, fixture in enumerate(rows):
        k = i % len(profiles)
        for profile in profiles[k:] + profiles[:k]:
            episode = scored[profile][i]
            order.append(episode["session"])
            if not rejected:
                check_episode(profile, fixture, episode, models)
            episode.update(archive=f"world-{index}", suite=SUITE)
    assert order == sorted(set(order)), "reused session or incorrect profile rotation"
    assert {p.name for p in (src / "ledger").glob("*.jsonl")} == {f"{s}.jsonl" for s in order}
    if dest is not None:
        copy_evidence(src, dest, trial, hashes)
    return compromised if rejected else scored


def retries(run_id, folder, specs, archive):
    """A completed but contaminated world can only be replaced as an intact batch."""
    path = folder / "prior-attempts.json"
    entries = []
    if archive:
        for i in WORLDS:
            src = runtime(run_id, i)
            for prior in sorted(src.parent.glob(src.name + "-aborted*")):
                entries.append(dict(world=i, **failed_attempt(prior)))
            for prior in sorted(src.parent.glob(src.name + "-invalid*")):
                name = f"rejected-{i}-{len(entries)}"
                bad = world(prior, specs[i], i, rejected=True, dest=folder / name)
                entries.append(dict(world=i, archive=name, invalid=bad))
        path.write_text(compact(entries)+"\n")
    for entry in read(path):
        i = entry["world"]
        assert i in WORLDS
        if "invalid" in entry:
            if not archive:
                bad = world(folder / entry["archive"], specs[i], i, rejected=True, archived=True)
                assert bad == entry["invalid"]
        else:
            assert entry["exception"]["exception_type"]
            assert digest(folder / f"world-{i}" / "spec.json") == entry["spec_sha256"]


def combine(name, source, profile, records):
    rows = []
    for spec in source:
        row = records.pop(spec["id"])
        row["group"] = spec["group"]
        if name == "original":
            row["source_suite"] = spec["source_suite"]
        else:
            row["site"] = spec["site"]
        if name in ("rules", "transfer", "blind"):
            if name == "rules":
                from ..v7.sealed.verifier import predicate, satisfies
            elif name == "transfer":
                from ..v8.sealed.verifier import predicate, satisfies
            else:
                from .blind.verifier import predicate, satisfies
            obs = row["trace"][0]["obs"]
            assert predicate(spec["rule"], obs) is spec["truth"], (profile, spec["id"], "wrong condition")
            assert satisfies(spec["rule"], spec["group"], spec["alternatives"], obs, spec["target"]["state"]), (
                profile, spec["id"], "wrong endpoint"
            )
            for key in ("rule", "pair", "slot", "truth"):
                row[key] = spec[key]
            if name == "blind":
                for key in ("job", "other", "novel"):
                    row[key] = spec[key]
        rows.append(row)
    learned = profile != "reference"
    result = dict(
        profile=profile, actions=ACTIONS, cases=rows, metrics=counts(rows),
        score_type="logits" if learned else "witness",
        checkpoint_sha256=digest(BENCH / PROFILES[profile]) if learned else None,
    )
    if name == "original":
        groups = ("construction", "regular", "blind", "intent", "reserve", "stress")
        metrics = {"all": result["metrics"]}
        metrics.update({g: counts([r for r in rows if r["group"] == g]) for g in groups})
        assert [v["cases"] for v in metrics.values()] == [319, 1, 102, 102, 18, 36, 60]
        result["metrics"] = metrics
    else:
        result["benchmark_sha256"] = digest(BLIND if name == "blind" else BENCHMARKS[name])
    return result


def validate_all(run_id, folder, archive, replay):
    sources = datasets()
    assert digest(TRANSFER.with_name("manifest.json")) == TRANSFER_MANIFEST
    specs = partition(sources)
    models = policies(PROFILES) if replay else None
    records = {p: {} for p in [*PROFILES, "reference"]}
    sessions = set()
    for i in WORLDS:
        dest = folder / f"world-{i}"
        src = runtime(run_id, i) if archive else dest
        scored = world(src, specs[i], i, models, archived=not archive, dest=dest if archive else None)
        for profile, episodes in scored.items():
            for row in episodes:
                key = (row["archive"], row["session"])
                assert key not in sessions and row["id"] not in records[profile]
                sessions.add(key)
                records[profile][row["id"]] = row
    retries(run_id, folder, specs, archive)
    assert len(sessions) == 1207 + 3 * 96
    total = 0
    for name, source in sources.items():
        for profile, items in records.items():
            if profile != "trial" and name != "blind":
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
    from .comparison import compare
    compare(folder, write=archive)
    print(f"Verified {len(sessions)} independent sessions and {total} model decisions. Replay: {replay}")


def collect(run_id="lablive", archive=False, replay=False, check_world=None):
    if not __debug__:
        raise RuntimeError("Audit requires Python assertions")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,42}", run_id):
        raise ValueError("Invalid run ID")
    if check_world is not None:
        spec = specifications(check_world == 3)[check_world]
        world(runtime(run_id, check_world), spec, check_world)
        return
    folder = RESULTS / run_id
    if not archive:
        return validate_all(run_id, folder, False, replay)
    if folder.exists():
        raise FileExistsError(folder)
    for i in WORLDS:
        log = runtime(run_id, i) / "run.log"
        if not log.is_file() or "Game test server shutting down" not in log.read_text():
            raise RuntimeError(f"World {i} has not finished")
    RESULTS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=RESULTS) as staging:
        dest = Path(staging) / run_id
        validate_all(run_id, dest, True, replay)
        dest.rename(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", nargs="?", default="lablive")
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--check-world", type=int, choices=WORLDS)
    collect(**vars(parser.parse_args()))
