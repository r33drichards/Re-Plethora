"""Live SFT agent. The common JSON episode owns parsing, execution and stopping."""
import asyncio
import fcntl
import json
import os
from pathlib import Path

from ..json_harbor import build
from ..mc_harbor import v4
from ..live import client
from ..world import compact

HERE = Path(__file__).resolve().parent


def sources():
    added = ("json_sft.py", "models/json_sft.json", "models/json_sft.npz",
             "sft_harbor/agent.py", "json_harbor/build.py", "training_data/v4.jsonl")
    return v4.sources() | build.sources() | {p: v4.digest(build.BENCH/p) for p in added}


def metadata(hashes, tokenizer):
    from ..primitive import SCHEMA
    from ..tact_engine import MODEL, PINS, REVISION
    return dict(revision=REVISION, schema_ids=list(tokenizer.schema(SCHEMA)), schema_used=False,
                weights_sha256=PINS[MODEL/"tact.safetensors"],
                tokenizer_sha256=PINS[MODEL/"tokenizer.json"],
                unified_sha256=hashes["models/unified.npz"], sft_sha256=hashes["models/json_sft.npz"])


def run(cases, directory):
    from ..json_harbor.agent import episode
    from ..primitive import SCHEMA
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = .003 if (client.BASE/"tick_ms").exists() else .025
    hashes = sources()
    from ..json_sft import Policy
    policy = Policy()
    runs = []
    (directory/"model.json").write_text(compact(hashes)+"\n")
    (directory/"schema.txt").write_text(SCHEMA)
    (directory/"upstream.json").write_text(compact(metadata(hashes, policy.engine.tokenizer))+"\n")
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
    assert hashes == sources(), "Policy or verifier changed while running"
    (directory/"submission.json").write_text(compact(dict(json=runs))+"\n")


# Keep the verifier-only dependency path usable without importing Harbor.
try:
    from ..json_harbor.agent import JsonAgent
except ModuleNotFoundError as exc:
    if exc.name != "harbor":
        raise
else:
    class SftAgent(JsonAgent):
        @staticmethod
        def name():
            return "tact-supervised-json-live"

        async def run(self, instruction, environment, context):
            cases = json.loads(instruction.split("\nCases\n", 1)[1])
            self.logs_dir.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(run, cases, self.logs_dir)
            await environment.upload_file(self.logs_dir/"submission.json", "/submission.json")
