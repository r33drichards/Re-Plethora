"""Archive and cross-check the strict JSON agent against independent server ledgers."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil

from .build import HERE, BENCH, NAMES, CONTROL, suites, sources, targets
from .verify import checked
from ..mc_harbor.v4 import read, digest, check_server, output_dir
from ..world import compact, ACTIONS
from ..primitive import SCHEMA

RESULTS = HERE / "results"


def trial_results(src, name, spec, archived):
    job = src/name if archived else src/"jobs"/name
    if archived:
        trial = job
    else:
        trial, = job.glob(name+"__*")
    agent = trial if archived else trial/"agent"
    verifier = trial if archived else trial/"verifier"
    job_result = read(job/("job.json" if archived else "result.json"))
    result = read(trial/("trial.json" if archived else "result.json"))
    assert job_result["stats"]["n_completed_trials"] == job_result["n_total_trials"] == 1
    assert not job_result["stats"]["n_errored_trials"] and not result["exception_info"]
    assert result["task_name"] == name and result["reward_valid"]
    assert read(agent/"model.json") == sources()
    assert (agent/"schema.txt").read_text() == SCHEMA
    upstream = read(agent/"upstream.json")
    submission = read(agent/"submission.json")["json"]
    outcomes = read(verifier/"outcomes.json")["json"]
    runs = []
    for row, submitted, outcome in zip(spec[0], submission, outcomes, strict=True):
        session = submitted["session"]
        assert type(session) is int and session > 0
        records = [json.loads(line) for line in (src/"ledger"/f"{session}.jsonl").read_text().splitlines()]
        assert checked(row, submitted, records) == outcome
        assert submitted["id"] == row["id"]
        for event in submitted["trace"]:
            assert isinstance(event["raw"], str)
            assert len(event["input_ids"]) <= 256 and len(event["output_ids"]) <= 96
            assert event["eos"] or len(event["output_ids"]) == 96
        runs.append(dict(**(submitted | outcome), family=row["family"], fixture=row["fixture"],
                         group=row["group"], suite=name))
    score = {"json": sum(r["success"] for r in runs)/len(runs)}
    assert score == result["verifier_result"]["rewards"] == read(verifier/"reward.json")
    print(name, sum(r["success"] for r in runs), "/", len(runs), Counter(r["termination"] for r in runs))
    return trial, runs, upstream


def process(root, i, archived):
    name = output_dir(root, i)
    dest = RESULTS / name
    src = dest if archived else BENCH.parent / "deps" / ("mc-harbor-"+name)
    if not archived and dest.exists():
        raise FileExistsError(dest)
    check_server(src, bool(i))
    hashes = read(src/"sha256.json") if archived else {
        p.name: digest(p) for p in [src/"startup.lua", *sorted((src/"mods").glob("*.jar"))]}
    observer = "bench-fast.jar" if i else "bench.jar"
    assert hashes[observer] == digest(BENCH/"mc_harbor"/observer)
    assert hashes["neural.jar"] == digest(BENCH/"speed/mods/neural.jar")
    assert hashes["startup.lua"] == digest(BENCH/"live/startup.lua")
    expected = (NAMES[i],) if i else (NAMES[0], CONTROL)
    tasks = suites()
    summaries, trials, used = {}, {}, set()
    upstream = None
    for suite in expected:
        task = tasks[suite]
        if not archived:
            for path in sorted((src/"tasks"/suite/"tests").glob("*")):
                if path.is_file():
                    hashes[suite+"/"+path.name] = digest(path)
        assert hashes[suite+"/targets.json"] == sha256(targets(task).encode()).hexdigest()
        for file in (BENCH/"world.py", BENCH/"beacon/case.py", BENCH/"mc_harbor/grade.py",
                     BENCH/"primitive.py", HERE/"verify.py"):
            assert hashes[suite+"/"+file.name] == digest(file)
        trial, runs, model = trial_results(src, suite, task, archived)
        assert upstream is None or model == upstream
        upstream = model
        for r in runs:
            assert r["session"] not in used
            used.add(r["session"])
            r["archive"] = name
        summaries[suite] = {"json": runs}
        trials[suite] = trial
    assert {f"{s}.jsonl" for s in used} == {f.name for f in (src/"ledger").glob("*.jsonl")}
    if archived:
        assert summaries == read(dest/"summary.json")
        return summaries, upstream
    dest.mkdir(parents=True)
    for path in ("run.log", "gametest.xml", "tick_ms"):
        if (src/path).exists():
            shutil.copy2(src/path, dest/path)
    shutil.copytree(src/"ledger", dest/"ledger")
    for suite, trial in trials.items():
        part = dest/suite
        part.mkdir()
        shutil.copy2(trial.parent/"result.json", part/"job.json")
        shutil.copy2(trial/"result.json", part/"trial.json")
        for filename in ("agent/model.json", "agent/schema.txt", "agent/upstream.json", "agent/submission.json",
                         "verifier/outcomes.json", "verifier/reward.json", "verifier/test-stdout.txt"):
            shutil.copy2(trial/filename, part)
    (dest/"summary.json").write_text(compact(summaries)+"\n")
    (dest/"sha256.json").write_text(json.dumps(hashes, indent=2)+"\n")
    return summaries, upstream


def token_check(rows, upstream, replay):
    from ..tact_engine import BPE, EOS, PINS, MODEL, REVISION
    from ..json_policy import JsonPolicy, detokenize, INPUT_LIMIT, OUTPUT_LIMIT
    assert upstream["revision"] == REVISION
    assert upstream["weights_sha256"] == PINS[MODEL/"tact.safetensors"]
    assert upstream["tokenizer_sha256"] == PINS[MODEL/"tokenizer.json"]
    tokenizer = BPE()
    assert list(tokenizer.schema(SCHEMA)) == upstream["schema_ids"]
    policy = JsonPolicy() if replay else None
    count = 0
    for row in rows:
        for event in row["trace"]:
            tokens = tokenizer.request(event["request"])
            assert list(tokens[:INPUT_LIMIT]) == event["input_ids"]
            assert event["truncated"] == (len(tokens) > INPUT_LIMIT)
            ids = event["output_ids"]
            assert EOS not in ids and len(ids) + int(event["eos"]) <= OUTPUT_LIMIT
            assert detokenize(tokenizer.pieces, ids) == event["raw"]
            if policy:
                generated = policy.generate(row["fixture"]["goal"], event["obs"])
                assert all(event[k] == v for k, v in generated.items()), row["id"]
            count += 1
    print("Full generation replay" if replay else "Token checks", count, "decisions")


def stats(rows):
    events = [e for r in rows for e in r["trace"]]
    return dict(passed=sum(r["success"] for r in rows), cases=len(rows),
                decisions=len(events), calls=sum(r["calls"] for r in rows),
                terminations=dict(Counter(r["termination"] for r in rows)),
                rejected=dict(Counter(e["error"] for e in events if e["error"])),
                failed_calls=sum(e["dispatched"] and not e["ok"] for e in events),
                truncated=sum(e["truncated"] for e in events), no_eos=sum(not e["eos"] for e in events),
                input_tokens=sum(len(e["input_ids"]) for e in events),
                output_tokens=sum(len(e["output_ids"]) for e in events))


def aggregate(opts):
    archives = [process(opts.name, i, True) for i in range(3)]
    upstream = archives[0][1]
    assert all(data == upstream for _, data in archives)
    rows = [r for i, suite in enumerate(NAMES) for r in archives[i][0][suite]["json"]]
    test = archives[0][0][CONTROL]["json"][0]
    assert len(rows) == len({r["id"] for r in rows}) == 319
    assert len({(r["archive"], r["session"]) for r in [*rows, test]}) == 320
    assert rows[0]["trace"][0]["obs"] == test["trace"][0]["obs"]
    assert rows[0]["fixture"] == dict(test["fixture"], goal=rows[0]["fixture"]["goal"])
    if opts.tokens or opts.replay:
        token_check([*rows, test], upstream, opts.replay)
    if opts.match:
        other = read(opts.match)
        assert other["profile"] == "v4"
        identical = 0
        for r, alt in zip([*rows, test], [*other["cases"], other["control"]], strict=True):
            assert all(r[k] == alt[k] for k in ("id", "family", "fixture", "group")), r["id"]
            identical += r["trace"][0]["obs"] == alt["trace"][0]["obs"]
        print("Matched all 320 starting fixtures and goals.", identical, "identical initial readings.")
    metrics = {"all": stats(rows)}
    for key in ("construction", "regular", "blind", "intent", "reserve", "stress"):
        metrics[key] = stats([r for r in rows if r["group"] == key])
    assert [v["cases"] for v in metrics.values()] == [319, 1, 102, 102, 18, 36, 60]
    combined = dict(profile="json", actions=ACTIONS, schema=SCHEMA, metrics=metrics,
                    upstream=upstream, cases=rows, control=test,
                    control_matches_expected=[s["action"] for s in test["trace"]] == ["turnLeft", "stop"])
    output = RESULTS / opts.name
    if opts.check:
        assert combined == read(output/"combined.json")
    else:
        with (output/"combined.json").open("x") as f:
            f.write(compact(combined)+"\n")
        with (output/"sessions.csv").open("x") as f:
            fields = ["group", "archive", "session", "suite", "id", "family", "success", "termination",
                      "decisions", "calls", "setup_ms", "elapsed_ms", "settling_ms", "errors"]
            table = csv.DictWriter(f, fields)
            table.writeheader()
            for row in [*rows, test]:
                record = {k: row[k] for k in fields}
                record["errors"] = ", ".join(row["errors"])
                table.writerow(record)
    print(json.dumps(metrics))
    print("Control", test["success"], "exact sequence", combined["control_matches_expected"])


def main():
    if not __debug__:
        raise RuntimeError("Audit requires assertions. Omit -O.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--collect", type=int, choices=(0, 1, 2))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--tokens", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--match", type=Path, help="Optional V4 combined.json to match case by case")
    args = parser.parse_args()
    if not args.name.replace("-", "").replace("_", "").isalnum():
        parser.error("Expected a run ID")
    if args.collect is not None:
        process(args.name, args.collect, False)
        process(args.name, args.collect, True)
    else:
        aggregate(args)


if __name__ == "__main__":
    main()
