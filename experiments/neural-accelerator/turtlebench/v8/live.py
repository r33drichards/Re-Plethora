"""Harbor host agent. Learned profiles only see the goal and the live observation."""

import asyncio
import fcntl
import json
import os
from pathlib import Path

from ..live import client
from ..mc_harbor.agent import MinecraftAgent, run_episode
from ..world import compact
from .jobs import deployment, policies, predict, read


def play(spec, output):
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = 0.003
    profiles, paths = spec["profiles"], spec["weights"]
    initial = deployment(paths, len(spec["cases"]) == 128)
    (output / "model.json").write_text(compact(initial) + "\n")
    models = policies(paths)
    if profiles == ["reference"] and not models:
        plans = {r["id"]: r["plan"] for r in read(client.BASE / "spec.json")["cases"]}
    elif profiles != sorted(models):
        raise ValueError("Invalid live profile configuration")

    runs = {p: [] for p in profiles}
    with (client.BASE / "agent.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with (client.BASE / "progress.jsonl").open("x") as progress:
            for i, row in enumerate(spec["cases"]):
                if set(row) != {"id", "family", "fixture"}:
                    raise ValueError("Unexpected public case data")
                k = i % len(profiles)
                for name in profiles[k:] + profiles[:k]:
                    if name == "reference":
                        steps = iter(plans[row["id"]])
                        episode = run_episode(row, name, lambda _goal, _obs: (next(steps), None))
                    else:
                        if name == "v8":
                            models[name].reset()

                        def decide(goal, obs):
                            return predict(name, models[name], goal, obs)
                        episode = run_episode(row, name, decide)
                    runs[name].append(episode)
                    progress.write(compact(dict(
                        id=row["id"], profile=name, session=episode["session"],
                        elapsed_ms=episode["elapsed_ms"],
                        actions=[s["action"] for s in episode["trace"]],
                    )) + "\n")
                    progress.flush()
    if deployment(paths, len(spec["cases"]) == 128) != initial:
        raise RuntimeError("Sources or checkpoints changed during trial")
    (output / "submission.json").write_text(compact(runs) + "\n")


class LiveAgent(MinecraftAgent):
    @staticmethod
    def name():
        return "turtlebench-v8-comparison"

    async def run(self, instruction, environment, context):
        spec = json.loads(instruction.split("\nCases\n", 1)[1])
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(play, spec, self.logs_dir)
        await environment.upload_file(self.logs_dir / "submission.json", "/submission.json")
