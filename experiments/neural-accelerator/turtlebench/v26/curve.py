"""Post-freeze diagnostic. Run the other unselected readers in two new Minecraft worlds.

Model choice is already fixed. Only the comparison stage reads the main run.
No supplemental sessions are included in the primary test.
"""
import argparse
import asyncio
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

import numpy as np

from ..generalization.full.collect import counts
from ..lab.comparison import groups, paired
from ..live import client
from ..mc_harbor.agent import MinecraftAgent, run_episode
from ..v5.collect import runtime
from ..v9.comparison import assignments, order_stats
from ..world import ACTIONS, compact
from .collect import BENCHMARKS_BY_SUITE, check_task, world
from .comparison import matched_units, math_contrasts, math_groups, math_order, math_stats, profile
from .jobs import (
    BENCH, FIXTURE_FIELDS, FREEZE, PROFILES, RESULTS, SUITE, build, datasets,
    deployment, digest, predict, read, rotation,
)

WORLDS = {5: "boundary", 6: "math"}
FREEZE_HASH = "299d3ad0ad5c413b028a7d63a321b0a24f85664a459ad352b7ac33e9f4f4b6ff"
SEED = 268701


def version_sets(freeze, primary):
    names = [f"v{row['version']}" for row in [freeze["v23"], *freeze["candidates"]]]
    expected = ["v23"] + [f"v{i}" for i in range(26, 25 + len(names))]
    if names != expected or not set(primary) < set(names):
        raise ValueError("Missing or unexpected checkpoint labels")
    return names, {name: f"v26/iterations/{name}.npz" for name in names if name not in primary}


VERSIONS, ITERATIONS = version_sets(read(FREEZE), PROFILES) if FREEZE.exists() else ([], {})
FIELDS = ("group", "site", "rule", "pair", "slot", "truth", "job", "other", "novel",
          "assignment", "order", "binding", "alternatives")


def checksums():
    if not FREEZE.exists() or digest(FREEZE) != FREEZE_HASH:
        raise ValueError("Candidate selection changed")
    freeze = read(FREEZE)
    files = PROFILES | ITERATIONS
    hashes = {f"v{row['version']}": row["weights"] for row in [freeze["v23"], *freeze["candidates"]]}
    if set(hashes) != set(files) or set(hashes) != set(VERSIONS) or set(ITERATIONS) & set(PROFILES):
        raise ValueError("Candidate list changed")
    for version, path in files.items():
        if digest(BENCH / path) != hashes[version]:
            raise ValueError(f"Changed weights for {version}")
    return hashes


def component(index):
    files = ["v26/curve.py", "v26/curve.sh", *ITERATIONS.values()]
    return dict(world=index, suite=WORLDS[index], selection=FREEZE_HASH, checkpoints=checksums(),
                profiles=ITERATIONS, hashes={p: digest(BENCH / p) for p in files})


def specification(index):
    rows = datasets()[WORLDS[index]]
    assert len(rows) == len({r["id"] for r in rows}) == 256
    assert all(not (set(r["fixture"]) - FIXTURE_FIELDS) for r in rows)
    fields = ("id", "family", "fixture", "target", "flexible")
    # "weights" identifies the pinned original deployment for the existing
    # verifier. The only running profiles are the supplemental iterations.
    return dict(weights=PROFILES, iterations=ITERATIONS, profiles=list(ITERATIONS),
                cases=[{k: r[k] for k in fields if k in r} for r in rows])


def prepare(root, index):
    component(index)
    spec = specification(index)
    build(root, spec)
    path = root / "tasks" / SUITE / "instruction.md"
    intro, raw = path.read_text().split("\nCases\n", 1)
    task = json.loads(raw)
    assert task.pop("weights") == PROFILES
    task.update(iterations=ITERATIONS, world=index)
    path.write_text(intro + "\nCases\n" + compact(task) + "\n")


def models():
    from ..tact_engine import TactEngine
    from .policy import Policy

    checksums()
    engine = TactEngine(ACTIONS)
    return {name: Policy(engine=engine, weights=BENCH / path) for name, path in ITERATIONS.items()}


