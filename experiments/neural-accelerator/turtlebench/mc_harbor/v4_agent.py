"""One V4 checkpoint for every case. No task router or reference actions."""
import asyncio
import fcntl
import os
from pathlib import Path
import json

from harbor.agents.base import BaseAgent
from ..live import client
from ..world import ACTIONS, compact
from .agent import run_episode
from .v4 import BENCH, sources


def play(spec, directory):
    assert spec["profiles"] == ["v4"]
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = .003 if (client.BASE / "tick_ms").exists() else .025
    hashes = sources()
    from ..unified import Policy, WEIGHTS, features
    assert WEIGHTS.resolve() == BENCH / "models/unified.npz"
    policy = Policy()

    def decide(goal, obs):
        inputs = [(goal, obs)]
        action, confidence = policy.decide(inputs)[0]
        scores = policy.logits(inputs)[0].tolist()
        vector = list(features(obs))
        assert len(scores) == len(ACTIONS) and len(vector) == 197
        assert action == ACTIONS[max(range(len(ACTIONS)), key=scores.__getitem__)]
        readings = [int(x) if x in (0, 1) else float(x) for x in vector]
        return action, float(confidence), dict(scores=scores, features=readings)

    runs = []
    with (client.BASE / "agent.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        (directory / "model.json").write_text(compact(hashes)+"\n")
        with (directory / "decisions.jsonl").open("w") as log:
            for row in spec["cases"]:
                result = run_episode(row, "v4", decide)
                runs.append(result)
                log.write(compact(result)+"\n")
                log.flush()
                with (client.BASE / "progress.jsonl").open("a") as f:
                    f.write(compact(dict(id=row["id"], session=result["session"], profile="v4",
                                         elapsed_ms=result["elapsed_ms"],
                                         actions=[s["action"] for s in result["trace"]]))+"\n")
        assert sources() == hashes, "Policy or deployment changed during trial"
    (directory / "submission.json").write_text(compact(dict(v4=runs))+"\n")


class UnifiedAgent(BaseAgent):
    @staticmethod
    def name():
        return "minecraft-tact-v4"

    def version(self):
        return "4.0.0"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        spec = json.loads(instruction.split("\nCases\n", 1)[1])
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(play, spec, self.logs_dir)
        await environment.upload_file(self.logs_dir / "submission.json", "/submission.json")
