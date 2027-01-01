"""Matched trials on a fresh GameTest turtle per checkpoint and case."""
import asyncio
import fcntl
import json
import os
from pathlib import Path

from ...live import client
from ...mc_harbor.agent import MinecraftAgent, run_episode
from ...world import compact
from .task import deployment, policies, predict


def play(spec, output):
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = .003
    profiles = spec["profiles"]
    paths = spec["weights"]
    initial = deployment(paths)
    (output / "model.json").write_text(compact(initial) + "\n")
    models = policies(paths)
    runs = {profile: [] for profile in profiles}
    with (client.BASE / "agent.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with (client.BASE / "progress.jsonl").open("x") as f:
            for i, row in enumerate(spec["cases"]):
                # Rotate checkpoint order so one profile does not always run first.
                k = i % len(profiles)
                for profile in profiles[k:] + profiles[:k]:
                    policy = models[profile]
                    result = run_episode(row, profile, lambda goal, obs: predict(policy, goal, obs))
                    runs[profile].append(result)
                    f.write(compact(dict(id=row["id"], profile=profile, session=result["session"],
                                         actions=[s["action"] for s in result["trace"]])) + "\n")
                    f.flush()
    if deployment(paths) != initial:
        raise RuntimeError("Sources or checkpoints changed during trial")
    (output / "submission.json").write_text(compact(runs) + "\n")


class ValidationAgent(MinecraftAgent):
    @staticmethod
    def name():
        return "minecraft-v4-generalization"

    async def run(self, instruction, environment, context):
        spec = json.loads(instruction.split("\nCases\n", 1)[1])
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(play, spec, self.logs_dir)
        await environment.upload_file(self.logs_dir / "submission.json", "/submission.json")
