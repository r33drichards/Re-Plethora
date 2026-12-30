"""Train a linear next-action classifier on frozen TACT decoder features only.

From the repository root, reproduce the benchmark subset with
TACT_THREADS=2 OPENBLAS_NUM_THREADS=1 deps/harbor/bin/python -m turtlebench.decoder --shards 1
The 576 training episodes form three equal shards, each covering all 16
families and all 12 scene-index residues. Use --shards 2 or 3 to fit more.
Each label is taken after replaying only the preceding expert commands in
the deterministic training world. No development or test scenes are loaded.
"""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np

from .world import ACTIONS, World, request, compact

HERE = Path(__file__).resolve().parent
MODEL = HERE / "models/decoder.npz"
SEED = 280517
# The later fuel-return family is out-of-distribution for this baseline.
FAMILIES = ("tunnel", "ore", "repair", "column", "bridge", "stairs", "tree", "timber",
            "wheat", "carrots", "pickup", "delivery", "fuel", "beacon", "sort", "blocked")


def _examples():
    from .scenes import make
    rng = Random(SEED)
    shards = [[], [], []]
    groups = {}
    for family in FAMILIES:
        for index in range(36):
            fixture, plan, _ = make(family, "train", index)
            row = dict(id=f"train-{family}-{index:02d}", fixture=fixture, plan=plan)
            groups.setdefault((family, index % 12), []).append(row)
    for group in groups.values():
        assert len(group) == len(shards)
        rng.shuffle(group)
        for shard, row in zip(shards, group):
            fixture = row["fixture"]
            world = World(fixture)
            for step, action in enumerate(row["plan"]):
                prompt = request(fixture["goal"], world.observe())
                shard.append((row["id"], step, action, prompt))
                if not world.step(action):
                    raise ValueError((row["id"], action, world.errors))
    return shards


def _extract(shards):
    engine = None
    used = []
    for i, shard in enumerate(shards):
        digest = sha256((HERE / "tact_engine.py").read_bytes() + compact([ACTIONS, shard]).encode()).hexdigest()
        cache = HERE.parent / "deps" / ("decoder-features-" + digest + ".npz")
        if not cache.exists():
            if engine is None:
                from .tact_engine import TactEngine
                engine = TactEngine(ACTIONS)
                print("Model ready. Tool tokens", len(engine.schema_ids), flush=True)
            started = perf_counter()
            # Sort for padding efficiency without changing the training order.
            order = sorted(range(len(shard)), key=lambda j: len(engine.tokenizer.request(shard[j][-1])))
            features = np.empty((len(shard), 512), dtype=np.float32)
            tokens = np.zeros(len(shard), dtype=np.int32)
            for start in range(0, len(shard), 16):
                ids = order[start:start+16]
                rows = engine.predict([shard[j][-1] for j in ids])
                if any(row["truncated"] for row in rows):
                    raise ValueError("Prompt exceeded request limit")
                features[ids] = [row["features"] for row in rows]
                tokens[ids] = [row["tokens"] for row in rows]
                if start % 96 == 0 or start+16 >= len(shard):
                    print("Shard", i+1, start+len(ids), "/", len(shard), "seconds", round(perf_counter()-started, 2), flush=True)
            cache.parent.mkdir(exist_ok=True)
            np.savez(cache, features=features, tokens=tokens)
        with np.load(cache, allow_pickle=False) as loaded:
            used.append((loaded["features"], loaded["tokens"], digest))
    return np.concatenate([u[0] for u in used]), np.concatenate([u[1] for u in used]), [u[2] for u in used]


@lru_cache(maxsize=1)
def _load():
    with np.load(MODEL, allow_pickle=False) as archive:
        if archive["actions"].tolist() != ACTIONS:
            raise ValueError("Decoder command vocabulary has changed")
        return archive["weights"], archive["intercept"]


def predict(features: list[list[float]]) -> list[str]:
    """Score a batch using only the frozen decoder's 512 values per row."""
    if not len(features):
        return []
    x = np.asarray(features, dtype=np.float32)
    if x.ndim != 2 or x.shape[1] != 512 or not np.isfinite(x).all():
        raise ValueError("Expected a finite [batch,512] decoder feature matrix")
    weights, intercept = _load()
    return [ACTIONS[i] for i in (x @ weights + intercept).argmax(axis=1)]


