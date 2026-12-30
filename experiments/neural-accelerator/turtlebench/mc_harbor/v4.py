"""Single-policy live tasks, provenance, archive creation and offline verification."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from ..beacon.case import case
from ..scenes import dataset
from ..world import ACTIONS, compact
from .collect import read, validated
from .extra import extra_groups, signature

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
RESULTS = HERE / "results"
NAMES = ("build-v4", "general-1", "general-2")
CONTROL = "control-v4"


def control():
    fixture = dict(case()["fixture"], goal="Only rotate to the left once and stop. Leave the inventory and the ground untouched.")
    state = dict(pos=[0, 0, 0], facing="west", fuel=fixture["fuel"], slot=1, items=fixture["items"],
                 blocks=[], entities=[], chests=[])
    return dict(id="same-hardware-turn", family="turn-only", group="control", fixture=fixture,
                target=dict(state=state, allowed=[]))


def suites():
    beacon = dict(case(), group="construction")
    regular = [dict(row, group="regular") for row in dataset("test")]
    cases = {NAMES[0]: ([beacon], ["v4"])}
    for i, (additional, _) in enumerate(extra_groups().values()):
        rows = regular[i::2] + [dict(row, group=group_from(row)) for row in additional]
        assert len(rows) == 159
        cases[NAMES[i+1]] = rows, ["v4"]
    unique = [r for rows, _ in cases.values() for r in rows]
    assert len({r["id"] for r in unique}) == len({signature(r, "v4") for r in unique}) == 319
    cases[CONTROL] = [control()], ["v4"]
    return cases


def group_from(row):
    return row["source"].split("/")[-1]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def sources():
    # Capture these before the policy is loaded and check again at shutdown.
    paths = [BENCH / p for p in (
        "unified.py", "adapter.py", "tact_engine.py", "world.py", "live_eval.py",
        "models/unified.npz", "models/unified.json", "live/startup.lua", "live/client.py",
        "mc_harbor/v4_agent.py", "mc_harbor/agent.py", "mc_harbor/grade.py", "beacon/case.py")]
    return {str(p.relative_to(BENCH)): digest(p) for p in paths}


def verify_run(run):
    issues = ("reading mismatch", "command mismatch", "session or nonce", "case order",
              "starting ", "wrong world", "unmatched commands")
    assert not any(s.startswith(issues) for s in run["errors"]), (run["id"], run["errors"])
    assert run["trace"]
    for event in run["trace"]:
        logits = event["scores"]
        assert len(logits) == len(ACTIONS) and all(math.isfinite(x) for x in logits)
        assert len(event["features"]) == 197 and set(event["features"]) <= {0, 1}
        top = max(logits)
        assert event["action"] == ACTIONS[logits.index(top)]
        assert abs(event["confidence"] - 1/sum(math.exp(x-top) for x in logits)) < 1e-5
        assert event["request"] == run["fixture"]["goal"]


def check_server(folder, fast):
    test = ET.parse(folder / "gametest.xml")
    cases = test.findall(".//testcase")
    assert len(cases) == 1 and cases[0].get("name") == "livebench.episodes"
    assert not test.findall(".//failure") and not test.findall(".//error")
    assert (folder / "tick_ms").exists() == fast
    if fast:
        assert int((folder / "tick_ms").read_text()) == 5
        assert "Set the target tick rate to 200.0 per second" in (folder / "run.log").read_text()


def check_targets(sha, suite, spec):
    rows, profiles = spec
    targets = [{k: r[k] for k in ("id", "family", "fixture", "target", "flexible") if k in r}
               for r in rows]
    expected = (compact(dict(profiles=profiles, cases=targets))+"\n").encode()
    assert sha[suite+"/targets.json"] == sha256(expected).hexdigest()
    for file in (BENCH / "world.py", BENCH / "beacon/case.py", HERE / "grade.py"):
        assert sha[suite+"/"+file.name] == digest(file)


def output_dir(root, i):
    return root + (f"-{i}" if i else "")


def process(root, i, archived):
    name = output_dir(root, i)
    dest = RESULTS / name
    src = dest if archived else BENCH.parent / "deps" / ("mc-harbor-"+name)
    if not archived and dest.exists():
        raise FileExistsError(dest)
    check_server(src, bool(i))
    expected = (NAMES[i],) if i else (NAMES[0], CONTROL)
    tasks = suites()
    summaries, trials, used = {}, {}, set()
    hashes = read(src/"sha256.json") if archived else {}
    if not archived:
        for path in [src / "startup.lua", *sorted((src/"mods").glob("*.jar"))]:
            hashes[path.name] = digest(path)
    assert hashes["startup.lua"] == digest(BENCH / "live/startup.lua")
    assert hashes["neural.jar"] == digest(BENCH / "speed/mods/neural.jar")
    assert hashes["bench-fast.jar" if i else "bench.jar"] == digest(HERE / ("bench-fast.jar" if i else "bench.jar"))
    for suite in expected:
        task = tasks[suite]
        job = (src if archived else src / "jobs") / suite
        trial, checked = validated(suite, job, src / "ledger", task, archived=archived)
        assert read(trial / ("trial.json" if archived else "result.json"))["task_name"] == suite
        recorded = read(trial / ("model.json" if archived else "agent/model.json"))
        assert recorded == sources(), "Model or deployment changed since trial"
        if not archived:
            for path in sorted((src/"tasks"/suite/"tests").glob("*")):
                if path.is_file():
                    hashes[suite+"/"+path.name] = digest(path)
        check_targets(hashes, suite, task)
        for spec, episode in zip(task[0], checked["v4"], strict=True):
            assert episode["session"] not in used
            used.add(episode["session"])
            assert episode["fixture"] == spec["fixture"] and episode["id"] == spec["id"]
            verify_run(episode)
            episode.update(archive=name, suite=suite, group=spec["group"])
        summaries[suite] = checked
        trials[suite] = trial
    assert {f"{s}.jsonl" for s in used} == {f.name for f in (src/"ledger").glob("*.jsonl")}
    if archived:
        assert summaries == read(dest/"summary.json")
        return summaries
    dest.mkdir(parents=True)
    for path in ("run.log", "gametest.xml", "tick_ms"):
        if (src/path).exists():
            shutil.copy2(src/path, dest/path)
    shutil.copytree(src / "ledger", dest / "ledger")
    for suite, trial in trials.items():
        part = dest / suite
        part.mkdir()
        shutil.copy2(trial.parent/"result.json", part/"job.json")
        shutil.copy2(trial/"result.json", part/"trial.json")
        for filename in ("agent/model.json", "agent/submission.json", "verifier/outcomes.json",
                         "verifier/reward.json", "verifier/test-stdout.txt"):
            shutil.copy2(trial/filename, part)
    (dest / "summary.json").write_text(compact(summaries)+"\n")
    (dest / "sha256.json").write_text(json.dumps(hashes, indent=2)+"\n")
    return summaries


def aggregate(root, check, replay):
    archives = [process(root, i, True) for i in range(3)]
    rows = [r for i, suite in enumerate(NAMES) for r in archives[i][suite]["v4"]]
    test = archives[0][CONTROL]["v4"][0]
    assert len(rows) == len({r["id"] for r in rows}) == 319
    assert len({(r["archive"], r["session"]) for r in [*rows, test]}) == 320
    initial = rows[0]
    assert initial["family"] == "beacon-build" and initial["trace"][0]["obs"] == test["trace"][0]["obs"]
    assert initial["fixture"] == dict(test["fixture"], goal=initial["fixture"]["goal"])
    # A valid alternative route can receive the world reward. Also report the
    # exact language control separately, without changing Harbor's verdict.
    control_match = [s["action"] for s in test["trace"]] == ["turnLeft", "stop"]
    if replay:
        from ..unified import Policy, features
        agent = Policy()
        count = 0
        for row in [*rows, test]:
            for event in row["trace"]:
                obs, goal = event["obs"], event["request"]
                assert features(obs) == event["features"]
                logits = agent.logits([(goal, obs)])[0].tolist()
                assert all(math.isclose(a, b, abs_tol=2e-5, rel_tol=2e-5)
                           for a, b in zip(logits, event["scores"], strict=True))
                assert ACTIONS[logits.index(max(logits))] == event["action"]
                count += 1
        print(f"Reproduced {count} decisions from the checkpoint")
    def stats(cases):
        return dict(passed=sum(r["success"] for r in cases), cases=len(cases),
                    decisions=sum(r["decisions"] for r in cases), calls=sum(r["calls"] for r in cases))
    metrics = {"all": stats(rows)}
    for key in ("construction", "regular", "blind", "intent", "reserve", "stress"):
        metrics[key] = stats([r for r in rows if r["group"] == key])
    assert [v["cases"] for v in metrics.values()] == [319, 1, 102, 102, 18, 36, 60]
    combined = dict(profile="v4", actions=ACTIONS, score_type="logits", metrics=metrics,
                    checkpoint_sha256=sources()["models/unified.npz"], cases=rows,
                    control=test, control_matches_expected=control_match)
    output = RESULTS / root
    if check:
        assert combined == read(output/"combined.json")
    else:
        with (output/"combined.json").open("x") as file:
            file.write(compact(combined)+"\n")
        with (output/"sessions.csv").open("x") as file:
            fields = ["group", "archive", "session", "suite", "id", "family", "success",
                      "decisions", "calls", "setup_ms", "elapsed_ms", "settling_ms", "errors"]
            writer = csv.DictWriter(file, fields)
            writer.writeheader()
            for row in [*rows, test]:
                record = {k: row[k] for k in fields}
                record["errors"] = ", ".join(row["errors"])
                writer.writerow(record)
    print(json.dumps(metrics))
    print("Control", test["success"], "exact sequence", control_match)


def main():
    if not __debug__:
        raise RuntimeError("Omit Python's -O flag during auditing.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--collect", type=int, choices=(0, 1, 2))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--replay", action="store_true")
    opts = parser.parse_args()
    if not opts.name.replace("-", "").replace("_", "").isalnum():
        parser.error("Expected a run ID")
    if opts.collect is not None:
        process(opts.name, opts.collect, False)
        process(opts.name, opts.collect, True)
    else:
        aggregate(opts.name, opts.check, opts.replay)


if __name__ == "__main__":
    main()
