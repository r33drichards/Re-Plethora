"""Synthetic tests for the supplemental run, with no policy or Minecraft inference."""
from collections import Counter
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest import TestCase
from unittest.mock import Mock, patch

from . import curve
from .test_live import example


class Supplemental(TestCase):
    def setUp(self):
        self.freeze = dict(v23=dict(version=23, weights="23"),
                           candidates=[dict(version=i, weights=str(i)) for i in range(26,32)])
        primary = {"v23": "control.npz", "v26": "policy.npz", "v29": "challenger.npz"}
        versions, extra = curve.version_sets(self.freeze, primary)
        actual = patch.multiple(curve, PROFILES=primary, VERSIONS=versions, ITERATIONS=extra)
        actual.start()
        self.addCleanup(actual.stop)

    def test_reject_missing_checkpoint(self):
        self.freeze["candidates"].pop(1)
        with self.assertRaisesRegex(ValueError, "labels"):
            curve.version_sets(self.freeze, curve.PROFILES)

    def test_variable_candidate_count(self):
        self.freeze["candidates"] = self.freeze["candidates"][:3]
        names, other = curve.version_sets(self.freeze, {"v23":"", "v26":"", "v27":""})
        self.assertEqual(names, ["v23", "v26", "v27", "v28"])
        self.assertEqual(other, {"v28": "v26/iterations/v28.npz"})

    def test_rotated_starts_by_pair_for_small_and_large_supplements(self):
        for n in range(1, 14):
            fake = dict(v23=dict(version=23), candidates=[dict(version=i) for i in range(26, 28 + n)])
            names, extra = curve.version_sets(fake, {"v23": "", "v26": "", "v27": ""})
            self.assertEqual(len(names), n + 3)
            self.assertEqual(len(extra), n)
            profiles = list(extra)
            for slot in range(8):
                counts = Counter(curve.rotation(profiles, i)[0] for i in range(slot, 256, 8))
                self.assertEqual(len(counts), n)
                self.assertLessEqual(max(counts.values()) - min(counts.values()), 1)

    def test_supplement_uses_the_correct_verifier_and_unique_sessions(self):
        sessions = set()
        sources = example()
        for i, (suite, version) in enumerate((("boundary", "v17"), ("math", "v26"))):
            row = sources[suite][0]
            case = dict(id=row["id"], archive=f"world-{i}", session=1,
                        trace=[dict(obs={})], success=True, calls=0, decisions=1)
            module = ModuleType(f"turtlebench.{version}.sealed.verifier")
            module.predicate = Mock(return_value=row["truth"])
            module.satisfies = Mock(return_value=True)
            with patch.dict("sys.modules", {module.__name__: module}), patch.object(curve, "digest"):
                curve.combine(suite, [row], "v27", [case], sessions)
                module.predicate.assert_called_once_with(row["rule"], {})
                module.satisfies.assert_called_once()
                with self.assertRaises(AssertionError):
                    curve.combine(suite, [row], "v27", [case], sessions)

    def test_separate_worlds_and_targets(self):
        with patch.object(curve, "datasets", return_value=example()):
            for index in curve.WORLDS:
                spec = curve.specification(index)
                self.assertEqual(len(spec["cases"]), 256)
                self.assertEqual(spec["profiles"], ["v27", "v28", "v30", "v31"])
                self.assertFalse(set(spec["profiles"]) & set(curve.PROFILES))
                for row in spec["cases"]:
                    self.assertEqual(set(row), {"id", "family", "fixture", "target"})
                counts = Counter((i % 8, curve.rotation(spec["profiles"], i)[0]) for i in range(256))
                self.assertEqual(len(counts), 32)
                self.assertEqual(set(counts.values()), {8})

    def test_hash_mismatch(self):
        with patch.object(curve, "read", return_value=self.freeze), patch.object(Path, "exists", return_value=True), \
                patch.object(curve, "digest") as digest:
            digest.return_value = "changed"
            with self.assertRaisesRegex(ValueError, "selection"):
                curve.checksums()
            digest.side_effect = [curve.FREEZE_HASH, "23", "26", "29", "27", "28", "30", "changed"]
            with self.assertRaisesRegex(ValueError, "v31"):
                curve.checksums()

    def test_all_four_frozen_iterations_receive_only_request_and_observation(self):
        policies = {name: Mock() for name in curve.ITERATIONS}
        order = []

        def episode(row, version, decide):
            order.append(version)
            self.assertEqual(policies[version].reset.call_count, order.count(version))
            self.assertEqual(decide("prompt", {"blocks": []}), ("stop", 1.0))
            return dict(session=len(order))

        task = dict(iterations=curve.ITERATIONS, world=5, profiles=list(curve.ITERATIONS),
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
        self.assertEqual(report["models"]["v31"]["passed"], 48)
        self.assertEqual(report["models"]["v31"]["complete"], 12)
        self.assertEqual(report["adjacent"]["v29"]["all_four"]["wins"], 2)
        self.assertEqual(report["adjacent"]["v29"]["all_four"]["p_swap"], 1.)
        first = report["adjacent"]["v26"]
        self.assertEqual(first["changed_pairs"], [0])
        self.assertEqual(first["gained"], [[0, 0], [0, 1]])
        self.assertEqual(first["lost"], [])
        self.assertEqual(report["versus_v26"]["v31"]["all_four"]["wins"], 10)
        for name, rows in profiles.items():
            for r in rows.values():
                r["route"] = "conditional"
                r["path"] = "dig stop"
                if r["pair"] >= 24:
                    explicit = name != "v23"
                    r.update(truth=None, wanted="stop", opposite="stop", group="unsupported",
                             success=explicit, path="stop" if explicit else "dig stop",
                             route="abstain" if explicit else "conditional")
        math = curve.compare_suite(profiles, 105)
        self.assertEqual(math["adjacent"]["v26"]["supported_four"]["wins"], 2)
        self.assertEqual(math["adjacent"]["v26"]["unsupported_four"]["wins"], 16)
        self.assertEqual(math["models"]["v31"]["math"]["supported_complete"], 12)
        self.assertEqual(math["models"]["v31"]["math"]["detected"], 64)
        self.assertEqual(math["models"]["v23"]["math"]["detected"], 0)
        profiles["v27"][0]["_initial"] = "changed"
        with self.assertRaises(AssertionError):
            curve.compare_suite(profiles, 100)
