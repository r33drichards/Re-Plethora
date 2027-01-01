"""Audit and dispatch invariants on synthetic requests, without reading any evaluations."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ..world import ACTIONS
from . import collect, jobs


def sources():
    def rows(name, n, normal=0):
        return [dict(id=f"{name}-{i}", site=f"{name}-{i//4}", rule="synthetic", truth=True,
                     family="beacon-build" if i < normal and i % 4 == 0 else "example",
                     fixture={"goal": f"request {i}"}, plan=["stop"], target={"state": {}})
                for i in range(n)]
    return dict(original=rows("original", 319, 1), contrast=rows("contrast", 480, 8),
                sealed=rows("sealed", 120), rules=rows("rules", 160))


def sample():
    row = sources()["rules"][0]
    event = dict(action=ACTIONS[0], request=row["fixture"]["goal"], scores=[0] * len(ACTIONS),
                 confidence=1 / len(ACTIONS), features=[0] * 530, obs=dict.fromkeys(collect.OBS_KEYS))
    episode = dict(fixture=row["fixture"], id=row["id"], trace=[event], errors=[], success=True)
    return row, episode


class LiveTests(unittest.TestCase):
    def test_staging_publishes_only_a_verified_archive(self):
        def validate(run, folder, archive, replay):
            folder.mkdir()
            (folder / "verified").touch()

        with tempfile.TemporaryDirectory() as temp, patch.object(collect, "WORLDS", []), \
                patch.object(collect, "RESULTS", Path(temp)), \
                patch.object(collect, "validate_all", side_effect=validate) as audit:
            collect.collect("sample", archive=True)
            self.assertTrue((Path(temp) / "sample/verified").exists())
            with self.assertRaises(FileExistsError):
                collect.collect("sample", archive=True)
            audit.side_effect = ValueError("invalid ledger")
            with self.assertRaises(ValueError):
                collect.collect("other", archive=True)
            self.assertFalse((Path(temp) / "other").exists())

    def test_twinned_profiles_and_timing(self):
        full = sources()
        specs = jobs.partition(full)
        self.assertEqual([len(s["profiles"])*len(s["cases"]) for s in specs],
                         [18, 910, 910, 320, 160])
        self.assertEqual(specs[1]["cases"], specs[2]["cases"])
        self.assertFalse(any(r["family"] == "beacon-build" for j in specs[1:] for r in j["cases"]))
        self.assertEqual(specs[4]["profiles"], ["reference"])
        self.assertEqual(specs[4]["weights"], {})
        self.assertTrue(all("plan" in r for r in specs[4]["cases"]))
        for spec in specs[:4]:
            for row in spec["cases"]:
                self.assertFalse(set(row) & {"plan", "rule", "pair", "site", "truth", "slot"})
        del full["rules"]
        self.assertEqual(jobs.partition(full), specs[:3])

    def test_integrity_and_public_projection(self):
        full = sources()
        spec = jobs.partition(full)[4]
        with tempfile.TemporaryDirectory() as temp, patch.object(jobs, "deployment"):
            root = Path(temp)
            jobs.build(root, spec)
            base = root / "tasks" / jobs.SUITE
            instruction = (base/"instruction.md").read_text().split("\nCases\n", 1)[1]
            for row in json.loads(instruction)["cases"]:
                self.assertEqual(set(row), {"id", "family", "fixture"})
            targets = json.loads((base/"tests/targets.json").read_text())
            self.assertTrue(all(set(r) == {"id", "family", "fixture", "target"} for r in targets["cases"]))
            with self.assertRaises(FileExistsError):
                jobs.build(root, spec)
        full["rules"][0]["id"] = "contrast-0"
        with self.assertRaises(ValueError):
            jobs.partition(full)

    def test_rule_condition_and_endpoint_are_independently_checked(self):
        row, episode = sample()
        row.update(group="example", pair="twin", slot=1, alternatives=[0, 1])
        episode.update(calls=0, decisions=1)
        with patch("turtlebench.v7.sealed.verifier.predicate", return_value=True) as condition, \
                patch("turtlebench.v7.sealed.verifier.satisfies", return_value=True) as objective, \
                patch.object(collect, "digest", return_value="0"*64):
            def verify():
                return collect.combine("rules", [row], "reference", {row["id"]: episode})
            self.assertEqual(verify()["cases"][0]["rule"], row["rule"])
            condition.assert_called_once_with(row["rule"], episode["trace"][0]["obs"])
            objective.assert_called_once_with(row["rule"], row["group"], row["alternatives"],
                                              episode["trace"][0]["obs"], row["target"]["state"])
            condition.return_value = False
            with self.assertRaisesRegex(AssertionError, "wrong condition"):
                verify()
            condition.return_value = True
            objective.return_value = False
            with self.assertRaisesRegex(AssertionError, "wrong endpoint"):
                verify()

    def test_ledger_and_numeric_replay(self):
        row, episode = sample()
        collect.check_episode("v7", row, episode, None)
        with patch.object(collect, "predict", return_value=(ACTIONS[0], 0.05, episode["trace"][0])):
            collect.check_episode("v7", row, episode, {"v7": object()})
        for changes in ({"scores": [float("nan")] * 20}, {"confidence": .99},
                        {"features": [0]*330}, {"features": [2]*530},
                        {"action": ACTIONS[1]}, {"request": "a different instruction"},
                        {"obs": dict(episode["trace"][0]["obs"], target=1)}):
            corrupt = dict(episode, trace=[dict(episode["trace"][0], **changes)])
            with self.assertRaises(AssertionError):
                collect.check_episode("v7", row, corrupt, None)
        with self.assertRaises(AssertionError):
            collect.check_episode("v7", row, dict(episode, errors=["reading mismatch at 1"]), None)
        with self.assertRaises(AssertionError):
            collect.check_episode("reference", row, episode, None)
        with patch.object(collect, "predict", return_value=(ACTIONS[0], 0.05,
                          dict(episode["trace"][0], scores=[.001] * 20))):
            with self.assertRaises(AssertionError):
                collect.check_episode("v7", row, episode, {"v7": object()})


if __name__ == "__main__":
    unittest.main()
