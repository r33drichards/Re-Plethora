"""Collect Harbor outputs and independently replay the supervised JSON profile."""
import argparse
import csv
import json
import shutil
from hashlib import sha256
from pathlib import Path

from ..json_harbor import build
from ..json_harbor.collect import stats
from ..json_harbor.verify import checked
from ..mc_harbor.v4 import read, digest, check_server, output_dir
from ..primitive import SCHEMA
from ..world import compact, ACTIONS
from .agent import HERE, metadata, sources

RESULTS = HERE / "results"
BENCH = HERE.parent


def archive(base, i, save=False):
    name = output_dir(base, i)
    destination = RESULTS/name
    root = BENCH.parent/"deps"/("mc-harbor-"+name) if save else destination
    if save and destination.exists():
        raise FileExistsError(destination)
    check_server(root, bool(i))
    tasks = build.suites()
    suites = (build.NAMES[i],) if i else (build.NAMES[0], build.CONTROL)
    model = sources()
    meta = read(BENCH/"models/json_sft.json")
    for filename, ref in meta["sha256"].items():
        path = ("training_data/" if filename == "v4.jsonl" else "models/")+filename
        assert model[path] == ref
    copies = {}
    hashes = {p.name: digest(p) for p in [root/"startup.lua", *sorted((root/"mods").glob("*.jar"))]} if save else read(root/"sha256.json")
    observer = "bench-fast.jar" if i else "bench.jar"
    assert hashes[observer] == digest(BENCH/"mc_harbor"/observer)
    assert hashes["neural.jar"] == digest(BENCH/"speed/mods/neural.jar")
    assert hashes["startup.lua"] == digest(BENCH/"live/startup.lua")
    upstream, used, summary = None, set(), {}
    for suite in suites:
        spec = tasks[suite]
        if save:
            hashes.update({suite+"/"+p.name: digest(p) for p in (root/"tasks"/suite/"tests").iterdir() if p.is_file()})
        assert hashes[suite+"/targets.json"] == sha256(build.targets(spec).encode()).hexdigest()
        for file in (BENCH/"world.py", BENCH/"beacon/case.py", BENCH/"mc_harbor/grade.py",
                     BENCH/"primitive.py", build.HERE/"verify.py"):
            assert hashes[suite+"/"+file.name] == digest(file)
        job = root/"jobs"/suite if save else root/suite
        if save:
            trial, = job.glob(suite+"__*")
            files = {"job.json": job/"result.json", "trial.json": trial/"result.json"}
            for folder, entries in (("agent", ("model.json", "schema.txt", "upstream.json", "submission.json")),
                                    ("verifier", ("outcomes.json", "reward.json", "test-stdout.txt"))):
                files.update({file: trial/folder/file for file in entries})
            copies[suite] = files
        else:
            files = {p.name: p for p in job.iterdir()}
        status, result = read(files["job.json"]), read(files["trial.json"])
        assert status["n_total_trials"] == status["stats"]["n_completed_trials"] == 1
        assert not status["stats"]["n_errored_trials"] and not result["exception_info"]
        assert result["task_name"] == suite and result["reward_valid"]
        assert read(files["model.json"]) == model
        assert files["schema.txt"].read_text() == SCHEMA
        origin = read(files["upstream.json"])
        assert upstream is None or origin == upstream
        upstream = origin
        assert not origin["schema_used"] and origin["sft_sha256"] == model["models/json_sft.npz"]
        assert origin["unified_sha256"] == model["models/unified.npz"]
        runs = []
        for row, run, grade in zip(spec[0], read(files["submission.json"])["json"],
                                   read(files["outcomes.json"])["json"], strict=True):
            session = run["session"]
            assert type(session) is int and session > 0 and session not in used
            used.add(session)
            ledger = root/"ledger"/f"{session}.jsonl"
            assert checked(row, run, [json.loads(line) for line in ledger.read_text().splitlines()]) == grade
            assert run["id"] == row["id"]
            for event in run["trace"]:
                assert len(event["features"]) == 197 and set(event["features"]) <= {0, 1}
                assert len(event["input_ids"]) <= 256 and set(event["output_ids"]) <= set(meta["tokens"])
                assert len(event["output_ids"]) + int(event["eos"]) <= meta["positions"]
                assert event["eos"] or len(event["output_ids"]) == meta["positions"]
            runs.append(dict(run | grade, family=row["family"], fixture=row["fixture"], group=row["group"],
                             suite=suite, archive=name))
        reward = {"json": sum(r["success"] for r in runs)/len(runs)}
        assert reward == result["verifier_result"]["rewards"] == read(files["reward.json"])
        print(name, suite, sum(r["success"] for r in runs), "/", len(runs))
        summary[suite] = {"json": runs}
    assert used == {int(p.stem) for p in (root/"ledger").glob("*.jsonl")}
    if save:
        destination.mkdir(parents=True)
        for file in ("run.log", "gametest.xml", "tick_ms"):
            if (root/file).exists():
                shutil.copy2(root/file, destination/file)
        shutil.copytree(root/"ledger", destination/"ledger")
        for suite, mapping in copies.items():
            (destination/suite).mkdir()
            for filename, source in mapping.items():
                shutil.copy2(source, destination/suite/filename)
        (destination/"summary.json").write_text(compact(summary)+"\n")
        (destination/"sha256.json").write_text(json.dumps(hashes, indent=2)+"\n")
    else:
        assert read(destination/"summary.json") == summary
    return summary, upstream


