"""Stateful inference contracts, independent of Minecraft evaluation labels."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from .net import Controller, Decision
from .policy import Policy, features
from .spatial import JOBS
from .train import PARENT
from ..world import ACTIONS, World, compact


class SyntheticEncoder:
    def encode(self,goals):
        return np.zeros((len(goals),512),np.float32)


class PolicyTest(unittest.TestCase):
    def policy(self,route):
        # Force a deterministic route while preserving the actual learned decision interface.
        with torch.random.fork_rng():
            torch.manual_seed(6)
            choice=Decision(24)
            motor=Controller(24)
        with torch.no_grad():
            choice.route.weight.zero_()
            choice.route.bias.zero_()
            choice.route.bias[route]=15
        arrays={"parent":np.asarray(PARENT),"width":np.asarray(24)}
        for name,net in (("choice",choice),("motor",motor)):
            arrays.update({name+"."+k:v.detach().numpy() for k,v in net.state_dict().items()})
        with tempfile.TemporaryDirectory() as root:
            output=Path(root)/"policy.npz"
            np.savez_compressed(output,**arrays)
            return Policy(weights=output,engine=SyntheticEncoder())

    @staticmethod
    def world():
        return World(dict(blocks=[[5,0,2,"diamond_block"],[0,0,1,"iron_ore"]],
                          facing="south",drops=[],items=[[1,"bricks",4]],fuel=31,budget=12))

    def test_decision_is_remembered(self):
        model=self.policy(2)
        w=self.world()
        goal="If there are three diamonds, move right. Otherwise mine ahead."
        before=w.observe()
        self.assertEqual(features(before),list(compact(before).encode()))
        original=model.logits([(goal,before)])
        metadata=model.details.copy()
        self.assertEqual(metadata["route"],"conditional")
        self.assertEqual(metadata["alternatives"][metadata["branch"]],metadata["job"])
        self.assertIn(metadata["job"],JOBS)
        self.assertTrue(w.step("dig"))
        current=model.logits([(goal,w.observe())])
        self.assertFalse(torch.equal(original,current))
        self.assertEqual(metadata["progress"],0)
        self.assertEqual(model.details,{**metadata,"progress":1})
        with self.assertRaises(ValueError):
            model.logits([("Another request",w.observe())])
        model.reset()
        self.assertIsNone(model.opening)
        self.assertEqual(model.details,{})
        replay=model.logits([(goal,before)])
        self.assertTrue(torch.equal(original,replay))
        self.assertEqual(metadata,model.details)

    def test_general_is_parent(self):
        model=self.policy(0)
        data=[("Do a longer job.",self.world().observe())]
        # Avoid a TACT load with the same cached text vector for both calls.
        model.parent.cache[data[0][0]]=np.zeros(512,np.float32)
        expected=model.parent.logits(data)
        actual=model.logits(data)
        self.assertEqual(actual.size(),(1,len(ACTIONS)))
        self.assertTrue(torch.equal(expected,actual))
        self.assertIsNone(model.details["job"])
