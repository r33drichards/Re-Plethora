"""Frozen V9 inference contracts on synthetic inputs and one development quartet."""
import gzip
import json
import unittest

import torch

from ..world import ACTIONS, World
from .policy import HERE, Policy
from .slots import bind, features, structure, words

IF = "If the number of gold blocks is greater than two, mine the ore ahead. Otherwise mine the ore above."
UNLESS = "Unless the number of gold blocks is greater than two, mine the ore above. Otherwise mine the ore ahead."


def reading(n):
    panel = [[x,0,-3,"gold_block" if x<n else "stone"] for x in range(3)]
    return World(dict(facing="north", fuel=21, items=[], drops=[],
                      blocks=[[0,0,-1,"iron_ore"], [0,1,0,"iron_ore"], *panel])).observe()


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with torch.random.fork_rng(devices=[]):
            cls.model = Policy()

    def setUp(self):
        self.model.reset()

    def action(self, goal, obs):
        return ACTIONS[int(self.model.logits([(goal,obs)])[0].argmax())]

    def test_assignment_inputs_omit_jobs_operands_and_comparison(self):
        left = structure(["k.gold_block","q.gt","k.2","a.dig","d.left","c.other","a.move","d.front"],
                         words("gold exceeds two dig left otherwise move ahead"))
        right = structure(["k.first","q.lt","k.8","a.move","d.back","c.other","a.dig","d.above"],
                          words("first below eight move back otherwise dig above"))
        self.assertEqual(left, ["test","action","c.other","action"])
        self.assertEqual(features(left),features(right))

    def test_bijection_compares_both_scores_not_independent_argmax(self):
        tags = ["k.gold_block","q.gt","k.2","a.dig","d.front","c.other","a.dig","d.above"]
        tokens = words("gold exceeds two dig ahead otherwise dig above")
        # Both jobs prefer true. The second has a larger advantage there.
        result = bind(tags,tokens,lambda _: torch.tensor([[4.,3.],[4.,0.]]))
        self.assertEqual((result["true_job"],result["false_job"]),(4,0))
        self.assertEqual(result["text_order"],["dig front","dig above"])

    def test_same_goal_different_readings_and_reversed_order(self):
        for goal in (IF,UNLESS):
            for count,expected in ((2,"digUp"),(3,"dig")):
                self.model.reset()
                self.assertEqual(self.action(goal,reading(count)),expected)
                details = self.model.details
                self.assertEqual(details["method"],"slots")
                self.assertEqual(details["values"],[count,2])
                self.assertEqual(details["truth"],count>2)
                self.assertEqual(details["alternatives"],["dig front","dig above"])
                self.assertEqual(details["job"],details["alternatives"][details["branch"]])

    def test_same_reading_swapped_jobs_change_action_but_not_slot_scores(self):
        obs = reading(3)
        self.assertEqual(self.action(IF,obs),"dig")
        slots = self.model.details["program"]["slot_logits"]
        self.model.reset()
        swap = "If the number of gold blocks is greater than two, mine the ore above. Otherwise mine the ore ahead."
        self.assertEqual(self.action(swap,obs),"digUp")
        self.assertEqual(self.model.details["program"]["slot_logits"],slots)

    def test_commitment_survives_changed_counts_until_reset(self):
        self.assertEqual(self.action(IF,reading(2)),"digUp")
        self.assertEqual(self.action(IF,reading(3)),"digUp")
        self.assertEqual(self.model.details["values"],[2,2])
        with self.assertRaises(ValueError):
            self.action(UNLESS,reading(3))
        self.model.reset()
        self.assertEqual(self.action(IF,reading(3)),"dig")

    def test_unsupported_and_incomplete_instructions_fall_back(self):
        for goal in (IF.replace("greater than two","odd"), IF.split(" Otherwise")[0]):
            self.model.reset()
            self.assertIsNone(self.model.program(goal))
            self.model.commit(goal,reading(3))
            self.assertEqual(self.model.details["method"],"v8")
            self.assertNotIn("program",self.model.details)

    def test_development_quartet_both_orders_and_readings(self):
        with gzip.open(HERE/"development.jsonl.gz","rt") as stream:
            case = next(json.loads(line) for line in stream if "dev-2-0117" in line)
        for goal in case["goals"]:
            for fixture,plan,job in zip(case["worlds"],case["plans"],case["jobs"],strict=True):
                self.model.reset()
                w = World(fixture)
                for expected in plan:
                    chosen = self.action(goal,w.observe())
                    self.assertEqual(self.model.job,job)
                    self.assertEqual(chosen,expected)
                    self.assertTrue(w.step(chosen))
                self.assertTrue(w.stopped)
