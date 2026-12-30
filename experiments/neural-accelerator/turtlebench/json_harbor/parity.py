"""Compare the streaming decoder with the frozen upstream TACT.generate.

From the project root:
TACT_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 deps/harbor/bin/python -B -m turtlebench.json_harbor.parity
"""
import json
from pathlib import Path

import torch

from ..json_policy import JsonPolicy, INPUT_LIMIT, OUTPUT_LIMIT
from ..primitive import prompt
from ..tact_engine import REVISION


def examples():
    # Actual first-turn CC observations, with no expected action or task identifier in the prompt.
    path = Path(__file__).resolve().parents[1] / "mc_harbor/results/fresh/summary.json"
    archive = json.loads(path.read_text())
    rows = [archive["construction"]["reference"][0], *archive["selected"]["v3"]]
    by_id = {row["id"]: row for row in rows}
    for name in ("beacon-build-00", "test-ore-00", "test-fuel-return-00"):
        row = by_id[name]
        yield name, row["fixture"]["goal"], row["trace"][0]["obs"]


@torch.inference_mode()
def compare():
    policy = JsonPolicy()
    engine = policy.engine
    results = []
    for name, goal, obs in examples():
        request = prompt(goal, obs)
        ids = engine.tokenizer.request(request)
        inputs = ids[:INPUT_LIMIT]
        # The upstream implementation recomputes the entire decoder prefix at every token.
        memory, keep = engine._memory([inputs])
        (full,) = engine.model.generate(memory, keep, max_new=OUTPUT_LIMIT)
        streaming = policy.generate(goal, obs)
        if streaming["request"] != request or streaming["input_ids"] != list(inputs):
            raise AssertionError(f"Input mismatch in {name}")
        if streaming["output_ids"] != full:
            raise AssertionError((name, full, streaming["output_ids"]))
        if streaming["eos"] != (len(full) < OUTPUT_LIMIT):
            raise AssertionError(f"Termination mismatch in {name}")
        results.append(dict(id=name, request_tokens=len(ids), used=len(inputs), exact_ids=full,
                            eos=streaming["eos"], raw=streaming["raw"], error=streaming["error"]))
    return dict(upstream=REVISION, matched=len(results), examples=results)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
