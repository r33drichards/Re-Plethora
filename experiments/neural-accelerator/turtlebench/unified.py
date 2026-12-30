"""One V4 action head for every instruction, with no task or controller argument."""
import numpy as np
import torch

from . import adapter
from .world import ACTIONS, HEADINGS, DIRECTIONS

WEIGHTS = adapter.WEIGHTS.with_name("unified.npz")
MINERALS = {"iron_block", "emerald_block", "diamond_block", "gold_block", "netherite_block"}


def features(obs):
    """V3's 146 inputs plus 51 spatial and inventory bits, computed on every turn."""
    v = adapter.features(obs, range_aware=True)
    heading = HEADINGS.index(obs["facing"])
    right, front = DIRECTIONS[(heading + 1) % 4], DIRECTIONS[heading]
    x, y, z = obs["pos"]
    for direction in (right, front):
        offset = -x * direction[0] - z * direction[2]
        v.extend(offset == i for i in range(-3, 4))
    v.extend(y == i for i in range(4))
    items = {slot: name for slot, name, count in obs["items"] if count}
    for slot in (1, 2):
        v.extend((slot == obs["slot"], items.get(slot) in MINERALS, items.get(slot) == "beacon"))
    blocks = {(a, b, c): name for a, b, c, name in obs["blocks"]}
    blocks[0, -1, 0] = obs["floor"]
    for s in (-1, 0, 1):
        for f in (-1, 0, 1):
            cell = (s * right[0] + f * front[0], -1, s * right[2] + f * front[2])
            name = blocks.get(cell, "air")
            v.extend((name in MINERALS, name == "beacon", name == "air"))
    return v


class Policy(adapter.Policy):
    def __init__(self, weights=WEIGHTS, engine=None):
        super().__init__(engine=engine, weights=weights)
        if self.head[0].in_features != 512 + 197:
            raise ValueError("Expected a V4 checkpoint")

    @torch.inference_mode()
    def logits(self, data):
        goals = self.encode([goal for goal, _ in data])
        sensors = np.asarray([features(obs) for _, obs in data], dtype=np.float32)
        return self.head(torch.from_numpy(np.concatenate((goals, sensors), axis=1)))

    def decide(self, data):
        prob = self.logits(data).softmax(-1)
        return [(ACTIONS[i], float(row[i])) for row, i in zip(prob, prob.argmax(-1).tolist())]
