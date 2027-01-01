"""Checks on synthetic observations. No eval fixtures required."""
import unittest
from unittest.mock import patch

from ..world import ACTIONS
from .logic import compile_math, expression, evaluate, reduce
from .select import decide
from .policy import Policy


def observation():
    return dict(facing="north", blocks=[[-2,0,-3,"gold_block"],[-1,0,-4,"gold_block"],
        [1,0,-4,"gold_block"],[2,0,-5,"iron_block"],[2,1,-5,"gold_block"]],
        items=[[1,"bricks",7],[2,"glass",3]],fuel=19)


class MathTest(unittest.TestCase):
    def test_operations(self):
        for op,want in dict(mul=21,div=2,mod=1,min=3,max=7,add=10,sub=-4,gap=4).items():
            a,b=(3,7) if op in ("sub","gap") else (7,3)
            self.assertEqual(reduce(op,[a,b]),want)
        for op in ("div","mod"):
            with self.assertRaises(ZeroDivisionError):
                reduce(op,[1,0])
        with self.assertRaises(ValueError):
            reduce("approx",[1,1])

    def test_scanned_values(self):
        for tags,expected in [
            ("m.double k.gold_block s.left q.gt k.second",(True,[4,3],[[2,2],[3]])),
            ("m.dist k.gold_block s.left q.gt s.right",(True,[3,1],[[3],[1]])),
            ("m.gap k.first sep k.second q.eq m.mul k.2 k.2",(True,[4,4],[[7,3],[2,2]])),
            ("k.first m.div k.second q.ge m.triple k.gold_block s.near",(False,[2,3],[[7,3],[3,1]])),
        ]:
            program=expression(tags.split())
            self.assertEqual(evaluate(program,observation()),expected)
            east=observation()
            east.update(facing="east",blocks=[[-z,y,x,m] for x,y,z,m in east["blocks"]])
            self.assertEqual(evaluate(program,east),expected)

    def test_bad_arity(self):
        for text in ["m.mul k.1 q.le k.2","m.gap k.1 k.2 k.3 q.le k.2",
                     "m.div k.first s.left k.2 q.gt k.1","m.dist k.fuel q.lt k.1",
                     "m.max k.1 k.2 q.eq q.ne k.3","m.gap m.min k.1 k.2 q.ne k.3"]:
            self.assertIsNone(expression(text.split()))

    def test_immediate_stop(self):
        policy=Policy()
        refusal=({"operators":["mod","id"],"operands":[["first","0"],["1"]],"relation":"eq"},None)
        with patch.object(policy,"program26",return_value=refusal):
            logits=policy.logits([("synthetic",observation())])
        self.assertEqual(policy.details["reason"],"zero_divisor")
        self.assertEqual(ACTIONS[logits.argmax().item()],"stop")
        self.assertEqual(policy.job,-1)
        with self.assertRaises(ValueError):
            policy.logits([("another",observation())])
        policy.reset()
        self.assertIsNone(policy.opening)

    def test_only_active_condition_triggers(self):
        tags=["unsupported","_","_","c.yes","a.mine","c.no","a.dig"]
        self.assertEqual(compile_math(tags,["x"]*7,[0,1,1,3,2,3,2],None),(None,None))
        self.assertEqual(compile_math(tags,["x"]*7,[1,1,1,3,2,3,2],None),(None,"unsupported"))

    def test_two_slow_improvements(self):
        def row(v,n,eligible=True):
            return dict(version=v,eligible=eligible,dev=dict(complete=n,passed=n*4))
        candidates=[row(26,200),row(27,202),row(28,205),row(29,206),row(30,211,False)]
        with self.assertRaises(ValueError):
            decide(candidates[:-1])
        best,later,progress=decide(candidates)
        self.assertEqual(best["version"],29)
        self.assertEqual(best,later)
        self.assertEqual([r["streak"] for r in progress],[1,0,1,2])
        with self.assertRaises(AssertionError):
            decide(candidates+[row(31,255)])
