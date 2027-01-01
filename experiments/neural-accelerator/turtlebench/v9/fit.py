"""Joint vocabulary and action roles, independent position-shared true/false predictor."""
import json
import sys
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

from ..lab.reader import Reader
from ..v8.corpus import digest
from .language import CACHE, HERE, TRAIN, load
from .slots import features, head, structure, windows, words

SEEDS = (9201, 9202)
WIDTH = 96
STEPS = 2200
SLOT_STEPS = 800


def inputs(rows):
    tokens = [words(row["goal"]) for row in rows]
    vocab = {w: i+2 for i,w in enumerate(sorted({w for text in tokens for w in text}))}
    tags = sorted({t for r in rows for t in r["tags"]})
    idx = {k: i for i,k in enumerate(tags)}
    frames = torch.cat([windows(vocab, seq) for seq in tokens])
    labels = torch.tensor([idx[t] for r in rows for t in r["tags"]])
    assert len(frames) == len(labels)
    xx, yy = [], []
    for row, seq in zip(rows, tokens, strict=True):
        if row["blocked"]:
            continue
        stream = structure(row["tags"], seq)
        xx.append(features(stream))
        yy.append(row["slots"])
        # Punctuation can disappear in speech or a terse prompt.
        xx.append(features([s for s in stream if s not in ("comma", "stop")]))
        yy.append(row["slots"])
    return frames, labels, torch.tensor(xx), torch.tensor(yy), tags, vocab


def fit(data, seed):
    frames, labels, slots, targets, tags, vocab = data
    torch.manual_seed(seed)
    reader = Reader(len(vocab)+2, WIDTH, len(tags))
    slot = head()
    reader_opt = torch.optim.AdamW(reader.parameters(), lr=.006)
    slot_opt = torch.optim.AdamW(slot.parameters(), lr=.005)
    stream = torch.Generator().manual_seed(92345)
    curve = []
    for i in range(STEPS):
        if i == 1700:
            reader_opt.param_groups[0]["lr"] = .0015
        sample = torch.randint(len(frames), (640,), generator=stream)
        x, y = frames[sample], labels[sample]
        mask = torch.rand(x.shape, generator=stream) < .16
        mask[:, 2] = False
        x[mask & (x != 0)] = 1
        pred = reader(x)
        loss = F.cross_entropy(pred, y)
        reader_opt.zero_grad(set_to_none=True)
        loss.backward()
        reader_opt.step()
        if (i+1) % 200 == 0:
            curve.append(["tag", i+1, loss.item(), (pred.argmax(1)==y).float().mean().item()])
    for i in range(SLOT_STEPS):
        sample = torch.randint(len(slots), (256,), generator=stream)
        x, y = slots[sample], targets[sample]
        pred = slot(x)
        # Each row learns its own slot, and a second objective compares
        # assignments of both rows to opposite slots in a single example.
        assignment = pred[:, 0, :] + pred[:, 1, :].flip(1)
        loss = F.cross_entropy(pred.flatten(0, 1), y.flatten()) + F.cross_entropy(assignment, y[:, 0])
        slot_opt.zero_grad(set_to_none=True)
        loss.backward()
        slot_opt.step()
        if (i+1) % 100 == 0:
            curve.append(["slot", i+1, loss.item(), (assignment.argmax(1)==y[:, 0]).float().mean().item()])
    lab = HERE.parent/"lab/champion.npz"
    with np.load(lab, allow_pickle=False) as frozen:
        weights = {k: frozen[k] for k in frozen if k.startswith("motor.")}
    assert weights
    counts = {}
    for name, module in [("reader", reader), ("slot", slot)]:
        counts[name] = sum(p.numel() for p in module.parameters())
        weights.update({name+"."+k: v.numpy() for k,v in module.state_dict().items()})
    file = checkpoint(seed)
    np.savez_compressed(file, **weights, width=WIDTH, tags=tags, vocab=json.dumps(vocab, sort_keys=True),
                        mode="ignore")
    report = dict(seed=seed, width=WIDTH, curve=curve, words=len(vocab), classes=len(tags),
                  parameters=counts, tokens=len(labels), sha256=digest(file), training=digest(TRAIN),
                  frozen_motor_source=digest(lab), steps=STEPS, slot_steps=SLOT_STEPS)
    file.with_suffix(".json").write_text(json.dumps(report, sort_keys=True)+"\n")
    print(seed, curve[-1], counts, report["sha256"], flush=True)


def checkpoint(seed):
    return CACHE/f"slots-{seed}.npz"


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    CACHE.mkdir(exist_ok=True)
    data = inputs(load(TRAIN))
    for value in SEEDS:
        fit(data, value)
