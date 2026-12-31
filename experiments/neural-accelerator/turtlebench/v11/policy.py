"""V11 and subsequent development iterations. Older policies stay frozen."""
from pathlib import Path
import json

import numpy as np
import torch

from ..v8.policy import restore
from ..v8.spatial import JOBS
from ..lab.reader import Reader
from ..v9.slots import words, windows, head
from ..v10.policy import Policy as V10
from ..v10.spatial import evaluate
from .binding import bind

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE/"policy.npz"


class Policy(V10):
    def __init__(self,engine=None,weights=WEIGHTS):
        super().__init__(engine=engine)
        with np.load(weights,allow_pickle=False) as z:
            self.lex = json.loads(str(z["vocab"]))
            self.labels = z["tags"].tolist()
            self.bound_slot = restore(head(),z,"slot")
            net = Reader(len(self.lex)+2,int(z["width"]),len(self.labels))
            self.tagger = restore(net,z,"reader")

    def program11(self,goal):
        tokens = words(goal)
        if not tokens:
            return
        seq = windows(self.lex,tokens)
        labels = self.tagger(seq).argmax(1).tolist()
        roles = [self.labels[i] if w!=1 else "_" for i,w in zip(labels,seq[:,2].tolist(),strict=True)]
        return bind(roles,tokens,self.bound_slot)

    @torch.inference_mode()
    def commit(self,goal,obs):
        program = self.program11(goal)
        if not program:
            return super().commit(goal,obs)
        yes,no = program["true_job"],program["false_job"]
        truth,values,counts = evaluate(program,obs)
        return self.record(goal,obs,yes if truth else no,int(not truth),[yes,no],
                           method="bound",program=program,values=values,counts=counts,
                           truth=truth,true_job=JOBS[yes],false_job=JOBS[no])
