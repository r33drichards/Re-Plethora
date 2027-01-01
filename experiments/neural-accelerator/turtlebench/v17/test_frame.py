"""Invariants of the goal representation, boundary decoder and development selection."""
import unittest
import torch
from .frame import interval,compile_frame,Goal,objectives
from .policy import windows
from .select import decide
from ..v8.spatial import JOBS
from ..v10.spatial import evaluate
from ..v9.language import unpack


def fixture():
    pieces=[("there is:q.eq an old note to move:a.move left:d.left .",0),
            ("gold:k.gold_block on the right:s.right exceeds:q.gt one:k.1",1),
            ("if:c.if false:c.no",3),("place:a.place glass:b.glass below:d.below",2),
            ("if:c.if true:c.yes",3),("move:a.move left:d.left",2)]
    words,labels,regions=[],[],[]
    for text,reg in pieces:
        plain,tags=unpack(text)
        words.extend(plain.split())
        labels.extend(tags)
        regions.extend([reg]*len(tags))
    return words,labels,regions


class Frames(unittest.TestCase):
    def test_role_mask(self):
        tokens,labels,regions=fixture()
        slot=lambda x:torch.tensor([[0.,1.],[1.,0.]])
        self.assertIsNone(compile_frame(labels,tokens,regions,slot,use_boundaries=False))
        p=compile_frame(labels,tokens,regions,slot)
        self.assertEqual(p["span"],[9,15])
        self.assertEqual(p["goals"][0]["verb"],"move")
        self.assertEqual(p["goals"][0]["finish"],[0,0,-1])
        self.assertEqual(p["goals"][1]["material"],"glass")
        self.assertEqual(p["goals"][1]["effect"],"glass")
        self.assertEqual(p["goals"][1]["finish"],[0,0,0])
        self.assertEqual(JOBS[p["true_job"]],"move left")
        self.assertEqual(JOBS[p["false_job"]],"glass below")
        obs=dict(blocks=[[1,0,-2,"gold_block"]],items=[],fuel=20,facing="north")
        self.assertFalse(evaluate(p,obs)[0])
        obs["blocks"].append([2,0,-2,"gold_block"])
        self.assertTrue(evaluate(p,obs)[0])

    def test_no_condition(self):
        self.assertIsNone(interval([0,2,2,3,0]))
        self.assertEqual(interval([0,1,1,0,1,1,0,2]),(1,6))
        self.assertEqual(interval([0,1,1,2,1,1,1]),(4,7))

    def test_goal_constraints(self):
        self.assertIsNone(objectives(["a.move","d.left","d.right","a.dig","d.front"]))
        self.assertIsNone(objectives(["a.place","d.left","a.dig","d.right"]))
        self.assertIsNone(objectives(["a.move","d.left","a.move","d.left"]))
        for i,name in enumerate(JOBS):
            op,direction=name.split()
            g=Goal(op if i<12 else "place",direction,"" if i<12 else op,0,2)
            self.assertEqual(g.job(),i)

    def test_windows(self):
        self.assertEqual(windows({"left":2},["left","unknown"],2).tolist(),
                         [[0,0,2,1,0],[0,2,1,0,0]])

    def test_stop(self):
        def screen(scores):
            return [dict(version=i+17,eligible=True,dev=dict(complete=n,passed=n*4)) for i,n in enumerate(scores)]
        with self.assertRaises(ValueError):
            decide(screen([70,84,73,90]))
        winner,late,record=decide(screen([70,84,73,90,89,92]))
        self.assertEqual((winner["version"],late["version"],record[-1]["streak"]),(22,22,2))
        with self.assertRaises(AssertionError):
            decide(screen([70,84,73,84,90]))
