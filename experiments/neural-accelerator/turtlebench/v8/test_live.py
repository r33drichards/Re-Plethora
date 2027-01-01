"""Audit and dispatch invariants on synthetic requests, without reading any evaluations."""
from importlib.util import find_spec
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ..world import ACTIONS, compact
from . import collect, jobs


def sources():
    def rows(name, n, normal=0):
        return [dict(id=f"{name}-{i}", site=f"{name}-{i//4}", rule="synthetic", truth=True,
                     family="beacon-build" if i < normal and i % 4 == 0 else "example",
                     fixture={"goal": f"request {i}"}, plan=["stop"], target={"state": {}})
                for i in range(n)]
    return dict(original=rows("original", 319, 1), contrast=rows("contrast", 480, 8),
                sealed=rows("sealed", 120), rules=rows("rules", 160), transfer=rows("transfer", 128))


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
                         [27, 1070, 1070, 1070, 384, 128])
        self.assertEqual(specs[1]["cases"], specs[2]["cases"])
        self.assertEqual(specs[1]["cases"], specs[3]["cases"])
        self.assertFalse(any(r["family"] == "beacon-build" for j in specs[1:] for r in j["cases"]))
        self.assertEqual(specs[5]["profiles"], ["reference"])
        self.assertEqual(specs[5]["weights"], {})
        self.assertTrue(all("plan" in r for r in specs[5]["cases"]))
        for spec in specs[:5]:
            for row in spec["cases"]:
                self.assertFalse(set(row) & {"plan", "rule", "pair", "site", "truth", "slot"})
        del full["transfer"]
        self.assertEqual(jobs.partition(full), specs[:4])

    def test_integrity_and_public_projection(self):
        full = sources()
        spec = jobs.partition(full)[5]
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
        full["transfer"][0]["id"] = "contrast-0"
        with self.assertRaises(ValueError):
            jobs.partition(full)

    def test_rule_condition_and_endpoint_are_independently_checked(self):
        row, episode = sample()
        row.update(group="example", pair="twin", slot=1, alternatives=[0, 1])
        episode.update(calls=0, decisions=1)
        for suite, generation in (("rules", "v7"), ("transfer", "v8")):
            module = f"turtlebench.{generation}.sealed.verifier"
            with self.subTest(suite=suite), patch(module + ".predicate", return_value=True) as condition, \
                    patch(module + ".satisfies", return_value=True) as objective, \
                    patch.object(collect, "digest", return_value="0"*64):
                def verify():
                    return collect.combine(suite, [row], "reference", {row["id"]: episode})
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

    def test_spatial_replay_resets_and_verifies_routing(self):
        row, episode = sample()
        first = episode["trace"][0]
        first.update(features=list(compact(first["obs"]).encode("utf8")), routing=dict(progress=0))
        second = dict(first, routing=dict(progress=1))
        episode["trace"].append(second)
        model = Mock()

        def replay(profile, controller, goal, obs):
            return ACTIONS[0], .05, dict(first, routing=dict(progress=controller.step()))

        model.reset.side_effect = lambda: setattr(model.step, "side_effect", iter([0, 1]))
        with patch.object(collect, "predict", side_effect=replay):
            for _ in range(2):
                collect.check_episode("v8", row, episode, {"v8": model})
            self.assertEqual(model.reset.call_count, 2)
            second["routing"] = dict(progress=0)
            with self.assertRaisesRegex(AssertionError, "routing"):
                collect.check_episode("v8", row, episode, {"v8": model})
        second["features"] = first["features"][:-1]
        with self.assertRaises(AssertionError):
            collect.check_episode("v8", row, episode, None)

    @unittest.skipUnless(find_spec("harbor"), "Requires the Harbor environment")
    def test_rotating_live_order_and_episode_reset(self):
        from . import live
        spec = jobs.partition(sources())[0]
        spec["cases"] = [{k: r[k] for k in ("id", "family", "fixture")} for r in spec["cases"][:3]]
        models = {k: Mock() for k in spec["profiles"]}
        order = []

        def play(row, name, decide):
            order.append(name)
            if name == "v8":
                self.assertEqual(models[name].reset.call_count, order.count(name))
            return dict(session=len(order), elapsed_ms=1, trace=[dict(action="stop")])

        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, TB_MC_ROOT=temp), \
                patch.object(live.client, "BASE"), patch.object(live.client, "POLL_SECONDS"), \
                patch.object(live, "deployment", return_value={}), patch.object(live, "run_episode", play), \
                patch.object(live, "policies", return_value=models):
            live.play(spec, Path(temp))
        self.assertEqual(order, ["v6", "v7", "v8", "v7", "v8", "v6", "v8", "v6", "v7"])
        models["v7"].reset.assert_not_called()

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
