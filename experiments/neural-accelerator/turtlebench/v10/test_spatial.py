"""Synthetic unit checks for V10's executable conditions. No evaluation inputs."""
import unittest

from ..world import HEADINGS, DIRECTIONS
from .policy import Policy
from .spatial import Scene, evaluate, expression, RELATIONS, action_jobs


def opening(heading=0):
    f, r = DIRECTIONS[heading], DIRECTIONS[(heading+1)%4]
    blocks = [[f[0]*d+r[0]*c, 0, f[2]*d+r[2]*c, mat+"_block"]
              for d,c,mat in [(3,-2,"gold"),(3,0,"gold"),(4,-1,"gold"),(4,1,"iron"),
                              (5,2,"diamond"),(5,0,"emerald")]]
    return dict(facing=HEADINGS[heading], fuel=200, blocks=blocks+[[0,1,2,"gold_block"]],
                items=[[1,"glass",7],[2,"bricks",4],[4,"glass",1]])


def parse(markers):
    return expression(markers.split())


class Geometry(unittest.TestCase):
    def test_rotation(self):
        keys = {"gold_block.near":2, "gold_block.near.left":1, "gold_block.near.center":1,
                "gold_block.total":3, "gold_block.midrow":1, "gold_block.left":2,
                "iron_block.right":1, "diamond_block.far.east_edge":1, "gold_block.west_edge":1,
                "iron_block.center":0, "emerald_block.far":1, "diamond_block.midrow":0,
                "inventory":12,"first":7,"second":4,"glass":8,"bricks":4,"fuel":200,"3":3}
        for h in range(4):
            scene = Scene(opening(h))
            self.assertEqual({k:scene.count(k) for k in keys}, keys)

    def test_empty(self):
        scene = Scene({**opening(), "blocks":[], "items":[]})
        self.assertEqual([scene.count(k) for k in ["gold_block.midrow","first","bricks"]],[0]*3)

    def test_signed_terms(self):
        expr = parse("k.iron_block s.right o.sub k.gold_block s.left o.add k.second q.lt k.first o.sub k.2")
        self.assertEqual(evaluate(expr,opening()),(True,[3,5],[[1,2,4],[7,2]]))
        expr = parse("k.iron_block s.right o.sub k.gold_block s.left q.gt k.0")
        self.assertEqual(evaluate(expr,opening()),(False,[-1,0],[[1,2],[0]]))

    def test_shared_material(self):
        threshold = parse("q.ge k.2 k.gold_block s.near")
        self.assertEqual(evaluate(threshold,opening())[0],True)
        pivot = parse("q.gt k.gold_block s.left pivot s.right")
        self.assertEqual(evaluate(pivot,opening()),(True,[2,0],[[2],[0]]))

    def test_invalid(self):
        for text in ("k.1 q.lt k.2","s.left k.gold_block s.right q.gt k.0",
                     "k.iron_block s.left q.gt s.left", "k.1 o.sub q.ge k.3",
                     "s.left k.gold_block q.gt k.0 q.eq k.1", "s.near k.1 q.lt k.2",
                     "k.first o.add k.1 o.add k.2 o.add k.3 q.lt k.4"):
            self.assertIsNone(parse(text))
        self.assertIsNone(action_jobs("a.move d.front a.move d.front".split()))

    def test_equality(self):
        self.assertEqual({k for k,cmp in RELATIONS.items() if cmp(3,3)}, {"ge","le","eq"})

    def test_trained_composition(self):
        model = Policy()
        goal = "If the count of gold blocks in the middle column of the closest row is greater than zero, " \
               "mine the ore directly ahead. Otherwise dig the ore above. Leave all other blocks alone."
        program = model.parse(goal)
        self.assertEqual((program["true_job"],program["false_job"]),(0,4))
        self.assertEqual(evaluate(program,opening()),(True,[1,0],[[1],[0]]))
        self.assertIsNone(model.parse("Mine the ore directly ahead."))
