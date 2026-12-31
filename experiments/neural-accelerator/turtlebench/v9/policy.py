"""Goal grounding at the first reading, then the unchanged Lab motor and V8 fallback."""
from pathlib import Path

import numpy as np
import torch

from ..lab.policy import Policy as Lab
from ..lab.reader import execute
from ..v8.policy import Policy as V8, restore
from ..v8.spatial import JOBS
from .slots import bind, head, windows, words

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE/"policy.npz"


class Policy(Lab):
    def __init__(self, engine=None, weights=WEIGHTS, arrays=None):
        if arrays is None:
            with np.load(weights, allow_pickle=False) as data:
                arrays = dict(data)
        super().__init__(engine=engine, arrays=arrays)
        self.slot = restore(head(), arrays, "slot")

    def program(self, goal):
        tokens = words(goal)
        if not tokens:
            return None
        batch = windows(self.vocab, tokens)
        predicted = self.reader(batch).argmax(1).tolist()
        labels = ["_" if token == 1 else self.tags[i]
                  for i, token in zip(predicted, batch[:, 2].tolist(), strict=True)]
        return bind(labels, tokens, self.slot)

    @torch.inference_mode()
    def commit(self, goal, obs):
        program = self.program(goal)
        if program is None:
            selected = V8.commit(self, goal, obs)
            self.details["method"] = "v8"
            return selected
        choices = [program["true_job"], program["false_job"]]
        # The inherited integer evaluator sees a canonical pair. No inferred
        # inversion flag or textual job order can affect the branch here.
        job, branch, values = execute(dict(**program, jobs=choices, reverse=False), obs)
        return self.record(goal, obs, job, branch, choices, method="slots",
                           program=program, values=values, truth=not bool(branch),
                           true_job=JOBS[choices[0]], false_job=JOBS[choices[1]])
