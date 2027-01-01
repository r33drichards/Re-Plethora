"""Fast checks using the original definitions. No simulation or server required."""

import unittest

from ...mc_harbor.v4 import CONTROL, NAMES
from .compare import divergence, mark_instructions, prompt_breakdown
from .jobs import PROFILES, source_rows, specifications


class FullComparisonTest(unittest.TestCase):
    def test_partition(self):
        jobs = specifications()
        self.assertTrue(all(s["profiles"] == PROFILES for s in jobs))
        self.assertEqual([len(s["cases"]) for s in jobs], [2, 80, 79, 80, 79])
        source = source_rows()
        self.assertEqual(
            [c["id"] for c in jobs[0]["cases"]],
            [c["id"] for suite, c in source if suite in (CONTROL, NAMES[0])],
        )
        by_id = {c["id"]: c for s in jobs for c in s["cases"]}
        self.assertEqual(len(by_id), 320)
        for _, case in source:
            for key in ("family", "fixture", "target", "flexible"):
                self.assertEqual(case.get(key), by_id[case["id"]].get(key))

    def test_prompt_membership(self):
        rows = [dict(goal=row["fixture"]["goal"]) for suite, row in source_rows() if suite != CONTROL]
        mark_instructions(rows)
        self.assertEqual(sum(r["wording"] == "unseen" for r in rows), 215)

    def test_distinct_prompt_groups(self):
        samples = [
            dict(id=str(i), goal=g, wording="unseen", v4_success=a, wording_success=b, both_success=b)
            for i, (g, a, b) in enumerate([("x", False, True), ("x", False, True), ("y", True, False)])
        ]
        groups = prompt_breakdown(samples)
        self.assertEqual([(r["goal"], r["cases"]) for r in groups], [("x", 2), ("y", 1)])
        self.assertEqual(sum(r["wording"] / r["cases"] for r in groups), 1)
        self.assertEqual(sum(r["v4"] / r["cases"] for r in groups), 1)

    def test_divergence(self):
        def example(actions, success):
            return dict(
                trace=[dict(action=a, obs={}, features=[0] * 197) for a in actions], success=success
            )

        a = example(["dig", "stop"], True)
        b = example(["dig", "forward", "stop"], False)
        self.assertEqual(divergence(a, b)["outcome"], "gain")
        self.assertEqual(divergence(b, a)["outcome"], "loss")
        self.assertEqual(divergence(a, b)["first_action_difference"], 2)
        self.assertIsNone(divergence(a, a)["first_action_difference"])


if __name__ == "__main__":
    unittest.main()
