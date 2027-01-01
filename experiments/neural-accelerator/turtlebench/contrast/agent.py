"""Run three frozen checkpoints and one isolated feasibility witness per instruction."""

import asyncio
import fcntl
import json
import os
from pathlib import Path

from ..generalization.live.task import policies, predict
from ..live import client
from ..mc_harbor.agent import MinecraftAgent, run_episode
from ..world import compact
from .jobs import LABELS, PROFILES, deployment, read


def witness(row, plan):
    steps = iter(plan)
    return run_episode(row, "reference", lambda _goal, _obs: (next(steps), None))


def play(spec, output):
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = 0.003
    assert spec["profiles"] == sorted(PROFILES) and spec["weights"] == PROFILES
    initial = deployment()
    (output / "model.json").write_text(compact(initial) + "\n")
    models = policies(PROFILES)
    # Identical frozen encoder and centering. Share only the single-goal text
    # embedding cache. Each head still receives its own turtle's current sensors.
    for policy in models.values():
        assert (policy.mean == models["v4"].mean).all()
        policy.cache = models["v4"].cache
    runs = {p: [] for p in LABELS}
    plans = {row["id"]: row["plan"] for row in read(client.BASE / "spec.json")["cases"]}
    with (client.BASE / "agent.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with (client.BASE / "progress.jsonl").open("x") as progress:
            for i, row in enumerate(spec["cases"]):
                assert set(row) == {"id", "family", "fixture"}
                k = i % len(LABELS)
                for name in LABELS[k:] + LABELS[:k]:
                    if name == "reference":
                        episode = witness(row, plans[row["id"]])
                    else:
                        model = models[name]
                        episode = run_episode(row, name, lambda goal, obs: predict(model, goal, obs))
                    runs[name].append(episode)
                    progress.write(
                        compact(
                            dict(
                                id=row["id"],
                                profile=name,
                                session=episode["session"],
                                actions=[e["action"] for e in episode["trace"]],
                            )
                        )
                        + "\n"
                    )
                    progress.flush()
    assert initial == deployment()
    (output / "submission.json").write_text(compact(runs) + "\n")


class ContrastAgent(MinecraftAgent):
    @staticmethod
    def name():
        return "turtlebench-contrast"

    async def run(self, instruction, environment, context):
        spec = json.loads(instruction.split("\nCases\n", 1)[1])
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(play, spec, self.logs_dir)
        await environment.upload_file(self.logs_dir / "submission.json", "/submission.json")
