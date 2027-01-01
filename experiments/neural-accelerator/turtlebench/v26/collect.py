"""Audit whole Harbor jobs, archive the underlying Minecraft ledgers and replay frozen decisions."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from multiprocessing import get_context
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from ..generalization.full.collect import copy_evidence, counts
from ..mc_harbor.collect import read, validated
from ..lab.collect import check_episode, check_openings
from ..lab.jobs import BLIND, TRANSFER
from ..mc_harbor.v4 import BENCH, check_server, digest
from ..v5.collect import failed_attempt, runtime
from ..v6.collect import check_stack
from ..v8.collect import BENCHMARKS, TRANSFER_MANIFEST
from ..world import ACTIONS, compact
from .jobs import (
    ORDER, SPATIAL, GRAMMAR, BOUNDARY, MATH, PROFILES, RESULTS, SUITE, WORLDS, datasets, deployment, partition, policies, rotation, specifications,
)


BENCHMARKS_BY_SUITE = {**BENCHMARKS, "blind": BLIND, "order": ORDER, "spatial": SPATIAL, "grammar": GRAMMAR, "boundary": BOUNDARY, "math": MATH}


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
    assert recorded == deployment(spec["weights"], index == 6), "deployment changed"
    hashes = check_stack(src, index != 0, not archived, task)
    order = []
    for i, fixture in enumerate(rows):
        for profile in rotation(profiles, i):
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


def check_task(spec, row):
    """The Docker verifier checks the final state. Require no calls for an abstention."""
    yes, no = spec["alternatives"]
    if spec["truth"] is not None:
        assert spec["group"] != "unsupported"
        assert (spec["job"], spec["other"]) == ((yes, no) if spec["truth"] else (no, yes))
        return
    assert spec["group"] == "unsupported" and spec["plan"] == ["stop"]
    assert (spec["job"], spec["other"]) == (-1, -1)
    immediate = [step["action"] for step in row["trace"]] == ["stop"]
    row["docker_success"] = row["success"]
    if not immediate:
        row["success"] = False
        row["errors"] = [*row["errors"], "unsupported request required immediate stop"]
    if row["success"]:
        assert row["calls"] == 0 and row["decisions"] == 1


def combine(name, source, profile, records):
    rows = []
    for spec in source:
        row = records.pop(spec["id"])
        row["group"] = spec["group"]
        if name == "original":
            row["source_suite"] = spec["source_suite"]
        else:
            row["site"] = spec["site"]
        if name in ("rules", "transfer", "blind", "order", "spatial", "grammar", "boundary", "math"):
            if name == "rules":
                from ..v7.sealed.verifier import predicate, satisfies
            elif name == "transfer":
                from ..v8.sealed.verifier import predicate, satisfies
            elif name == "blind":
                from ..lab.blind.verifier import predicate, satisfies
            elif name == "order":
                from ..v9.sealed.verifier import predicate, satisfies
            elif name == "spatial":
                from ..v10.sealed.verifier import predicate, satisfies
            elif name == "grammar":
                from ..v11.sealed.verifier import predicate, satisfies
            elif name == "boundary":
                from ..v17.sealed.verifier import predicate, satisfies
            else:
                from .sealed.verifier import predicate, satisfies
            obs = row["trace"][0]["obs"]
            assert predicate(spec["rule"], obs) is spec["truth"], (profile, spec["id"], "wrong condition")
            assert satisfies(spec["rule"], spec["group"], spec["alternatives"], obs, spec["target"]["state"]), (
                profile, spec["id"], "wrong endpoint"
            )
            for key in ("rule", "pair", "slot", "truth"):
                row[key] = spec[key]
            if name in ("blind", "order", "spatial", "grammar", "boundary", "math"):
                for key in ("job", "other", "novel"):
                    row[key] = spec[key]
            if name in ("order", "spatial", "grammar", "boundary", "math"):
                yes, no = spec["alternatives"]
                check_task(spec, row)
                assert yes != no and spec["assignment"] in (1,2)
                assert spec["order"] in ("positive-first","negative-first")
                for key in ("assignment", "order", "binding", "alternatives"):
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
        result["benchmark_sha256"] = digest(BENCHMARKS_BY_SUITE[name])
    return result


def _replay_world(folder, index, spec):
    # Each process owns its encoder and model states. No world or job is
    # launched here. Only the archived ledger and its recorded scores are read.
    return world(folder / f"world-{index}", spec, index, policies(PROFILES), archived=True)


def scored_worlds(run_id, folder, specs, archive, replay, workers):
    if workers > 1:
        if archive or not replay:
            raise ValueError("Parallel verification is only available for archived replay")
        # Spawn avoids inheriting Torch thread pools. map preserves world order.
        with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn")) as pool:
            yield from pool.map(_replay_world, repeat(folder), WORLDS, specs)
        return
    models = policies(PROFILES) if replay else None
    for i in WORLDS:
        dest = folder / f"world-{i}"
        src = runtime(run_id, i) if archive else dest
        yield world(src, specs[i], i, models, archived=not archive, dest=dest if archive else None)


def validate_all(run_id, folder, archive, replay, workers=1):
    sources = datasets()
    assert digest(TRANSFER.with_name("manifest.json")) == TRANSFER_MANIFEST
    specs = partition(sources)
    records = {p: {} for p in [*PROFILES, "reference"]}
    sessions = set()
    for scored in scored_worlds(run_id, folder, specs, archive, replay, workers):
        for profile, episodes in scored.items():
            for row in episodes:
                key = (row["archive"], row["session"])
                assert key not in sessions and row["id"] not in records[profile]
                sessions.add(key)
                records[profile][row["id"]] = row
    retries(run_id, folder, specs, archive)
    assert len(sessions) == 3 * 2327 + 4 * 256
    total = 0
    for name, source in sources.items():
        for profile, items in records.items():
            if profile == "reference" and name != "math":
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


def collect(run_id="v26live", archive=False, replay=False, check_world=None, workers=1):
    if not __debug__:
        raise RuntimeError("Audit requires Python assertions")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,42}", run_id):
        raise ValueError("Invalid run ID")
    if not 1 <= workers <= len(WORLDS):
        raise ValueError("Invalid replay worker count")
    if workers > 1 and (not replay or archive or check_world is not None):
        raise ValueError("Use --workers with --replay on a completed archive")
    if check_world is not None:
        spec = specifications(check_world == 6)[check_world]
        world(runtime(run_id, check_world), spec, check_world)
        return
    folder = RESULTS / run_id
    if not archive:
        return validate_all(run_id, folder, False, replay, workers)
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
    parser.add_argument("run_id", nargs="?", default="v26live")
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--check-world", type=int, choices=WORLDS)
    parser.add_argument("--workers", type=int, default=1, choices=range(1, len(WORLDS)+1),
                        help="Independent archived replay processes, one world per job")
    collect(**vars(parser.parse_args()))
