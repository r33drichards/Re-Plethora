"""Paired fixed-budget V4 continuations. No validation or test scores select the checkpoint."""

import json
from collections import Counter

import numpy as np
import torch
from torch.nn import functional as F

from ..training_data.examples import examples
from ..unified import Policy, features
from ..world import ACTIONS, World
from .design import (
    ARMS,
    EPOCHS,
    HERE,
    RESULTS,
    SEEDS,
    WEIGHTS,
    build,
    check,
    digest,
    read,
    segment,
)
from .reconstruct import CACHE

EXPORT = HERE / "weights"


def training(layouts, texts, arm):
    for row, goals in segment(layouts, texts, "augment", arm):
        w = World(row["fixture"])
        for action in row["plan"]:
            obs = w.observe()
            for goal in goals:
                yield goal, obs, action
            check(w.step(action), row["id"])


def tensors(samples, base):
    words, bits, targets = [], [], []
    prior = None
    for g, obs, a in samples:
        if obs is not prior:
            state = features(obs)
            prior = obs
        words.append(g)
        bits.append(state)
        targets.append(ACTIONS.index(a))
    x = np.concatenate([base.encode(words), np.asarray(bits, np.float32)], axis=1)
    return torch.from_numpy(x), torch.tensor(targets)


def fit(base, focus, corpus, seed, arm):
    # Same initialization, reuse indices, batch permutation and noise in all four arms.
    net = base.head
    net.load_state_dict(base.initial)
    net.train()
    x, y = focus
    anchor, labels = corpus
    n = len(y)
    check(n == 2736, "intervention budget")
    rng = torch.Generator().manual_seed(seed)
    opt = torch.optim.AdamW(net.parameters(), lr=0.0006, weight_decay=0.002)
    progress, saved = [], {}
    for ep in range(1, EPOCHS + 1):
        replay = torch.randperm(len(labels), generator=rng)[:n]
        samples = torch.cat((x, anchor[replay]))
        target = torch.cat((y, labels[replay]))
        for idx in torch.randperm(2 * n, generator=rng).split(256):
            batch = samples[idx]
            batch[:, :512] += torch.randn((len(idx), 512), generator=rng) * 0.055
            loss = F.cross_entropy(net(batch), target[idx])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        with torch.no_grad():
            exact = net(samples).argmax(-1) == target
            progress.append(
                dict(epoch=ep, focus_correct=int(exact[:n].sum()), replay_correct=int(exact[n:].sum()))
            )
            for key, param in net.state_dict().items():
                saved[f"{ep}/{key}"] = param.numpy().copy()
    stem = f"{arm}-{seed}.npz"
    np.savez(CACHE / stem, **saved)
    np.savez_compressed(
        EXPORT / stem,
        mean=base.mean,
        actions=ACTIONS,
        **{k: v.numpy() for k, v in net.state_dict().items()},
    )
    result = dict(arm=arm, seed=seed, history=progress, sha256=digest(EXPORT / stem))
    print(arm, seed, progress[-1], flush=True)
    return result


def main():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(1901)
    CACHE.mkdir(parents=True, exist_ok=True)
    EXPORT.mkdir(exist_ok=True)
    layouts, texts = build()
    design_sha = digest(RESULTS / "design.json")
    check(
        read(RESULTS / "design.json") == dict(layouts=layouts, wordings=texts),
        "Regenerate design.json before fitting",
    )
    base = Policy()
    base.initial = {k: v.clone() for k, v in base.head.state_dict().items()}
    # Encode training text separately. The evaluation cache is constructed later.
    corpus = tensors(examples("v4"), base)
    focus = {arm: tensors(training(layouts, texts, arm), base) for arm in ARMS}
    counts = {a: Counter(x[1].tolist()) for a, x in focus.items()}
    check(all(c == counts["replay"] for c in counts.values()), "unequal action mix")
    print("Built matched training tensors", flush=True)
    runs = [fit(base, focus[arm], corpus, seed, arm) for seed in SEEDS for arm in ARMS]
    meta = dict(
        parent_sha256=digest(WEIGHTS),
        design_sha256=design_sha,
        epochs=EPOCHS,
        lr=0.0006,
        optimizer="AdamW",
        weight_decay=0.002,
        goal_noise=0.055,
        focus_per_epoch=2736,
        replay_per_epoch=2736,
        updates_per_epoch=22,
        label_histogram={ACTIONS[k]: v for k, v in counts["replay"].items()},
        selected_by="fixed final epoch, all seeds, seed 1901 for live validation",
        torch=torch.__version__,
        runs=runs,
    )
    (RESULTS / "training.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
