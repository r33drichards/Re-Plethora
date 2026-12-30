"""Convert only the three approved data files into CPU tensors for post-training."""

import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch

from ..unified import Policy, WEIGHTS, features
from ..world import ACTIONS, DIRECTIONS, add, block_id
from .data import HERE, ORIGINAL, SEED, digest, norm, read, reader, simulator

CACHE = HERE.parents[1] / "deps/v5-cache"
DATA = HERE / "data"
META = DATA / "manifest.json"
BUILDS = {"bricks", "stone", "cobblestone", "dirt", "oak_planks", "spruce_planks", "glass",
          "sandstone", "polished_andesite", "iron_block", "emerald_block", "diamond_block",
          "gold_block", "beacon", "wheat_seeds", "carrot"}
FUELS = {"coal", "charcoal"}


def permitted(w):
    """Conservative training labels under benchmark conventions, never queried during inference."""
    front = DIRECTIONS[w.face]
    up, down = (0, 1, 0), (0, -1, 0)
    selected = w.items.get(w.slot, [""])[0]
    allow = {"turnLeft", "turnRight", "select1", "select2", "stop"}
    if selected in FUELS or selected.endswith(("_planks", "_log")):
        allow.add("refuel")
    for a, d in (("forward", front), ("back", tuple(-n for n in front)), ("up", up), ("down", down)):
        p = add(w.pos, d)
        if w.fuel > 0 and w.block(p) == "air" and p[1] >= 0:
            allow.add(a)
    for suffix, d in (("", front), ("Up", up), ("Down", down)):
        p = add(w.pos, d)
        name = block_id(w.block(p))
        if name not in {"air", "bedrock", "chest", "farmland", "grass_block", "gold_block", "barrel", "obsidian"}:
            allow.add("dig" + suffix)
        if name == "air" and selected in BUILDS:
            if selected not in {"wheat_seeds", "carrot"} or block_id(w.block(add(p, down))) == "farmland":
                allow.add("place" + suffix)
        if suffix != "Up":
            if name == "chest" and selected:
                allow.add("drop" + suffix)
            # Depository contents are private. A visible chest is a candidate.
            if name == "chest" or p in w.drops:
                allow.add("suck" + suffix)
    return [a in allow for a in ACTIONS]


def examples(part):
    if part == "replay":
        for row in reader(ORIGINAL):
            for g in row["goals"]:
                yield row["fixture"], row["family"], g, row["plan"], "v4"
    else:
        for row in reader(DATA / (part + ".jsonl")):
            for c in row["choices"]:
                yield row["fixture"], c["family"], c["goal"], c["plan"], row["domain"]


def inputs():
    manifest = read(META)
    assert digest(ORIGINAL) == manifest["replay_sha256"] == read(WEIGHTS.with_suffix(".json"))["sha256"]["v4.jsonl"]
    for name, expected in manifest["sha256"].items():
        assert digest(DATA / name) == expected
    return {name: digest(path) for name, path in dict(manifest=META, parent=WEIGHTS, prepare=Path(__file__),
            data=HERE/"data.py", features=HERE.parent/"unified.py", adapter=HERE.parent/"adapter.py",
            world=HERE.parent/"world.py", engine=HERE.parent/"tact_engine.py",
            practice=HERE.parent/"beacon/train.py").items()}


def prepare():
    assert __debug__
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    CACHE.mkdir(parents=True, exist_ok=True)
    hashes = inputs()
    policy = Policy()
    prior = set()
    info = {}
    for part in ("train", "replay", "validation"):
        data = list(examples(part))
        words = sorted({g for _, _, g, _, _ in data})
        print("Encoding", part, len(words), flush=True)
        assert max(len(policy.engine.tokenizer.request(w)) for w in words) <= 256
        for start in range(0, len(words), 128):
            policy.encode(words[start:start+128])
        if part != "validation":
            prior.update(map(norm, words))
        labels, states, good, starts, unseen, domains = [], [], [], [], [], []
        for f, family, goal, plan, domain in data:
            world = simulator(f, family)
            starts.append(len(labels))
            unseen.append(norm(goal) not in prior)
            domains.append(domain)
            for action in plan:
                obs = world.observe()
                mask = permitted(world)
                label = ACTIONS.index(action)
                if not mask[label]:
                    raise ValueError((family, action, goal, obs))
                labels.append(label)
                states.append(np.concatenate([policy.cache[goal], np.asarray(features(obs), np.float32)]))
                good.append(mask)
                assert world.step(action), (family, goal, action)
            assert world.stopped
        permissions = np.asarray(good, dtype=bool)
        np.savez(CACHE / (part+".npz"), x=np.stack(states), y=np.asarray(labels, dtype=np.int64),
                 allow=permissions, starts=starts, unseen=unseen, domains=domains)
        info[part] = dict(episodes=len(starts), decisions=len(labels), prompts=len(words), unseen=sum(unseen),
                          actions=dict(Counter(ACTIONS[i] for i in labels)),
                          rejected={a:int((~permissions[:, i]).sum()) for i, a in enumerate(ACTIONS)})
        print(part, len(labels), "teacher decisions validated", flush=True)
    assert inputs() == hashes
    (CACHE/"tensors.json").write_text(json.dumps(dict(sources=hashes, data=info),indent=2)+"\n")


if __name__ == "__main__":
    prepare()
