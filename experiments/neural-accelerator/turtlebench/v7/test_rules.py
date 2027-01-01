"""Check generated rule semantics without loading any evaluation suite or weights."""
from collections import Counter, defaultdict
import unittest

from ..world import ACTIONS, World, compact
from .rules import DEV, TRAIN, SPLITS, groups, verify


class TrainingRules(unittest.TestCase):
    @staticmethod
    def execute(fixture, sequence):
        w = World(fixture)
        for action in sequence:
            if not w.step(action):
                raise AssertionError((fixture, sequence, action, w.errors))
        return w

    def test_all_witnesses_and_cross_goal_contracts(self):
        # Check candidate generators before the training builder removes overlaps.
        rules = {r for domain in TRAIN.values() for r in domain}
        held = {r for domain in DEV.values() for r in domain}
        self.assertEqual((len(rules), len(held)), (20, 4))
        self.assertTrue(rules.isdisjoint(held))
        for split in SPLITS:
            seen = Counter()
            for row in groups(split):
                fixture, choices = row["fixture"], row["choices"]
                self.assertNotIn("goal", fixture)
                self.assertGreaterEqual(len(choices), 4)
                self.assertGreaterEqual(len({c["plan"][0] for c in choices}), 2)
                states, prompts = set(), set()
                for c in choices:
                    texts = set([c["goal"]] + c["rewrites"])
                    self.assertEqual(len(texts), 3)
                    self.assertFalse(texts & prompts)
                    prompts |= texts
                    self.assertTrue(set(c["plan"]) <= set(ACTIONS))
                    self.assertLessEqual(len(c["plan"]), fixture["budget"])
                    seen[c["rule"]] += 1
                    world = self.execute(fixture, c["plan"])
                    final = world.state()
                    final.pop("fuel")
                    self.assertNotIn(compact(final), states)
                    states.add(compact(final))
                    for other in choices:
                        # No command, prompt, ID or model output is available to the checker.
                        rule = {k:other[k] for k in ("rule", "args")}
                        self.assertEqual(verify(fixture, rule, world), c is other,
                                         (row["site"], c["goal"], other["goal"]))
            self.assertEqual(set(seen), held if split=="rule" else rules)
            self.assertEqual(sum(seen.values()), dict(train=9000,layout=1200,rule=800)[split])

    def test_bad_histories_fail_cleanly(self):
        row = next(groups("train"))
        f, challenge = row["fixture"], row["choices"][0]
        w = self.execute(f, challenge["plan"][:-1])
        self.assertFalse(verify(f, challenge, w))
        self.assertTrue(w.step("stop"))
        self.assertTrue(verify(f, challenge, w))
        w.fuel -= 1
        self.assertFalse(verify(f, challenge, w))
        w.fuel += 1
        w.errors.append("failed command")
        self.assertFalse(verify(f, challenge, w))
        w.errors.clear()
        # A repaired final state cannot excuse an unauthorized extra edit.
        w.edits.append(("dig", (0, 1, 0)))
        self.assertFalse(verify(f, challenge, w))

    def test_accept_alternative_valid_commands(self):
        row = next(groups("train"))
        f, c = row["fixture"], row["choices"][0]
        world = self.execute(f, ["turnRight", "turnLeft"]+c["plan"])
        self.assertTrue(verify(f, c, world))

    def test_state_matters_with_the_same_words(self):
        paths = defaultdict(set)
        for row in groups("train"):
            for c in row["choices"]:
                for text in [c["goal"]] + c["rewrites"]:
                    paths[c["rule"], text].add(tuple(c["plan"]))
        varying = {rule for (rule, _), values in paths.items() if len(values) > 1}
        self.assertTrue({"sample", "seam", "sow", "supply", "clear", "range",
                         "panel", "align", "edge", "steer", "equip"} <= varying)


if __name__ == "__main__":
    unittest.main()
