"""Language augmentation checks using training corpora only."""
import json
import unittest

from .rewrite import _ROOT, _sources, alternatives


class RewriteTests(unittest.TestCase):
    def test_requires_known_instruction_and_family(self):
        replay, _ = _sources()
        family, goal = min(replay)
        self.assertEqual(alternatives(goal + " Wait.", family), [])
        self.assertEqual(alternatives(goal, "unknown"), [])

    def test_replay_variants_separate_from_original_wordings(self):
        replay, choices = _sources()
        original = {g for _, g in replay}
        variants = {}
        for family, goal in sorted(replay):
            bank = alternatives(goal, family)
            self.assertEqual(len(set(bank)), 6)
            self.assertEqual(variants.setdefault(family, set(bank)), set(bank))
            self.assertTrue(original.isdisjoint(bank))
        for family, goal in choices:
            self.assertNotIn(goal, original)
            self.assertTrue(original.isdisjoint(alternatives(goal, family)))

    def test_no_cross_goal_conflicts_within_site(self):
        with (_ROOT / "v5/data/train.jsonl").open() as rows:
            for row in map(json.loads, rows):
                targets = {}
                for choice in row["choices"]:
                    goal = choice["goal"]
                    bank = alternatives(goal, choice["family"])
                    self.assertIn(len(bank), (0, 2))
                    self.assertEqual(len(bank), len(set(bank)))
                    self.assertNotIn(goal, bank)
                    for text in [goal, *bank]:
                        self.assertEqual(
                            targets.setdefault(text, choice["plan"]),
                            choice["plan"], (row["site"], text)
                        )
