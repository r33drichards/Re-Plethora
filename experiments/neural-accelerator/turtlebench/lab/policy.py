"""A frozen V8 baseline with switchable research interventions."""
import json
from pathlib import Path
import numpy as np
import torch

from ..v8.policy import Policy as V8, restore
from ..v8.net import Controller, classify, language, sensors
from ..v8.spatial import JOBS, scene
from .reader import Reader, compile_tags, execute, windows, words

HERE=Path(__file__).resolve().parent


class Policy(V8):
    def __init__(self,engine=None,weights=None,arrays=None):
        super().__init__(engine=engine)
        if arrays is None:
            with np.load(weights or HERE/"champion.npz", allow_pickle=False) as z:
                arrays=dict(z)
        self.mode=str(arrays["mode"])
        self.reader=None
        if "vocab" in arrays:
            self.vocab=json.loads(str(arrays["vocab"]))
            self.tags=arrays["tags"].tolist()
            net=Reader(len(self.vocab)+2,int(arrays["width"]),len(self.tags))
            self.reader=restore(net,arrays,"reader")
        if "motor.net.0.weight" in arrays:
            self.motor=restore(Controller(64),arrays,"motor")

    def program(self,goal):
        if self.reader is None or not words(goal):return
        frames=windows(self.vocab,goal)
        logits=self.reader(frames)
        labels=[self.tags[i] for i in logits.argmax(1).tolist()]
        if self.mode=="ignore":
            labels=["_" if w==1 else t for t,w in zip(labels,frames[:,2].tolist(),strict=True)]
        return compile_tags(labels)

    def record(self,goal,obs,job,branch,opts,**info):
        self.text,self.opening,self.job=goal,obs,job
        self.details=dict(route="conditional",job=JOBS[job],alternatives=[JOBS[i] for i in opts],
                          branch=branch,progress=0,**info)
        return job

    @torch.inference_mode()
    def commit(self,goal,obs):
        prog=self.program(goal)
        if prog is not None:
            job,branch,values=execute(prog,obs)
            return self.record(goal,obs,job,branch,prog["jobs"],program=prog,values=values,
                               method="program")
        if self.mode in ("gate","integer") and (
                {"if","unless","otherwise","whether","when","else"} & set(words(goal))):
            ids=language([goal])
            if len(words(goal))>=2:
                parts=self.choice.parse(ids)
                objects,counts=sensors([scene(obs)])
                z,_,_=self.choice.reason(parts,objects,counts)
                parts["route"]=torch.tensor([[0.,0.,1.]])
                _,_,opts,b=classify(parts,z,ids)
                options=opts[0].tolist()
                branch=int(b[0])
                if self.mode=="integer":
                    i,j=parts["operands"][0].argmax(1).tolist()
                    a,c=float(counts[0,i]),float(counts[0,j])
                    truth=(a>c,a<c,a==c)[int(parts["relation"].argmax())]
                    branch=int(not truth)^int(parts["inverse"].argmax())
                return self.record(goal,obs,options[branch],branch,options,method=self.mode)
        selected=super().commit(goal,obs)
        self.details["method"]="v8"
        return selected
