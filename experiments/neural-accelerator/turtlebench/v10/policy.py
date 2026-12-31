"""Read spatial and arithmetic conditions first, preserving the frozen V9 fallback."""
from pathlib import Path
import json

import numpy as np
import torch

from ..v8.policy import restore
from ..v8.spatial import JOBS
from ..lab.reader import Reader
from ..v9.policy import Policy as V9
from ..v9.slots import words, windows
from .spatial import bind, evaluate

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE/"policy.npz"


class Policy(V9):
    def __init__(self, engine=None, weights=WEIGHTS):
        super().__init__(engine=engine)
        with np.load(weights, allow_pickle=False) as data:
            self.lexicon = json.loads(str(data["vocab"]))
            self.roles = data["tags"].tolist()
            net = Reader(len(self.lexicon)+2,int(data["width"]),len(self.roles))
            self.spatial_reader = restore(net,data,"reader")

    def parse(self, goal):
        tokens = words(goal)
        if not tokens:
            return
        seq = windows(self.lexicon,tokens)
        logits = self.spatial_reader(seq)
        tags = [self.roles[i] if w!=1 else "_"
                for i,w in zip(logits.argmax(1).tolist(),seq[:,2].tolist(),strict=True)]
        return bind(tags,tokens,self.slot)

    @torch.inference_mode()
    def commit(self, goal, obs):
        program = self.parse(goal)
        if not program:
            return super().commit(goal,obs)
        yes, no = program["true_job"],program["false_job"]
        truth, values, counts = evaluate(program,obs)
        return self.record(goal,obs,yes if truth else no,int(not truth),[yes,no],
                           method="spatial", program=program, values=values, counts=counts,
                           truth=truth, true_job=JOBS[yes], false_job=JOBS[no])
