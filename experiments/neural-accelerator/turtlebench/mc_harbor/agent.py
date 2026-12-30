"""The Harbor host agent controls an actual CC turtle with one primitive per observation."""
import asyncio
import fcntl
import json
import os
from pathlib import Path
from time import monotonic

from harbor.agents.base import BaseAgent

from ..live import client
from ..world import command, compact


def decision_fn(profile):
    if profile == "reference":
        # This script is isolated from both evaluated heads.
        from ..beacon.case import reference
        actions = iter(reference())
        return lambda goal, obs: (next(actions), None)
    if profile == "specialist":
        from ..beacon.policy import Policy
        policy = Policy()
        return lambda goal, obs: policy.decide([(goal, obs)])[0]
    if profile == "v3":
        from ..adapter import Policy, WEIGHTS
        policy = Policy(weights=WEIGHTS.with_name("calibrated.npz"))
        return lambda goal, obs: policy.decide([(goal, obs)], range_aware=True)[0]
    raise ValueError(profile)


def run_episode(row, profile, decide):
    from ..live_eval import observation

    case_id, fixture = row["id"], row["fixture"]
    hardware = {k: v for k, v in fixture.items() if k not in ("goal", "budget")}
    t0 = monotonic()
    response = client.reset(dict(hardware, id=case_id, profile=profile))
    session = response["session"]
    start = monotonic()
    history, seen = [], set()
    previous = "start"
    for _ in range(fixture["budget"]):
        obs = observation(response, fixture, previous)
        key = compact(obs)
        if key in seen and profile != "reference":
            break  # A deterministic policy loop is graded as incomplete.
        seen.add(key)
        t = monotonic()
        action, confidence, *details = decide(fixture["goal"], obs)
        event = dict(request=fixture["goal"], obs=obs, action=action, confidence=confidence,
                     inference_ms=round((monotonic()-t)*1000, 3),
                     elapsed_ms=round((monotonic()-start)*1000), ok=True)
        if details:
            event.update(details[0])
        history.append(event)
        if action == "stop":
            break
        response = client.step(command(action), session=session)
        step = response["steps"][0]
        event.update(ok=step["ok"], duration_ms=step["duration_ms"])
        if not step["ok"]:
            event["reason"] = step.get("detail")
            break
        previous = action
    end = monotonic()
    # An activated beacon requires time to update. No model or server edits during this interval.
    ticks = 160 if row["family"] == "beacon-build" else 1
    finish = client.finish(session, bool(history and history[-1]["action"] == "stop"), ticks)
    return dict(id=case_id, session=session, trace=history, setup_ms=round(1000*(start-t0)),
                elapsed_ms=round(1000*(end-start)), settling_ms=finish["elapsed_ms"])


def play(spec, output):
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = 0.003 if (client.BASE / "tick_ms").exists() else 0.025
    results = {}
    with (client.BASE / "agent.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for profile in spec["profiles"]:
            decisions = decision_fn(profile)
            runs = results[profile] = []
            for row in spec["cases"]:
                result = run_episode(row, profile, decisions)
                runs.append(result)
                output.write_text(compact(results) + "\n")
                with (client.BASE / "progress.jsonl").open("a") as f:
                    f.write(compact(dict(id=row["id"], profile=profile, session=result["session"],
                                         elapsed_ms=result["elapsed_ms"],
                                         actions=[s["action"] for s in result["trace"]])) + "\n")


class MinecraftAgent(BaseAgent):
    @staticmethod
    def name():
        return "minecraft-tact"

    def version(self):
        return "1.0.0"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        spec = json.loads(instruction.split("\nCases\n", 1)[1])
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        submission = self.logs_dir / "submission.json"
        await asyncio.to_thread(play, spec, submission)
        await environment.upload_file(submission, "/submission.json")