def _ridge(x, y, penalties):
    # Minimize mean squared residual against one-hot commands plus lambda
    # times the squared slope norm in standardized feature space. Use one
    # symmetric eigendecomposition per fold for the whole regularization path.
    center, scale = x.mean(0), x.std(0).clip(min=1e-5)
    z = (x-center) / scale
    bias = y.mean(0)
    eigen, q = np.linalg.eigh(z.T @ z / len(z))
    projected = q.T @ (z.T @ (y-bias) / len(z))
    for penalty in penalties:
        standardized = q @ (projected / (eigen[:, None] + penalty))
        # Fold the standardization into the saved affine layer.
        w = standardized / scale[:, None]
        yield w, bias-center @ w


def _metrics(ids, expected, predicted):
    correct = expected == predicted
    missed = set(ids[~correct])
    return dict(actions=int(len(ids)), correct_actions=int(correct.sum()),
                action_accuracy=float(correct.mean()), episodes=len(set(ids)),
                exact_episodes=len(set(ids))-len(missed))


def _fit(shards):
    features, tokens, hashes = _extract(shards)
    samples = [s for shard in shards for s in shard]
    ids = np.array([s[0] for s in samples])
    labels = np.array([ACTIONS.index(s[2]) for s in samples])
    x = features.astype(np.float64)
    y = np.eye(len(ACTIONS))[labels]

    # Group whole trajectories together. Hyperparameters are selected using
    # only out-of-fold predictions on train episodes. No gold command from a
    # held-out trajectory appears in the corresponding fold's fitted weights.
    rng = Random(SEED)
    partition = {}
    for family in sorted({s.split("-")[1] for s in ids}):
        keys = sorted({str(s) for s in ids if s.split("-")[1] == family})
        rng.shuffle(keys)
        partition.update({key: j % 3 for j, key in enumerate(keys)})
    folds = np.array([partition[episode] for episode in ids])
    penalties = (0.001, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0)
    predicted = np.full((len(penalties), len(x)), -1, dtype=np.int64)
    for fold in range(3):
        held = folds == fold
        for j, (w, b) in enumerate(_ridge(x[~held], y[~held], penalties)):
            predicted[j, held] = (x[held] @ w + b).argmax(axis=1)
    assert predicted.min() >= 0
    trials = [dict(penalty=p, **_metrics(ids, labels, row)) for p, row in zip(penalties, predicted)]
    chosen = max(trials, key=lambda r: (r["exact_episodes"], r["correct_actions"], r["penalty"]))
    w, b = next(_ridge(x, y, [chosen["penalty"]]))
    MODEL.parent.mkdir(exist_ok=True)
    np.savez(MODEL, weights=w.astype(np.float32), intercept=b.astype(np.float32), actions=ACTIONS)
    _load.cache_clear()
    loaded = np.array([ACTIONS.index(a) for a in predict(features)])
    assert np.array_equal((x @ w + b).argmax(axis=1), loaded), "Prediction changed during serialization"
    report = {
        "method": "Linear multi-output ridge on frozen TACT first-branch final RMSNorm activations",
        "features": 512, "outputs": len(ACTIONS), "parameters": int(w.size+b.size),
        "model_sha256": sha256(MODEL.read_bytes()).hexdigest(),
        "split": "train", "seed": SEED, "shards": len(shards),
        "reproduce": f"TACT_THREADS=2 OPENBLAS_NUM_THREADS=1 deps/harbor/bin/python -m turtlebench.decoder --shards {len(shards)}",
        "excluded_family": "fuel-return",
        "sampling": "For each family and index modulo 12, shuffle its three train episodes and take one per shard. Use every step including stop.",
        "cache_keys": hashes,
        "training_episodes_by_family": dict(sorted(Counter(s.split("-")[1] for s in set(ids)).items())),
        "training_steps_by_command": {a:int((labels==j).sum()) for j,a in enumerate(ACTIONS)},
        "request_tokens": {"min":int(tokens.min()), "max":int(tokens.max()), "mean":float(tokens.mean())},
        "evaluation": "Teacher-forced train contexts only. Exact episodes require every retraced step including stop to match. Cross-validation is for regularization selection. Neither measure is an independent closed-loop test.",
        "fold_method": "Three grouped folds stratified by scene family. Select most exact episodes, then most correct steps, then strongest penalty.",
        "fold_by_train_id": partition, "cross_validation": trials, "chosen": chosen,
        "refit_train": _metrics(ids, labels, loaded),
    }
    MODEL.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print("Grouped train CV", chosen, "refit train", report["refit_train"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shards", type=int, choices=[1,2,3], default=1)
    _fit(_examples()[:parser.parse_args().shards])
