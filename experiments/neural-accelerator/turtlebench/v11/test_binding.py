"""Behavioral checks for scope boundaries, binding and the predeclared stopping rule."""
import unittest
import torch

from ..v10.spatial import expression, action_jobs, evaluate
from .binding import bind, scoped
from .select import decide


def sample(goal,markers):
    words=goal.split()
    annotated=markers.split()
    assert len(words)==len(annotated)
    return scoped(annotated,words)


class BindingTests(unittest.TestCase):
    def test_separate_masks(self):
        tags=sample("gold blocks on the left exceed gold blocks to the right",
                    "k.gold_block _ _ _ d.left q.gt k.gold_block _ _ _ d.right")
        result=expression(tags)
        self.assertEqual(result["operands"],[[["gold_block.left",1]],[["gold_block.right",1]]])
        scene=dict(blocks=[[-1,0,-3,"gold_block"],[0,0,-4,"gold_block"],[1,0,-4,"iron_block"]],
                   items=[],fuel=1,facing="north")
        self.assertEqual(evaluate(result,scene),(True,[1,0],[[1],[0]]))

    def test_shared_noun_and_action_scope(self):
        tags=sample("gold on the left exceeds that on the right . move right if true . move left if false",
                    "k.gold_block _ _ _ q.gt _ _ _ _ _ a.move s.right c.if _ _ a.move s.left c.if _")
        self.assertEqual(action_jobs(tags),[7,9])
        self.assertEqual([tags[13],tags[18]],["c.yes","c.no"])
        self.assertEqual(expression(tags)["operands"][1],[["gold_block.right",1]])

    def test_intersect_and_subtract(self):
        tags=sample("iron nearest on the left minus gold on the far right equals zero",
                    "k.iron_block s.near _ _ _ o.sub k.gold_block _ _ s.far _ q.eq k.0")
        self.assertEqual(expression(tags)["operands"][0],[["iron_block.near.left",1],["gold_block.east_edge",-1]])

    def test_reject_conflicting_masks(self):
        tags=sample("gold on the left on the right exceeds zero","k.gold_block _ _ _ _ _ _ q.gt k.0")
        self.assertIsNone(expression(tags))

    def test_logit_orientation(self):
        tags="k.gold_block s.near q.gt k.1 a.move d.left c.if c.no a.move d.right c.if c.yes".split()
        tokens="gold closest exceeds one move left if false move right if true".split()
        result=bind(tags,tokens,lambda _x:torch.tensor([[0.,2.],[3.,0.]]))
        self.assertEqual((result["true_job"],result["false_job"]),(7,9))

    def test_stopping(self):
        def history(xs):
            return [dict(version=i+11,eligible=True,dev=dict(complete=n,passed=4*n)) for i,n in enumerate(xs)]
        with self.assertRaises(ValueError):
            decide(history([100,103,104]))
        winner,other,progress=decide(history([110,111,113]))
        self.assertEqual((winner["version"],other["version"],progress[-1]["streak"]),(13,13,2))
        self.assertEqual(decide(history([110,108,110]))[0]["version"],11)

    def test_bare_no_threshold(self):
        tags=sample("gold on the right is no more than three","k.gold_block _ _ _ _ _ q.le _ k.3")
        self.assertNotIn("c.no",tags)
        self.assertEqual(expression(tags)["relation"],"le")
