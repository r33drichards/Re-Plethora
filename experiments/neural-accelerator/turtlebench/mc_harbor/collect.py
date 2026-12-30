"""Archive genuine Harbor trials and cross-check Docker decisions against Java's ledger."""
import csv
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET

from .build import groups
from ..world import compact

HERE = Path(__file__).resolve().parent
# The exact verifier modules also run as standalone files inside Harbor's Python container.
sys.path[:0] = [str(HERE.parent / "beacon"), str(HERE.parent)]
from .grade import verify_case
del sys.path[:2]


def read(file):
    return json.loads(file.read_text())


def validated(suite, job, ledger, spec, *, archived=False):
    rows, profiles = spec
    trial = job if archived else next(job.glob(suite + "__*"))
    run = read(trial / ("trial.json" if archived else "result.json"))
    rewards = read(trial / ("reward.json" if archived else "verifier/reward.json"))
    assert run["reward_valid"] and not run["exception_info"]
    assert run["verifier_result"]["rewards"] == rewards
    assert read(job / ("job.json" if archived else "result.json"))["stats"]["n_errored_trials"] == 0
    submissions = read(trial / ("submission.json" if archived else "agent/submission.json"))
    verdicts = read(trial / ("outcomes.json" if archived else "verifier/outcomes.json"))
    assert set(profiles) == set(submissions) == set(rewards) == set(verdicts)
    results = {}
    for profile in profiles:
        runs = results[profile] = []
        for row, submission, outcome in zip(rows, submissions[profile], verdicts[profile], strict=True):
            session = submission["session"]
            assert type(session) is int and session > 0
            rows_file = ledger / f"{session}.jsonl"
            records = [json.loads(line) for line in rows_file.read_text().splitlines()]
            assert verify_case(row, profile, submission, records) == outcome
            assert not verify_case(row, profile, dict(submission, trace=[]), records)["success"]
            if outcome["success"] and row["family"] == "beacon-build":
                dark = deepcopy(records)
                for block in dark[-1]["response"]["after"]["blocks"]:
                    if block["name"] == "minecraft:beacon":
                        block["beacon_levels"] = 0
                assert "beacon not activated" in verify_case(row, profile, submission, dark)["errors"]
            runs.append(dict(**{k: row[k] for k in ("family", "fixture")}, **(submission | outcome)))
        n = sum(r["success"] for r in runs)
        assert rewards[profile] == n/len(runs)
        print(suite, profile, n, "/", len(runs))
    return trial, results


def main():
    if not __debug__:
        raise RuntimeError("Audit requires Python assertions. Omit -O.")
    archived = len(sys.argv) == 3 and sys.argv[1] == "--audit"
    src = Path(sys.argv[2] if archived else os.environ["TB_MC_ROOT"]).resolve()
    test = ET.parse(src / "gametest.xml")
    assert test.find(".//testcase[@name='livebench.episodes']") is not None
    assert not test.findall(".//failure") and not test.findall(".//error")
    dest = HERE / "results" / src.name.removeprefix("mc-harbor-")
    if not archived and dest.exists():
        raise FileExistsError(f"Prior results at {dest}")
    summary = {}
    trials = {}
    flat = []
    job_root = src if archived else src / "jobs"
    for suite, spec in groups(extended=any(job_root.glob("extra*"))).items():
        job = src / suite if archived else src / "jobs" / suite
        if not job.exists():
            continue
        trial, runs = validated(suite, job, src / "ledger", spec, archived=archived)
        summary[suite], trials[suite] = runs, trial
        for profile, episodes in runs.items():
            for row in episodes:
                entry = dict(suite=suite, profile=profile)
                for key in ("id", "family", "session", "success", "decisions", "calls",
                            "setup_ms", "elapsed_ms", "settling_ms"):
                    entry[key] = row[key]
                entry["errors"] = ", ".join(row["errors"])
                flat.append(entry)
    assert flat and len(flat) == len({r["session"] for r in flat})
    if archived:
        assert read(src / "summary.json") == summary
        print(f"Verified {len(flat)} sessions")
        return
    (dest / "ledger").mkdir(parents=True)
    for name in ("gametest.xml", "run.log"):
        shutil.copy2(src / name, dest / name)
    if (src / "tick_ms").exists():
        shutil.copy2(src / "tick_ms", dest / "tick_ms")
    for row in flat:
        shutil.copy2(src / "ledger" / f"{row['session']}.jsonl", dest / "ledger")
    for name, trial in trials.items():
        part = dest / name
        part.mkdir()
        shutil.copy2(trial.parent / "result.json", part / "job.json")
        shutil.copy2(trial / "result.json", part / "trial.json")
        for f in ("agent/submission.json", "verifier/outcomes.json", "verifier/reward.json",
                  "verifier/test-stdout.txt"):
            if (trial / f).exists():
                shutil.copy2(trial / f, part)
    files = [src / "startup.lua", *sorted((src / "mods").glob("*.jar")),
             HERE.parent / "models/calibrated.npz", HERE.parent / "beacon/builder.npz"]
    manifest = {file.name: sha256(file.read_bytes()).hexdigest() for file in files}
    for name in trials:
        for file in sorted((src / "tasks" / name / "tests").glob("*")):
            if file.is_file():
                manifest[f"{name}/tests/{file.name}"] = sha256(file.read_bytes()).hexdigest()
    (dest / "sha256.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (dest / "summary.json").write_text(compact(summary) + "\n")
    with (dest / "sessions.csv").open("w") as f:
        writer = csv.DictWriter(f, list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)
    print(dest)


if __name__ == "__main__":
    main()
