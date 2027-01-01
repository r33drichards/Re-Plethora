"""Local arithmetic and selective abstention on top of the frozen V23 policy."""
import json
from pathlib import Path
import numpy as np
import torch

from ..v8.policy import restore
from ..v8.spatial import JOBS
from ..v9.slots import words
from ..v17.policy import Policy as V23, Reader, windows
from ..world import ACTIONS
from .logic import compile_math, evaluate

HERE=Path(__file__).resolve().parent
PARENT=HERE.parent/"v17/challenger.npz"
WEIGHTS=HERE/"policy.npz"


class Policy(V23):
    def __init__(self,engine=None,weights=WEIGHTS):
        super().__init__(engine=engine,weights=PARENT)
        with np.load(weights,allow_pickle=False) as z:
            self.lex26=json.loads(str(z["vocab"]))
            self.tags26=z["tags"].tolist()
            self.radius26=int(z["radius"])
            net=Reader(len(self.lex26)+2,int(z["width"]),len(self.tags26),self.radius26)
            self.reader26=restore(net,z,"reader")

    @torch.inference_mode()
    def annotate26(self,tokens):
        x=windows(self.lex26,tokens,self.radius26)
        logits=self.reader26(x)
        regions=logits[:,:4].argmax(1).tolist()
        tags=[self.tags26[k] if w!=1 else "_" for k,w in
              zip(logits[:,4:].argmax(1).tolist(),x[:,self.radius26].tolist(),strict=True)]
        return tags,regions

    @torch.inference_mode()
    def program26(self,goal):
        tokens=words(goal)
        if not tokens:return None,None
        tags,regions=self.annotate26(tokens)
        return compile_math(tags,tokens,regions,self.slot17)

    @torch.inference_mode()
    def commit(self,goal,obs):
        p,reason=self.program26(goal)
        if p:
            try:
                truth,values,counts=evaluate(p,obs)
            except ZeroDivisionError:
                reason="zero_divisor"
            else:
                yes,no=p["true_job"],p["false_job"]
                branch=int(not truth)
                return self.record(goal,obs,(yes,no)[branch],branch,[yes,no],method="math",
                    program=p,values=values,counts=counts,truth=truth,true_job=JOBS[yes],
                    false_job=JOBS[no],objective=p["goals"][branch])
        if not reason:
            return super().commit(goal,obs)
        self.text,self.opening,self.job=goal,obs,-1
        self.details=dict(route="abstain",method="abstain",job=None,alternatives=[],
                          branch=None,progress=0,reason=reason)
        return self.job

    @torch.inference_mode()
    def logits(self,data):
        if len(data)!=1:raise ValueError("Expected one observation")
        goal,obs=data[0]
        if self.opening is None:self.commit(goal,obs)
        if self.text!=goal:raise ValueError("Reset before a new instruction")
        if self.job!=-1:return super().logits(data)
        out=torch.zeros((1,len(ACTIONS)))
        out[0,ACTIONS.index("stop")]=20
        return out
