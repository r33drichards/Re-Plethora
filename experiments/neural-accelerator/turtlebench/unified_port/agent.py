"""A trusted host driver. The only decision maker is the turtle inside GameTest."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import signal
import uuid

from harbor.agents.base import BaseAgent

ROOT = Path(__file__).resolve().parents[2]
PORT = Path(__file__).resolve().parent
GOAL = ROOT / "turtlebench/onboard/terse-goal.txt"


class OnboardAgent(BaseAgent):
    @staticmethod
    def name():
        return "cc-turtle-unified"

    def version(self):
        return "4.0"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if instruction.strip() != GOAL.read_text().strip():
            raise ValueError("This task uses the pinned V4 instruction")
        run_id = "harbor-" + uuid.uuid4().hex[:12]
        self.logs_dir.mkdir(exist_ok=True, parents=True)
        (self.logs_dir / "run.txt").write_text(run_id + "\n")
        with (self.logs_dir / "server.txt").open("wb") as output:
            proc = await asyncio.create_subprocess_exec(
                "bash", str(PORT / "launch.sh"), run_id, cwd=ROOT,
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
        base = PORT / ".runtime" / run_id
        data = {"run": run_id, "exit_status": status}
        for name in ("before.json", "after.json", "payload.json", "fixture.json"):
            data[name] = json.loads((base / name).read_text())
        for name in ("gametest.xml", "state.tsv", "server.properties", "mode"):
            data[name] = (base / name).read_text()
        log = base / "world/computercraft/computer/42/onboard.jsonl"
        for path in (base / "sensors.jsonl", log):
            data[path.name] = [json.loads(line) for line in path.read_text().splitlines()]
        from .prepare import manifest
        disk = base / "world/computercraft/disk/42"
        data["disk_after"] = manifest((file.relative_to(disk).as_posix(), file.read_bytes())
                                       for file in disk.rglob("*") if file.is_file())
        data["startup_sha256"] = hashlib.sha256((base / "startup.lua").read_bytes()).hexdigest()
        path = self.logs_dir / "run.json"
        path.write_text(json.dumps(data, separators=(",", ":")) + "\n")
        await environment.upload_file(path, "/run.json")
