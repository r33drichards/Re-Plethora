"""Language-to-job commitment, with separate closed-loop execution or V6 fallback."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import torch

from ..v6 import policy as previous
from .net import Controller, Decision, ROUTES, classify, language, sensors
from .spatial import JOBS, KEYS, commit_state, features, scene

HERE=Path(__file__).resolve().parent
WEIGHTS=HERE/"policy.npz"


def restore(net,path,letter):
    net.load_state_dict({k:torch.from_numpy(path[letter+"."+k]) for k in net.state_dict()})
    return net.eval()


class Policy:
    """Call reset before starting a new episode. No world data persist across resets."""
    def __init__(self,weights=WEIGHTS,engine=None):
        with np.load(weights,allow_pickle=False) as data:
            if str(data["parent"])!=sha256(previous.WEIGHTS.read_bytes()).hexdigest():
                raise ValueError("Incorrect frozen parent checkpoint")
            width=int(data["width"])
            self.choice=restore(Decision(width),data,"choice")
            self.motor=restore(Controller(width),data,"motor")
        self.parent=previous.Policy(engine=engine)
        self.reset()

    def reset(self):
        self.opening=None
        self.text=None
        self.details={}
        self.job=None
        self.step=0

    @torch.inference_mode()
    def commit(self,goal,obs):
        self.text=goal
        self.opening=obs
        ids=language([goal])
        tokens,counts=sensors([scene(obs)])
        parsed=self.choice.parse(ids)
        z,_,attention=self.choice.reason(parsed,tokens,counts)
        route,selected,opts,branch=classify(parsed,z,ids)
        r=int(route[0])
        self.job=int(selected[0]) if r else None
        self.details=dict(route=ROUTES[r],job=JOBS[self.job] if r else None,
                          route_prob=float(parsed["route"][0].softmax(0)[r]),
                          alternatives=[JOBS[int(a)] for a in opts[0]] if r==2 else [],
                          branch=int(branch[0]) if r==2 else None,
                          probability=float(z[0].sigmoid()) if r==2 else None,
                          progress=0)
        if r==2:
            self.details.update(operands=[KEYS[int(i)] for i in parsed["operands"][0].argmax(1)],
                                relation=("greater","less","equal")[int(parsed["relation"][0].argmax())],
                                inverted=bool(parsed["inverse"][0].argmax()),
                                attention=attention[0].tolist())
        return self.job

    @torch.inference_mode()
    def logits(self,data):
        if len(data)!=1:
            raise ValueError("Pass one observation for this episode")
        goal,obs=data[0]
        if self.opening is None:
            self.commit(goal,obs)
        if self.text!=goal:
            raise ValueError("Instruction changed without an episode reset")
        self.details=dict(self.details,progress=self.step)
        self.step+=1
        if self.job is None:
            return self.parent.logits(data)
        state=commit_state(self.job,self.opening,obs)
        return self.motor(torch.from_numpy(state)[None])
