"""Sensor-only beacon demonstration. This single-task MLP is independent of TACT."""
from pathlib import Path

import numpy as np

from ..world import ACTIONS, DIRECTIONS, HEADINGS

WEIGHTS = Path(__file__).with_name("builder.npz")
MINERALS = {"iron_block", "gold_block", "diamond_block", "emerald_block", "netherite_block"}


def features(obs):
    """View the starting point and immediate surroundings in the turtle's current frame."""
    v = []
    heading = HEADINGS.index(obs["facing"])
    right = DIRECTIONS[(heading + 1) % 4]
    front = DIRECTIONS[heading]
    x, y, z = obs["pos"]
    for direction in (right, front):
        # Relative odometry, never a waypoint or a target position.
        offset = -x * direction[0] - z * direction[2]
        v.extend(offset == k for k in range(-3, 4))
    v.extend(y == k for k in range(4))
    v.extend(obs["previous"] == action for action in ["start"] + ACTIONS)
    items = {s: name for s, name, count in obs["items"] if count}
    for slot in (1, 2):
        v.extend([slot == obs["slot"], items.get(slot) in MINERALS, items.get(slot) == "beacon"])
    blocks = {(a, b, c): name for a, b, c, name in obs["blocks"]}
    blocks[0, -1, 0] = obs["floor"]
    # All adjacent columns immediately below, no far-field or absolute layout lookup.
    for sideways in (-1, 0, 1):
        for ahead in (-1, 0, 1):
            p = (sideways * right[0] + ahead * front[0], -1,
                 sideways * right[2] + ahead * front[2])
            name = blocks.get(p, "air")
            v.extend((name in MINERALS, name == "beacon", name == "air"))
    return v


def forward(x, weights):
    a, b, c, d = weights
    hidden = np.maximum(0, x @ a + b)
    logits = hidden @ c + d
    scores = np.exp(logits - logits.max(axis=1, keepdims=True))
    return hidden, scores / scores.sum(axis=1, keepdims=True)


class Policy:
    def __init__(self, weights=WEIGHTS):
        with np.load(weights, allow_pickle=False) as data:
            assert list(data["actions"]) == ACTIONS
            self.weights = [data[name] for name in ("a", "b", "c", "d")]

    def decide(self, data):
        # The caller selects this specialist. The natural-language goal is intentionally unused.
        x = np.asarray([features(obs) for _, obs in data], dtype=np.float32)
        _, prob = forward(x, self.weights)
        return [(ACTIONS[i], float(row[i])) for row, i in zip(prob, prob.argmax(axis=1))]
