"""Pairing and reporting tests on synthetic cases. No game archive needed."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from . import analyze as a


def sample_archive(folder):
    session = 0
    for suite, n in a.SIZES.items():
        names = (*a.MODELS, "reference") if suite == "transfer" else a.MODELS
        for m, name in enumerate(names):
            rows = []
            for i in range(n):
                session += 1
                site = i // (2 if suite == "original" else 4)
                pair = site // 2
                # One witness fails. Preserve that case in all denominators.
                passed = (i % 4 < 2, pair == 0, site % 2 == 0, i != 0)[m]
                goal = f"Goal {pair}-{i%4}" if suite == "transfer" else f"Goal {i}"
                rows.append(dict(
                    id=f"{suite}-{i}", group="synthetic", family="example", site=f"site-{site}",
                    pair=f"pair-{pair}", rule=f"rule-{pair}", slot=i % 4 + 1, truth=bool(site % 2),
                    fixture=dict(goal=goal, blocks=[], items=[], drops=[], fuel=site, budget=3+i),
                    session=session, archive="world-0", success=passed,
                    errors=[] if passed else ["inventory stone", "inventory sand", "failed command at 1"],
                    elapsed_ms=1, calls=0, decisions=1,
                    trace=[dict(action="stop", request=goal, features=[0 if m == 0 else site % 2],
                                obs=dict(fuel=site, entities=[[0], [1]][::(-1 if i % 2 else 1)]))],
                ))
            metrics = dict(cases=n, calls=0, decisions=n, passed=sum(r["success"] for r in rows))
            doc = dict(
                profile=name, checkpoint_sha256=None if name == "reference" else f"{m:064x}",
                cases=rows[::-1] if m == 1 else rows, benchmark_sha256="a" * 64,
                score_type="witness" if name == "reference" else "logits",
                metrics={"all": metrics} if suite == "original" else metrics,
            )
            path = folder / suite / name / "combined.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(doc))


@patch.object(a, "SIZES", {"original": 3, "contrast": 8, "sealed": 8, "rules": 16, "transfer": 16})
class PairedTests(TestCase):
    def test_swaps_and_holm(self):
        self.assertEqual(a.sign_flip([4, 4, 4, 0]), 0.25)
        self.assertEqual(a.sign_flip([4, -4]), 1)
        rows = [dict(p_swap=p) for p in (0.011, 0.01, 0.8, 0.7)]
        a.holm(rows)
        self.assertEqual([r["p_holm"] for r in rows], [0.04, 0.04, 1.0, 1.0])

    def test_opposite_deltas_cancel_within_twins(self):
        # Site-level sampling would give a nonzero width here.
        sites = {i: list(range(i*4, i*4+4)) for i in range(4)}
        clusters = {i: sites[2*i] + sites[2*i+1] for i in range(2)}
        profiles = {m: {k: dict(success=k // 4 % 2 == j, group="domain") for k in range(16)}
                    for j, m in enumerate(a.MODELS)}
        summary = a.paired(profiles, sites, clusters, True, np.random.default_rng(1))["v7-v6"]
        self.assertEqual([summary[k] for k in ("sites_better", "sites_worse")], [2, 2])
        self.assertEqual([summary[k] for k in ("clusters_better", "clusters_worse")], [0, 0])
        self.assertEqual(summary["ci95_pp"], [0, 0])
        self.assertEqual(summary["p_swap"], 1)

    def test_reports_and_witness_denominator(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample_archive(root)
            result = a.analyze(root, root)
            self.assertEqual(result["sessions"], 169)
            self.assertEqual(result["suites"]["original"]["sites"], 2)
            self.assertEqual(result["suites"]["rules"]["identical_twin_prompts"], 0)
            self.assertNotIn("reference", result["suites"]["rules"])
            rules = result["suites"]["transfer"]
            self.assertEqual(rules["identical_twin_prompts"], 8)
            self.assertEqual(set(rules["paired"]), {"v8-v7", "v8-v6", "v7-v6"})
            complete = rules["paired"]["v8-v6"]["complete"]
            self.assertEqual([complete[k] for k in ("n", "wins", "losses", "delta_pp")], [8, 0, 4, -50])
            self.assertEqual(complete["ci95_pp"], [-50, -50])
            self.assertEqual(rules["paired"]["v8-v6"]["ci95_pp"], [0, 0])
            self.assertEqual(rules["models"]["v8"]["twins"]["both"], 0)
            self.assertEqual([rules[k] for k in ("matched_sites", "clusters", "rules")], [4, 2, 2])
            self.assertEqual(rules["reference"]["failed_ids"], ["transfer-0"])
            self.assertEqual(rules["reference"]["twins"]["one"], 1)
            self.assertEqual(rules["models"]["v7"]["all_four"], 2)
            self.assertEqual(rules["models"]["v6"]["errors"], {"inventory": 8, "failed command": 8})
            self.assertEqual(rules["models"]["v6"]["twins"]["both"], 4)
            self.assertEqual(rules["models"]["v6"]["twins"]["same_raw"], 0)
            self.assertEqual(rules["models"]["v6"]["twins"]["same_sensor_bits"], 8)
            self.assertEqual(rules["models"]["v6"]["twins"]["same_sensor_site_pairs"], 2)
            self.assertEqual(rules["models"]["v7"]["twins"]["same_sensor_site_pairs"], 0)
            self.assertIsNone(rules["reference"]["twins"]["same_sensor_bits"])
            self.assertEqual(rules["models"]["v7"]["by_rule"]["rule-0"]["true_passed"], 4)
            pair = rules["paired"]["v7-v6"]
            self.assertEqual([pair[k] for k in ("wins", "losses", "both", "neither")], [4]*4)
            self.assertEqual(pair["ci95_pp"], [-50, 50])
            self.assertEqual(pair["family_sensitivity_ci95_pp"], [-50, 50])
            self.assertEqual(result, json.loads((root / "comparison.json").read_text()))
            for path, count in (("paired.csv", 15), ("outcomes.csv", 169), ("rules.csv", 14)):
                with (root / path).open() as stream:
                    self.assertEqual(len(list(csv.DictReader(stream))), count)

    def test_pairing_guards(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample_archive(root)
            path = root / "rules/v7/combined.json"
            doc = json.loads(path.read_text())
            doc["cases"][1]["truth"] = not doc["cases"][1]["truth"]
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "Changed truth"):
                a.analyze(root, root)
            doc["cases"][0]["session"] = doc["cases"][1]["session"]
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "Session reused"):
                a.analyze(root, root)
            doc["checkpoint_sha256"] = "f"*64
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "Inconsistent checkpoint"):
                a.analyze(root, root)

    def test_transfer_rejects_wording_differences(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample_archive(root)
            for path in root.glob("transfer/*/combined.json"):
                doc = json.loads(path.read_text())
                case = next(r for r in doc["cases"] if r["id"] == "transfer-0")
                case["fixture"]["goal"] = case["trace"][0]["request"] = "Different wording"
                path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "matched wording"):
                a.analyze(root, root)

    def test_both_conditions_required(self):
        base = {i: dict(site=i//4, _state=i//4, rule="a", pair="p", slot=i%4+1, truth=False, group="g")
                for i in range(8)}
        with self.assertRaisesRegex(ValueError, "Expected both outcomes"):
            a.match_twins(base, {0: list(range(4)), 1: list(range(4, 8))})
