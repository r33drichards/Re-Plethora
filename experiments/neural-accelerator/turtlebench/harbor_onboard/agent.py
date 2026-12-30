"""A trusted host driver. The only decision maker is the turtle inside GameTest."""
import asyncio
import json
import os
from pathlib import Path
import signal
import uuid

from harbor.agents.base import BaseAgent

ROOT = Path(__file__).resolve().parents[2]
SPEED = ROOT / "turtlebench/speed"
GOAL = ROOT / "turtlebench/onboard/terse-goal.txt"


class OnboardAgent(BaseAgent):
    @staticmethod
    def name():
        return "cc-turtle-onboard"

    def version(self):
        return "3.1"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if instruction.strip() != GOAL.read_text().strip():
            raise ValueError("This task uses the pinned V3 instruction")
        run_id = "harbor-" + uuid.uuid4().hex[:12]
        self.logs_dir.mkdir(exist_ok=True, parents=True)
        (self.logs_dir / "run.txt").write_text(run_id + "\n")
        with (self.logs_dir / "server.txt").open("wb") as output:
            proc = await asyncio.create_subprocess_exec(
                "bash", str(SPEED / "run.sh"), run_id, "fast", cwd=ROOT,
                start_new_session=True, stdout=output, stderr=asyncio.subprocess.STDOUT)
            try:
                status = await asyncio.wait_for(proc.wait(), 540)
            finally:
                if proc.returncode is None:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        await asyncio.wait_for(proc.wait(), 20)
                    except asyncio.TimeoutError:
                        os.killpg(proc.pid, signal.SIGKILL)
                        await proc.wait()

        # Submit original game outputs rather than a self-reported reward.
        base = ROOT / "deps/tb-speed" / run_id
        data = {"run": run_id, "exit_status": status}
        for name in ("before.json", "after.json", "payload.json", "fixture.json"):
            data[name] = json.loads((base / name).read_text())
        for name in ("gametest.xml", "state.tsv", "server.properties", "mode"):
            data[name] = (base / name).read_text()
        log = base / "world/computercraft/computer/42/onboard.jsonl"
        for path in (base / "sensors.jsonl", log):
            data[path.name] = [json.loads(line) for line in path.read_text().splitlines()]
        path = self.logs_dir / "run.json"
        path.write_text(json.dumps(data, separators=(",", ":")) + "\n")
        await environment.upload_file(path, "/run.json")
