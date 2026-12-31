"""Select and freeze the reader on synthetic development matches only."""
from collections import Counter
import json
import sys
import numpy as np
import torch

from ..lab.search import general_flags
from ..v7.common import legacy
from ..v7.data import keys
from ..v8.corpus import digest, h, norm, read, store
from ..v8.select import run
from ..v9.policy import Policy as Parent
from ..world import World, compact
from .development import exclusions, footprint
from .fit import SEEDS, checkpoint
from .language import TRAIN, DEV, load
from .policy import HERE, WEIGHTS, Policy
from .port.export import base, extend, charged, CAPACITY


def screen(data):
    geo, vec, prompts, panels = exclusions()
    train = load(TRAIN)
    hashes = [h(norm(t["goal"])) for t in train]+[h(norm(g)) for row in data for g in row["goals"]]
    assert len(hashes)==len(set(hashes)) and not prompts.intersection(hashes)
    for row in data:
        for f in row["worlds"]:
            g,v = keys(f)
            assert g not in geo and v not in vec and footprint(f) not in panels
    return dict(training=len(train),groups=len(data),overlaps=0)


def measure(model, data):
    completed = Counter()
    history = []
    for group in data:
        cases = []
        for order, goal in enumerate(group["goals"]):
            for side, (f,plan) in enumerate(zip(group["worlds"],group["plans"],strict=True)):
                teacher = World(f)
                for call in plan:
                    assert teacher.step(call)
                assert teacher.stopped
                model.reset()
                start = World(f).observe()
                chosen = model.commit(goal,start)
                passed = run(model,goal,f,start,teacher)
                cases.append(dict(side=side,order=order,chosen=chosen,correct=chosen==group["jobs"][side],
                                  method=model.details["method"],passed=passed))
        if all(c["passed"] for c in cases):
            completed[group["category"]] += 1
        history.append(cases)
    flat = [c for group in history for c in group]
    return dict(complete=sum(completed.values()),by_category=dict(completed),
                passed=sum(c["passed"] for c in flat),job_correct=sum(c["correct"] for c in flat),
                routes=dict(Counter(c["method"] for c in flat))), history


@torch.inference_mode()
def main(check):
    if not __debug__:
        raise RuntimeError("Assertions required")
    torch.set_num_threads(1)
    data = load(DEV)
    exclusion = screen(data)
    parent = Parent()
    denied = exclusions()[2]
    general = [g["goal"] for _,_,g,_ in legacy("dev") if h(norm(g["goal"])) not in denied]
    flags = general_flags(parent.choice,general)
    legacy_goals = [g for valid,g in zip(flags,general,strict=True) if valid and parent.program(g) is None]
    control, history = measure(parent,data)
    logs = {"v9":history}
    print("V9",control,flush=True)
    candidates = []
    for seed in SEEDS:
        path = checkpoint(seed)
        report = read(path.with_suffix(".json"))
        assert report["sha256"]==digest(path) and report["training_sha256"]==digest(TRAIN)
        model = Policy(weights=path,engine=parent.parent.engine)
        retained = sum(model.parse(g) is None for g in legacy_goals)
        disk = dict(base.files())
        with np.load(path,allow_pickle=False) as z:
            extend(disk,dict(z))
        size = charged(disk)
        stats, logs[str(seed)] = measure(model,data)
        print(seed,stats,retained,size,flush=True)
        candidates.append(dict(seed=seed,training=report,dev=stats,retained=retained,
                               eligible=retained>=.98*len(general) and size<=CAPACITY,bytes=size))
    selected = max((r for r in candidates if r["eligible"]),
                   key=lambda r:(r["dev"]["complete"],r["dev"]["passed"],-r["seed"]))
    file = checkpoint(selected["seed"])
    if WEIGHTS.exists() or check:
        assert WEIGHTS.read_bytes()==file.read_bytes()
    else:
        WEIGHTS.write_bytes(file.read_bytes())
    store(HERE/"decisions.json.gz",compact(logs),check)
    inputs = ("PROTOCOL.md","policy.py","spatial.py","fit.py","select.py","language.py","development.py",
              "training.jsonl.gz","development.jsonl.gz","sealed/manifest.json","decisions.json.gz",
              "../v9/policy.npz","../v9/policy.py","../v9/slots.py","../v9/language.py",
              "../v8/policy.npz","../lab/champion.npz","../v6/policy.npz","port/spatial-goal.txt")
    record = dict(winner=selected["seed"],checkpoint_sha256=digest(WEIGHTS),candidates=candidates,
                  legacy_prompts=len(general),v9_retained=len(legacy_goals),exclusion=exclusion,
                  v9=control,sha256={f:digest(HERE/f) for f in inputs})
    store(HERE/"freeze.json",json.dumps(record,indent=2,sort_keys=True)+"\n",check)
    print("FROZEN",selected["seed"],digest(WEIGHTS),flush=True)


if __name__=="__main__":
    main("--check" in sys.argv)
