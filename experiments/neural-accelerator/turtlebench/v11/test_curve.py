"""Synthetic tests for the supplemental run, with no policy or Minecraft inference."""
from collections import Counter
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from . import curve
from .test_live import example


class Supplemental(TestCase):
    def test_separate_worlds_and_targets(self):
        with patch.object(curve, "datasets", return_value=example()):
            for index in curve.WORLDS:
                spec = curve.specification(index)
                self.assertEqual(len(spec["cases"]), 256)
                self.assertEqual(spec["profiles"], ["v12", "v13", "v15", "v16"])
                self.assertFalse(set(spec["profiles"]) & set(curve.PROFILES))
                for row in spec["cases"]:
                    self.assertEqual(set(row), {"id", "family", "fixture", "target"})
                counts = Counter((i % 8, curve.rotation(spec["profiles"], i)[0]) for i in range(256))
                self.assertEqual(len(counts), 32)
                self.assertEqual(set(counts.values()), {8})

    def test_hash_mismatch(self):
        keys = {f"v{i}": {"version": i, "weights": str(i)} for i in range(10, 17)}
        fake = {"v10": keys.pop("v10"), "candidates": list(keys.values())}
        with patch.object(curve, "read", return_value=fake), patch.object(curve, "digest") as digest:
            digest.return_value = "changed"
            with self.assertRaisesRegex(ValueError, "selection"):
                curve.checksums()
            digest.side_effect = [curve.FREEZE_HASH, "10", "11", "14", "12", "13", "15", "changed"]
            with self.assertRaisesRegex(ValueError, "v16"):
                curve.checksums()

    def test_all_four_frozen_iterations_receive_only_request_and_observation(self):
        policies = {name: Mock() for name in curve.ITERATIONS}
        order = []

        def episode(row, version, decide):
            order.append(version)
            self.assertEqual(policies[version].reset.call_count, order.count(version))
            self.assertEqual(decide("prompt", {"blocks": []}), ("stop", 1.0))
            return dict(session=len(order))

        task = dict(iterations=curve.ITERATIONS, world=4, profiles=list(curve.ITERATIONS),
                    cases=[dict(id=str(i), family="sample", fixture={}) for i in range(8)])
        with TemporaryDirectory() as d, patch.dict(os.environ, TB_MC_ROOT=d), \
                patch.object(curve.client, "BASE"), patch.object(curve.client, "POLL_SECONDS"), \
                patch.object(curve, "component", return_value={}), patch.object(curve, "deployment", return_value={}), \
                patch.object(curve, "models", return_value=policies), patch.object(curve, "run_episode", episode), \
                patch.object(curve, "predict", return_value=("stop", 1.0)) as predict:
            curve.play(task, Path(d))
            results = json.loads((Path(d) / "submission.json").read_text())
            self.assertEqual(set(results), set(policies))
            for i, version in enumerate(order):
                self.assertEqual(predict.call_args_list[i].args, (policies[version], "prompt", {"blocks": []}))
            self.assertEqual(len(order), 32)
            self.assertEqual(order[:4], list(curve.ITERATIONS))

    def test_compare_curve_requires_equal_initial_observations(self):
        profiles = {}
        for version, number in enumerate(curve.VERSIONS):
            rows = profiles[number] = {}
            for i in range(256):
                pair, slot = divmod(i, 8)
                assignment, order = divmod(slot % 4, 2)
                t = slot >= 4
                site = pair, t
                rows[i] = dict(
                    family="travel", group="example", site=site, pair=pair, rule="claim",
                    slot=slot % 4, truth=t, assignment=assignment, order=("positive-first", "negative-first")[order],
                    alternatives=[0, 1], binding="regular", novel=True, _fixture=i, _initial=site, _state=site,
                    wanted="a" if t else "b", opposite="b" if t else "a", goal=str((pair, assignment, order)),
                    job="a", method="example", success=pair < version,
                )
        report = curve.compare_suite(profiles, 100)
        self.assertEqual(report["models"]["v16"]["passed"], 48)
        self.assertEqual(report["models"]["v16"]["complete"], 12)
        self.assertEqual(report["adjacent"]["v14"]["all_four"]["wins"], 2)
        self.assertEqual(report["adjacent"]["v14"]["all_four"]["p_swap"], 1.)
        profiles["v12"][0]["_initial"] = "changed"
        with self.assertRaises(AssertionError):
            curve.compare_suite(profiles, 100)
