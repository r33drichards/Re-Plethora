"""Cheap structural checks for the shared-start benchmark. No Minecraft or torch required."""

import re
import unittest
from collections import Counter, defaultdict

from ..world import ACTIONS, compact
from .compare import observation
from .jobs import HERE, PROFILES, read, specifications


def objective(target):
    state = dict(target.get("state", target))
    # Do not count an inventory permutation or a different fuel cost as a new goal.
    state.pop("fuel", None)
    items = state.pop("items", state.pop("inventory", []))
    totals = Counter()
    for _, name, qty in items:
        totals[name] += qty
    return compact(dict(state, items=dict(totals)))


class ContrastTest(unittest.TestCase):
    def setUp(self):
        self.cases = read(HERE / "benchmark.json")["cases"]

    def test_goals(self):
        self.assertEqual(len(self.cases), 480)
        goals = {re.sub("[^a-z0-9]", "", c["fixture"]["goal"].lower()) for c in self.cases}
        self.assertNotIn("", goals)
        self.assertEqual(len(goals), len(self.cases))
        self.assertEqual(len({c["family"] for c in self.cases}), 50)
        sites = defaultdict(list)
        for c in self.cases:
            sites[c["site"]].append(c)
            self.assertLessEqual(len(c["plan"]), c["fixture"]["budget"])
            self.assertEqual(c["plan"][-1], "stop")
            self.assertNotIn("stop", c["plan"][:-1])
            self.assertTrue(set(c["plan"]) <= set(ACTIONS))
        self.assertEqual(len(sites), 120)
        self.assertEqual(Counter(c["group"] for c in self.cases), dict.fromkeys(
            ("industry", "building", "green", "routes"), 120
        ))
        for site, rows in sites.items():
            with self.subTest(site=site):
                self.assertEqual(len(rows), 4)
                self.assertEqual(len({compact({k: v for k, v in r["fixture"].items()
                                               if k != "goal"}) for r in rows}), 1)
                self.assertEqual(len({objective(r["target"]) for r in rows}), 4)
                self.assertGreaterEqual(len({r["plan"][0] for r in rows}), 2)

    def test_jobs(self):
        jobs = specifications()
        self.assertEqual(len(jobs), 5)
        all_rows = [c for j in jobs for c in j["cases"]]
        self.assertCountEqual([c["id"] for c in self.cases], [c["id"] for c in all_rows])
        self.assertEqual(len({c["id"] for c in all_rows}), len(all_rows))
        for i, job in enumerate(jobs):
            self.assertEqual(job["profiles"], PROFILES)
            self.assertEqual({4}, set(Counter(c["site"] for c in job["cases"]).values()))
            self.assertEqual(any(c["family"] == "beacon-build" for c in job["cases"]), i == 0)

    def test_entity_order(self):
        obs = dict(facing="north", entities=[[1, 0, 0, "coal", 1], [1, 0, 1, "iron", 3]])
        self.assertEqual(observation(obs), observation(dict(obs, entities=obs["entities"][::-1])))
        self.assertNotEqual(observation(obs), observation(dict(obs, entities=obs["entities"][:1])))
        self.assertNotEqual(observation(obs), observation(dict(obs, facing="east")))


if __name__ == "__main__":
    unittest.main()
