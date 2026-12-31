"""Post-selection stress test on development only. Does introductory text matter?"""
from pathlib import Path
import json
import sys

import torch

from ..v8.corpus import digest, read
from .fit import checkpoint
from .language import DEV, load
from .policy import HERE, Policy
from .select import evaluate


@torch.inference_mode()
def report():
    torch.set_num_threads(1)
    rows = load(DEV)
    intro = "Use the first reading. "
    assert all(g.startswith(intro) for r in rows for g in r["goals"])
    short = [dict(r, goals=[g.removeprefix(intro) for g in r["goals"]]) for r in rows]
    info = read(HERE/"freeze.json")
    report = {}
    for fit in info["candidates"]:
        path = checkpoint(fit["seed"])
        assert digest(path) == fit["training"]["sha256"]
        model = Policy(weights=path)
        alternate, _ = evaluate(model, short, False)
        report[str(fit["seed"])] = dict(original=fit["dev"], without_prefix=alternate)
    return dict(development_sha256=digest(DEV), removed=intro, seeds=report)


if __name__ == "__main__":
    data = report()
    target = HERE/"prefix.json"
    if "--check" in sys.argv:
        assert read(target)==data
    else:
        target.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print(data)