def replay(rows, upstream):
    from ..json_sft import Policy
    from ..json_policy import detokenize
    from ..tact_engine import EOS
    policy = Policy()
    tokenizer = policy.engine.tokenizer
    assert upstream == metadata(sources(), tokenizer)
    n = 0
    for row in rows:
        goal = row["fixture"]["goal"]
        for event in row["trace"]:
            assert list(tokenizer.request(goal)[:256]) == event["input_ids"]
            assert EOS not in event["output_ids"]
            assert event["raw"] == detokenize(tokenizer.pieces, event["output_ids"])
            assert all(event[k] == v for k, v in policy.generate(goal, event["obs"]).items()), row["id"]
            n += 1
    print(n, "matching SFT predictions")


def main():
    if not __debug__:
        raise RuntimeError("Audit requires assertions. Omit -O.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--collect", type=int, choices=(0, 1, 2))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--match", type=Path, help="V4 combined.json to compare")
    args = parser.parse_args()
    if not args.name.replace("-", "").replace("_", "").isalnum():
        parser.error("Expected a run ID")
    if args.collect is not None:
        archive(args.name, args.collect, save=True)
        archive(args.name, args.collect)
        return
    batches = [archive(args.name, i) for i in range(3)]
    upstream = batches[0][1]
    assert all(data == upstream for _, data in batches)
    rows = [r for i, suite in enumerate(build.NAMES) for r in batches[i][0][suite]["json"]]
    control = batches[0][0][build.CONTROL]["json"][0]
    assert len(rows) == len({r["id"] for r in rows}) == 319
    assert len({(r["archive"], r["session"]) for r in [*rows, control]}) == 320
    assert rows[0]["trace"][0]["obs"] == control["trace"][0]["obs"]
    assert rows[0]["fixture"] == dict(control["fixture"], goal=rows[0]["fixture"]["goal"])
    if args.replay:
        replay([*rows, control], upstream)
    if args.match:
        other = read(args.match)
        assert other["profile"] == "v4"
        identical = 0
        for r, alt in zip([*rows, control], [*other["cases"], other["control"]], strict=True):
            assert all(r[k] == alt[k] for k in ("id", "family", "fixture", "group")), r["id"]
            identical += r["trace"][0]["obs"] == alt["trace"][0]["obs"]
        print("Matched 320 starting fixtures and goals.", identical, "identical initial readings.")
    metrics = {"all": stats(rows)}
    for key in ("construction", "regular", "blind", "intent", "reserve", "stress"):
        metrics[key] = stats([r for r in rows if r["group"] == key])
    assert [v["cases"] for v in metrics.values()] == [319, 1, 102, 102, 18, 36, 60]
    combined = dict(profile="sft", actions=ACTIONS, schema=SCHEMA, metrics=metrics, upstream=upstream,
                    cases=rows, control=control, control_matches_expected=[
                        s["action"] for s in control["trace"]] == ["turnLeft", "stop"])
    output = RESULTS/args.name
    if args.check:
        assert combined == read(output/"combined.json")
    else:
        with (output/"combined.json").open("x") as f:
            f.write(compact(combined)+"\n")
        with (output/"sessions.csv").open("x") as f:
            fields = ["group", "archive", "session", "suite", "id", "family", "success", "termination",
                      "decisions", "calls", "setup_ms", "elapsed_ms", "settling_ms", "errors"]
            table = csv.DictWriter(f, fields)
            table.writeheader()
            for row in [*rows, control]:
                table.writerow({k: row[k] if k != "errors" else ", ".join(row[k]) for k in fields})
    print(json.dumps(metrics))
    print("Control", control["success"], "exact sequence", combined["control_matches_expected"])


if __name__ == "__main__":
    main()