def play(task, output):
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = .003
    index = task["world"]
    assert task["profiles"] == list(ITERATIONS) and task["iterations"] == ITERATIONS
    assert set(task) == {"profiles", "iterations", "world", "cases"}
    base = deployment(PROFILES, index == 6)
    initial = component(index)
    (output / "model.json").write_text(compact(base) + "\n")
    (output / "component.json").write_text(compact(initial) + "\n")
    policies = models()
    runs = {p: [] for p in task["profiles"]}
    with (client.BASE / "agent.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with (client.BASE / "progress.jsonl").open("x") as progress:
            for i, row in enumerate(task["cases"]):
                assert set(row) == {"id", "family", "fixture"}
                for version in rotation(task["profiles"], i):
                    policy = policies[version]
                    policy.reset()
                    episode = run_episode(row, version, lambda goal, obs: predict(policy, goal, obs))
                    runs[version].append(episode)
                    progress.write(compact(dict(id=row["id"], profile=version, session=episode["session"])) + "\n")
                    progress.flush()
    assert base == deployment(PROFILES, index == 6) and initial == component(index)
    (output / "submission.json").write_text(compact(runs) + "\n")


class CurveAgent(MinecraftAgent):
    @staticmethod
    def name():
        return "turtlebench-frozen-iterations"

    async def run(self, instruction, environment, context):
        task = json.loads(instruction.split("\nCases\n", 1)[1])
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(play, task, self.logs_dir)
        await environment.upload_file(self.logs_dir / "submission.json", "/submission.json")


def verify(source, index, *, dest=None, archived=False, policies=None):
    rows = world(source, specification(index), index, policies, archived=archived, dest=dest)
    if archived:
        record = source / "component.json"
    else:
        record, = (source / "jobs" / SUITE).glob("*/agent/component.json")
        if dest is not None:
            shutil.copyfile(record, dest / "component.json")
    assert read(record) == component(index)
    return rows


def combine(name, source, version, cases, sessions):
    if name == "boundary":
        from ..v17.sealed.verifier import predicate, satisfies
    else:
        assert name == "math"
        from .sealed.verifier import predicate, satisfies
    for row, case in zip(source, cases, strict=True):
        assert row["id"] == case["id"]
        key = case["archive"], case["session"]
        assert key not in sessions
        sessions.add(key)
        obs = case["trace"][0]["obs"]
        assert predicate(row["rule"], obs) is row["truth"]
        assert satisfies(row["rule"], row["group"], row["alternatives"], obs, row["target"]["state"])
        check_task(row, case)
        case.update({k: row[k] for k in FIELDS})
    return dict(profile=version, actions=ACTIONS, cases=cases, metrics=counts(cases),
                score_type="logits", checkpoint_sha256=digest(BENCH / ITERATIONS[version]),
                benchmark_sha256=digest(BENCHMARKS_BY_SUITE[name]))


def collect(name, archive):
    target = RESULTS / name
    if archive and target.exists():
        raise FileExistsError(target)
    RESULTS.mkdir(exist_ok=True)
    policies = None if archive else models()
    sources = datasets()
    sessions = set()
    decisions = 0
    with TemporaryDirectory(dir=RESULTS) as tmp:
        folder = Path(tmp) if archive else target
        for index, suite in WORLDS.items():
            dest = folder / f"world-{index}"
            src = runtime(name, index) if archive else dest
            rows = verify(src, index, dest=dest if archive else None, archived=not archive, policies=policies)
            for version in ITERATIONS:
                data = combine(suite, sources[suite], version, rows[version], sessions)
                path = folder / suite / version / "combined.json"
                if archive:
                    path.parent.mkdir(parents=True)
                    path.write_text(compact(data) + "\n")
                else:
                    assert read(path) == data
                decisions += data["metrics"]["decisions"]
                print(suite, version, data["metrics"], flush=True)
        assert len(sessions) == len(ITERATIONS) * 512
        if archive:
            folder.rename(target)
    print(f"Verified {len(sessions)} supplemental sessions and {decisions} decisions. Replay: {not archive}")


def compare_suite(profiles, seed):
    base = profiles["v23"]
    math = any(r["truth"] is None for r in base.values())
    if math:
        _, clusters, twins, units = math_groups(base)
    else:
        _, clusters, twins, _ = groups(base, "blind")
        units = assignments(base)
    result = dict(n=len(base), assignments=len(units), pairs=len(clusters), identical_openings=len(base),
                  models={}, adjacent={}, versus_v26={})
    for model in VERSIONS:
        rows = profiles[model]
        assert rows.keys() == base.keys()
        for key, row in rows.items():
            for k in ("family", "group", "site", "rule", "pair", "slot", "truth", "wanted", "opposite",
                      "assignment", "order", "binding", "alternatives", "novel", "_fixture", "_initial"):
                assert row[k] == base[key][k], (model, key, k)
        stats = math_order(rows, units) if math else order_stats(rows, units)
        result["models"][model] = dict(
            passed=sum(r["success"] for r in rows.values()), complete=stats["complete"],
            both=sum(rows[a]["success"] and rows[b]["success"] for a, b in twins.values()),
            by_group={group: stats["group_complete"].get(group, 0) for group in sorted({r["group"] for r in rows.values()})},
            by_order=stats["passes_by_order"], methods=dict(Counter(r["method"] for r in rows.values())))

        if math:
            result["models"][model]["math"] = math_stats(rows, units)

    def contrast(left, right):
        def solved(rows):
            return {unit for unit, keys in units.items() if all(rows[k]["success"] for k in keys)}

        rng = np.random.default_rng(seed)
        a, b = profiles[left], profiles[right]
        episodes = paired(a, b, clusters, True, rng)
        all_four = matched_units(a, b, units, rng)
        first, second = solved(a), solved(b)
        gained, lost = sorted(second - first), sorted(first - second)
        assert len(gained) == all_four["wins"] and len(lost) == all_four["losses"]
        outcome = dict(before=left, episodes=episodes, all_four=all_four,
                       gained=list(map(list, gained)), lost=list(map(list, lost)),
                       changed_pairs=sorted({pair for pair, _ in gained + lost}))
        if math:
            outcome.update(math_contrasts(a, b, units, rng))
        return outcome

    for left, right in zip(VERSIONS, VERSIONS[1:]):
        result["adjacent"][right] = contrast(left, right)
    for model in VERSIONS[2:]:
        result["versus_v26"][model] = contrast("v26", model)
    return result


def compare(name, primary, check):
    # Only this stage joins against the separately archived main comparison.
    target, main = RESULTS / name, RESULTS / primary
    assert target != main and (main / "comparison.json").is_file()
    freeze = read(FREEZE)
    hashes = checksums()
    manifest = read(main / "comparison.json")
    assert manifest["checkpoints"] == {k: hashes[k] for k in PROFILES}
    sessions = {main: set(), target: set()}
    sources, benchmarks, suites = {}, {}, {}
    for index, suite in WORLDS.items():
        rows = {}
        for model in VERSIONS:
            folder = main if model in PROFILES else target
            file = folder / suite / model / "combined.json"
            sources[f"{suite}/{model}"] = digest(file)
            rows[model] = profile(folder, suite, model, sessions[folder], benchmarks, hashes)
        assert benchmarks[suite] == manifest["benchmarks"][suite] == digest(BENCHMARKS_BY_SUITE[suite])
        suites[suite] = compare_suite(rows, SEED + index)
        for model in PROFILES:
            expected = manifest["suites"][suite]["models"][model]
            metrics = suites[suite]["models"][model]
            assert metrics["passed"] == expected["passed"] and metrics["complete"] == expected["order"]["complete"]
            if suite == "math":
                assert metrics["math"] == expected["math"]
    assert len(sessions[main]) == 1536 and len(sessions[target]) == len(ITERATIONS) * 512
    result = dict(
        note="Descriptive post-freeze curve. Each adjacent contrast resamples whole layout pairs within group. "
             "The supplemental runs were excluded from model selection and the primary comparison.",
        supplemental_sessions=len(sessions[target]), primary_sessions=len(sessions[main]), freeze=FREEZE_HASH,
        seed=SEED, draws=20000, sources=sources, checkpoints=hashes, benchmarks=benchmarks, suites=suites,
        development={f"v{row['version']}": row["dev"]["complete"] for row in [freeze["v23"], *freeze["candidates"]]})
    output = target / "summary.json"
    if not check:
        with output.open("x") as stream:
            stream.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    assert read(output) == result
    for suite, data in suites.items():
        print(suite, {k: (r["passed"], r["complete"]) for k, r in data["models"].items()})


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name", nargs="?", default="v26curve")
    p.add_argument("--primary", default="v26live")
    flags = p.add_mutually_exclusive_group(required=True)
    for option in ("prepare", "verify"):
        flags.add_argument("--" + option, type=int, choices=WORLDS)
    for option in ("archive", "replay", "compare", "check"):
        flags.add_argument("--" + option, action="store_true")
    args = p.parse_args()
    assert all(re.fullmatch(r"[a-zA-Z0-9_-]{1,42}", n) for n in (args.name, args.primary))
    if args.prepare is not None:
        prepare(runtime(args.name, args.prepare), args.prepare)
    elif args.verify is not None:
        verify(runtime(args.name, args.verify), args.verify)
    elif args.compare or args.check:
        compare(args.name, args.primary, args.check)
    else:
        collect(args.name, args.archive)
