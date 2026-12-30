"""Repeat the archived onboard Harbor verdict, including fault injection."""
from copy import deepcopy
from pathlib import Path
import json
import runpy

HERE = Path(__file__).parent
TESTS = HERE / "tasks/return-for-coal/tests"
checker = runpy.run_path(str(TESTS / "check.py"))


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    job = HERE / "results/tb-onboard-fuel"
    trial, = job.glob("return-for-coal__*")
    data = json.loads((trial / "agent/run.json").read_text())
    stock = HERE.parent / "speed/results/baseline"
    baseline = {k: json.loads((stock / k).read_text()) for k in
                ("fixture.json", "payload.json", "before.json", "after.json")}
    for name in ("onboard.jsonl", "sensors.jsonl"):
        baseline[name] = [json.loads(line) for line in (stock / name).read_text().splitlines()]
    assert checker["signatures"](baseline) == json.loads((TESTS / "stock.json").read_text())
    verdict = checker["grade"](data)
    assert verdict["passed"] and verdict == json.loads((trial / "verifier/checks.json").read_text())
    assert json.loads((trial / "verifier/reward.json").read_text()) == {"reward": 1.0}
    assert json.loads((job / "result.json").read_text())["stats"]["n_errored_trials"] == 0
    for fault in ("coal", "finish", "sensors", "actions", "server_transitions", "real_gametest"):
        bad = deepcopy(data)
        if fault == "coal":
            next(r for r in bad["onboard.jsonl"]
                 if r["event"] == "result" and r["action"] == "refuel")["fuel"] = 82
        elif fault == "finish":
            bad["after.json"]["inventory"][0]["count"] -= 1
        elif fault == "sensors":
            bad["sensors.jsonl"].pop()
        elif fault == "actions":
            next(r for r in bad["onboard.jsonl"] if r["event"] == "result")["ok"] = False
        elif fault == "server_transitions":
            bad["state.tsv"] = ""
        else:
            bad["exit_status"] = 1
        failed = checker["grade"](bad)
        assert not failed["passed"] and not failed["checks"][fault], fault
    print(f'{len(verdict["checks"])} checks passed, six faulty submissions rejected.')


if __name__ == "__main__":
    main()
