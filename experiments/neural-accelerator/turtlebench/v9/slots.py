"""Predict the two semantic action slots before observing the world."""
import re
import torch
from torch import nn

from ..lab.reader import compile_tags
from ..v8.spatial import JOBS

# Only structural roles and boundaries enter the slot classifier. No material,
# job identity, layout, sensor values, or target labels are in these inputs.
SYMBOLS = ("action", "test", "c.yes", "c.no", "c.if", "c.unless", "c.other", "stop", "comma")
RADIUS = 6
DIM = 2 * RADIUS * len(SYMBOLS)


def words(text):
    return re.findall(r"[a-z0-9]+|[.,!?;:]", text.lower())


def windows(vocab, tokens):
    ids = [0, 0] + [vocab.get(w, 1) for w in tokens] + [0, 0]
    return torch.tensor(ids).unfold(0, 5, 1)


def structure(tags, tokens):
    stream = []
    for t, word in zip(tags, tokens, strict=True):
        if t.startswith("a."):
            stream.append("action")
        elif t.startswith("q."):
            stream.append("test")
        elif t.startswith("c."):
            stream.append(t)
        elif word in ".!?;":
            stream.append("stop")
        elif word in ",:":
            stream.append("comma")
    return stream


def features(stream):
    # A row per action, one-hot left and right context with zero padding.
    batch = []
    for center, value in enumerate(stream):
        if value != "action":
            continue
        row = [0.] * DIM
        offsets = [*range(-RADIUS, 0), *range(1, RADIUS+1)]
        for k, d in enumerate(offsets):
            if 0 <= center+d < len(stream):
                row[k*len(SYMBOLS) + SYMBOLS.index(stream[center+d])] = 1.
        batch.append(row)
    assert len(batch) == 2
    return batch


def head():
    return nn.Sequential(nn.Linear(DIM, 48), nn.SiLU(), nn.Linear(48, 2))


def bind(tags, tokens, slot):
    if "unsupported" in tags:
        return None
    expression = compile_tags(tags)
    if expression is None:
        return None
    surface = expression.pop("jobs")
    expression.pop("reverse")
    stream = structure(tags, tokens)
    scores = slot(torch.tensor(features(stream))).tolist()
    direct = scores[0][0] + scores[1][1]
    swapped = scores[0][1] + scores[1][0]
    first, second = surface[::-1] if swapped > direct else surface
    return dict(**expression, true_job=first, false_job=second,
                text_order=[JOBS[j] for j in surface], structure=stream,
                slot_logits=scores)
