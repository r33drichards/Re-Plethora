"""Local goal extraction and execution. The frozen V14 stack handles unsupported inputs."""
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from ..v8.policy import restore
from ..v8.spatial import JOBS
from ..v9.slots import words, head
from ..v10.spatial import evaluate
from ..v11.policy import Policy as V14
from .frame import compile_frame

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent/"v11/challenger.npz"
WEIGHTS = HERE/"policy.npz"


class Reader(nn.Module):
    def __init__(self,size,width,num_tags,radius):
        super().__init__()
        self.embed=nn.Embedding(size,width//2,padding_idx=0)
        self.net=nn.Sequential(nn.Linear((2*radius+1)*(width//2),width),nn.SiLU(),nn.Linear(width,num_tags+4))

    def forward(self,x):
        return self.net(self.embed(x).flatten(1))


def windows(lex,tokens,radius):
    pad=[0]*radius
    return torch.tensor(pad+[lex.get(w,1) for w in tokens]+pad).unfold(0,2*radius+1,1)


class Policy(V14):
    def __init__(self,engine=None,weights=WEIGHTS):
        super().__init__(engine=engine,weights=PARENT)
        with np.load(weights,allow_pickle=False) as z:
            self.lex17=json.loads(str(z["vocab"]))
            self.tags17=z["tags"].tolist()
            self.radius=int(z["radius"])
            net=Reader(len(self.lex17)+2,int(z["width"]),len(self.tags17),self.radius)
            self.reader17=restore(net,z,"reader")
            self.slot17=restore(head(),z,"slot")

    @torch.inference_mode()
    def annotate(self,tokens):
        x=windows(self.lex17,tokens,self.radius)
        logits=self.reader17(x)
        regions=logits[:,:4].argmax(1).tolist()
        tags=[self.tags17[k] if w!=1 else "_" for k,w in
              zip(logits[:,4:].argmax(1).tolist(),x[:,self.radius].tolist(),strict=True)]
        return tags,regions

    @torch.inference_mode()
    def program17(self,goal,*,use_boundaries=True):
        tokens=words(goal)
        if not tokens:
            return
        tags,regions=self.annotate(tokens)
        return compile_frame(tags,tokens,regions,self.slot17,use_boundaries=use_boundaries)

    @torch.inference_mode()
    def commit(self,goal,obs):
        program=self.program17(goal)
        if not program:
            return super().commit(goal,obs)
        yes,no=program["true_job"],program["false_job"]
        truth,values,counts=evaluate(program,obs)
        branch=int(not truth)
        return self.record(goal,obs,(yes,no)[branch],branch,[yes,no],
                           method="framed",program=program,values=values,counts=counts,
                           truth=truth,true_job=JOBS[yes],false_job=JOBS[no],
                           objective=program["goals"][branch])
