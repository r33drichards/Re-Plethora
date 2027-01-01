"""Imitation learning from partially built non-iron platforms, without any live examples."""
import itertools
import json
from hashlib import sha256

import numpy as np

from .policy import ACTIONS, WEIGHTS, features, forward
from ..world import DIRECTIONS, HEADINGS, World, add


class Practice(World):
    """Extend only the synthetic placement rule for the practice demonstrations."""
    def step(self, action):
        if action != "placeDown":
            return super().step(action)
        p = add(self.pos, (0, -1, 0))
        assert self.block(p) == "air" and self.slot in self.items
        self.blocks[p] = self.items[self.slot][0]
        self.consume()
        self.previous = action
        return True


def layout(heading, mineral, partial):
    f = DIRECTIONS[heading]
    r = DIRECTIONS[(heading + 1) % 4]

    def cell(i):
        return add(add((0, 0, 0), f, i % 3), r, i // 3)

    return dict(facing=HEADINGS[heading], fuel=300, drops=[],
                items=[[1, mineral, 9 - len(partial)], [2, "beacon", 1]],
                blocks=[[*cell(i), mineral] for i in partial])


def demonstrate(w):
    """Teacher used during data generation only. Leave each pre-existing tile intact."""
    yield "up"
    for column in range(3):
        if column:
            turn = "turnRight" if column == 1 else "turnLeft"
            yield from (turn, "forward", turn)
        for j in range(3):
            if j:
                yield "forward"
            if w.block(add(w.pos, (0, -1, 0))) == "air":
                yield "placeDown"
    yield from ("turnLeft", "forward", "turnLeft", "forward", "up",
                "select2", "placeDown", "forward", "stop")


def data():
    obs, labels = [], []
    demos = 0
    # No north starts, iron bases, or initially empty sites in this dataset.
    for heading, material in [("west", "gold_block"), ("south", "emerald_block"), ("east", "diamond_block")]:
        for count in (1, 2):
            for existing in itertools.combinations(range(1, 9), count):
                sim = Practice(layout(HEADINGS.index(heading), material, existing))
                for action in demonstrate(sim):
                    obs.append(features(sim.observe()))
                    labels.append(ACTIONS.index(action))
                    assert sim.step(action)
                assert sim.stopped and not sim.items and len(sim.blocks) == 10
                demos += 1
    return demos, np.asarray(obs, dtype=np.float32), np.asarray(labels)


def train():
    seed = 811
    demos, x, y = data()
    # Collapse exact repeated sensor/label pairs for an inexpensive full-batch fit.
    _, idx = np.unique(np.column_stack((x, y)), axis=0, return_index=True)
    steps = len(y)
    x, y = x[idx], y[idx]
    assert len(np.unique(x, axis=0)) == len(x), "ambiguous teacher labels"
    rng = np.random.default_rng(seed)
    width = 48
    parameters = [
        rng.normal(0, .2, (x.shape[1], width)).astype(np.float32), np.zeros(width, np.float32),
        rng.normal(0, .2, (width, len(ACTIONS))).astype(np.float32), np.zeros(len(ACTIONS), np.float32),
    ]
    m = [np.zeros_like(p) for p in parameters]
    v = [np.zeros_like(p) for p in parameters]
    epochs = 160
    for t in range(1, epochs + 1):
        h, residual = forward(x, parameters)
        residual[np.arange(len(y)), y] -= 1
        residual /= len(y)
        delta = (residual @ parameters[2].T) * (h > 0)
        gradients = (x.T @ delta, delta.sum(axis=0), h.T @ residual, residual.sum(axis=0))
        for i, grad in enumerate(gradients):
            m[i] = .9 * m[i] + .1 * grad
            v[i] = .999 * v[i] + .001 * grad**2
            parameters[i] -= .025 * m[i] / (1 - .9**t) / (np.sqrt(v[i] / (1 - .999**t)) + 1e-8)
    _, probs = forward(x, parameters)
    matched = int((probs.argmax(axis=1) == y).sum())
    np.savez(WEIGHTS, actions=np.asarray(ACTIONS), **dict(zip("abcd", parameters)))
    report = dict(policy="beacon sensor-only MLP", demonstration_worlds=demos, decisions=steps,
                  unique_feature_label_pairs=len(y), correct_training_pairs=matched, seed=seed,
                  architecture=[x.shape[1], width, len(ACTIONS)], epochs=epochs,
                  training_headings=["west", "south", "east"], preplaced_counts=[1, 2],
                  training_materials=["gold_block", "emerald_block", "diamond_block"],
                  sha256=sha256(WEIGHTS.read_bytes()).hexdigest())
    WEIGHTS.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    train()
