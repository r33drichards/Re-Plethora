"""Choose from two training seeds using paired, labeled development sites only."""
import collections
import gzip
import json
import sys

import torch

from ..lab.search import general_flags, retention
from ..v7.common import legacy
from ..v7.data import keys
from ..v8.corpus import h, norm, read, store, digest
from ..v8.select import run
from ..v8.spatial import JOBS
from ..world import World, compact
from .fit import SEEDS, checkpoint
from .language import TRAIN, DEV, load, deny
from .policy import Policy, HERE, WEIGHTS

SEAL = "59a4ef280f14bb6aaccb9c4cd5c185844e1824c3f65053c329d47aa27ff80bd9"


def screen(data):
    manifest = HERE/"sealed/manifest.json"
    assert digest(manifest) == SEAL
    seal = read(manifest)
    ban = [old | set(seal[k+"_hashes"])
           for old,k in zip(deny(), ("geometry", "vector", "prompt"), strict=True)]
    train = load(TRAIN)
    texts = [h(norm(r["goal"])) for r in train]+[h(norm(g)) for d in data for g in d["goals"]]
    assert len(set(texts)) == len(texts) and not set(texts) & ban[2]
    for d in data:
        for f in d["worlds"]:
            g,v = keys(f)
            assert g not in ban[0] and v not in ban[1]
    return dict(train_prompts=len(train), dev_prompts=len(texts)-len(train), dev_quartets=len(data),
                exact_normalized_prompt_collisions=0, geometry_collisions=0, legacy_vector_collisions=0)


def evaluate(model, data, position_only):
    evidence = []
    for case in data:
        episodes = []
        for order, goal in enumerate(case["goals"]):
            for side, fixture in enumerate(case["worlds"]):
                oracle = World(fixture)
                for call in case["plans"][side]:
                    assert oracle.step(call)
                assert oracle.stopped
                model.reset()
                opening = World(fixture).observe()
                model.commit(goal, opening)
                record = model.details
                if position_only and record["method"] == "slots":
                    # Replace only the learned assignment. Truth and candidate
                    # jobs stay fixed. The first-mentioned job is treated as true.
                    order_jobs = record["program"]["text_order"]
                    model.job = JOBS.index(order_jobs[record["branch"]])
                passed = run(model, goal, fixture, opening, oracle)
                episodes.append(dict(side=side, order=order, target=case["jobs"][side],
                                     chosen=model.job, passed=passed, method=record["method"]))
        evidence.append(episodes)
    flat = [e for group in evidence for e in group]
    return dict(quartets=sum(all(e["passed"] for e in g) for g in evidence),
                passed=sum(e["passed"] for e in flat),
                chosen=sum(e["chosen"]==e["target"] for e in flat),
                compiled=sum(e["method"]=="slots" for e in flat),
                by_order=[sum(e["passed"] for e in flat if e["order"]==i) for i in (0,1)]), evidence


@torch.inference_mode()
def main(check):
    if not __debug__:
        raise RuntimeError("Reproduction requires assertions")
    torch.set_num_threads(1)
    data = load(DEV)
    exclusion = screen(data)
    # Screen the older route on prompts alone. Exclude any shared test prompt.
    blocked = deny()[2] | set(read(HERE/"sealed/manifest.json")["prompt_hashes"])
    legacy_goals = [r["goal"] for _,_,r,_ in legacy("dev") if h(norm(r["goal"])) not in blocked]
    assert legacy_goals
    candidates = []
    logs = {}
    for seed in SEEDS:
        weights = checkpoint(seed)
        meta = read(weights.with_suffix(".json"))
        assert meta["sha256"] == digest(weights) and meta["training"] == digest(TRAIN)
        assert meta["frozen_motor_source"] == digest(HERE.parent/"lab/champion.npz")
        model = Policy(weights=weights)
        retained = retention(model, (legacy_goals,general_flags(model.choice,legacy_goals)))
        scores, log = evaluate(model, data, False)
        logs[str(seed)] = log
        print(seed, scores, retained, flush=True)
        candidates.append(dict(seed=seed, training=meta, dev=scores, retained=retained,
                               eligible=retained>=.98*len(legacy_goals)))
    winner = max((r for r in candidates if r["eligible"]),
                 key=lambda r:(r["dev"]["quartets"], r["dev"]["passed"], -r["seed"]))
    path = checkpoint(winner["seed"])
    scores, logs["position_only"] = evaluate(Policy(weights=path), data, True)
    print("Position only", scores, flush=True)
    if check or WEIGHTS.exists():
        assert WEIGHTS.read_bytes() == path.read_bytes()
    else:
        WEIGHTS.write_bytes(path.read_bytes())
    store(HERE/"decisions.json.gz", compact(logs), check)
    files = ("policy.py", "slots.py", "fit.py", "select.py", "language.py", "development.py",
             "PROTOCOL.md", "sealed/manifest.json", "training.jsonl.gz", "development.jsonl.gz",
             "decisions.json.gz", "../lab/champion.npz", "../lab/policy.py", "../lab/reader.py",
             "../lab/language.py", "../lab/development.py", "../v8/policy.npz", "../v6/policy.npz")
    release = dict(winner=winner["seed"], checkpoint_sha256=digest(WEIGHTS),
                   legacy_prompts=len(legacy_goals), candidates=candidates, position_only=scores,
                   exclusion=exclusion, sha256={f:digest(HERE/f) for f in files})
    store(HERE/"freeze.json", json.dumps(release, sort_keys=True, indent=2)+"\n", check)
    print("FROZEN", release["winner"], digest(WEIGHTS), flush=True)


if __name__ == "__main__":
    main("--check" in sys.argv)
