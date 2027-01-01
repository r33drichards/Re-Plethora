"""Run the frozen JSON generator on actual CC observations. No repairs or fallback."""
import asyncio
import fcntl
import json
import os
from pathlib import Path
from time import monotonic

from harbor.agents.base import BaseAgent

from ..live import client
from ..world import ACTIONS, compact, command
from .build import sources


def episode(row, policy):
    from ..live_eval import observation
    from ..primitive import parse_call, prompt

    f = row["fixture"]
    hardware = {k: v for k, v in f.items() if k not in ("goal", "budget")}
    setup = monotonic()
    response = client.reset(dict(hardware, id=row["id"], profile="json"))
    session = response["session"]
    start = monotonic()
    history, seen = [], set()
    previous = "start"
    reason = "budget"
    for _ in range(f["budget"]):
        obs = observation(response, f, previous)
        key = compact(obs)
        if key in seen:
            reason = "loop"
            break
        seen.add(key)
        before = monotonic()
        event = dict(policy.generate(f["goal"], obs))
        event.update(obs=obs, inference_ms=round((monotonic()-before)*1000, 3),
                     elapsed_ms=round((monotonic()-start)*1000), dispatched=False, ok=False)
        history.append(event)
        assert event["request"] == prompt(f["goal"], obs)
        try:
            action = parse_call(event["raw"])
        except ValueError:
            assert event["error"] and event["action"] is None
            reason = "rejected"
            break
        assert event["error"] is None and event["action"] == action and action in ACTIONS
        if action == "stop":
            event["ok"] = True
            reason = "stop"
            break
        response = client.step(command(action), session=session)
        step = response["steps"][0]
        event.update(dispatched=True, ok=step["ok"], duration_ms=step["duration_ms"])
        if not step["ok"]:
            reason = "execution"
            event["reason"] = step.get("detail")
            break
        previous = action
    end = monotonic()
    ticks = 160 if row["family"] == "beacon-build" else 1
    final = client.finish(session, reason == "stop", ticks)
    return dict(id=row["id"], session=session, trace=history, termination=reason,
                setup_ms=round(1000*(start-setup)), elapsed_ms=round(1000*(end-start)),
                settling_ms=final["elapsed_ms"])


def run(cases, directory):
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = .003 if (client.BASE/"tick_ms").exists() else .025
    hashes = sources()
    from ..json_policy import JsonPolicy
    from ..primitive import SCHEMA
    from ..tact_engine import MODEL, PINS, REVISION
    policy = JsonPolicy()
    runs = []
    (directory/"model.json").write_text(compact(hashes)+"\n")
    (directory/"schema.txt").write_text(SCHEMA)
    upstream = dict(revision=REVISION, schema_ids=list(policy.engine.schema_ids),
                    weights_sha256=PINS[MODEL/"tact.safetensors"],
                    tokenizer_sha256=PINS[MODEL/"tokenizer.json"])
    (directory/"upstream.json").write_text(compact(upstream)+"\n")
    with (client.BASE/"agent.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with (directory/"decisions.jsonl").open("w") as out:
            for row in cases:
                result = episode(row, policy)
                runs.append(result)
                out.write(compact(result)+"\n")
                out.flush()
                with (client.BASE/"progress.jsonl").open("a") as log:
                    log.write(compact(dict(id=row["id"], session=result["session"],
                                           termination=result["termination"],
                                           elapsed_ms=result["elapsed_ms"],
                                           actions=[s["action"] for s in result["trace"]]))+"\n")
    assert sources() == hashes, "Generator or verifier changed during trial"
    (directory/"submission.json").write_text(compact(dict(json=runs))+"\n")


class JsonAgent(BaseAgent):
    @staticmethod
    def name():
        return "tact-json-live"

    def version(self):
        return "1.0.0"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        cases = json.loads(instruction.split("\nCases\n", 1)[1])
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(run, cases, self.logs_dir)
        await environment.upload_file(self.logs_dir/"submission.json", "/submission.json")
