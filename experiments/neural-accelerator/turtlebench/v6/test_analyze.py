"""Synthetic checks for the paired analysis. No Minecraft artifacts are read."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from . import analyze as a


def sample_archive(folder):
    """Two four-goal sites per suite and three original tasks on two starts."""
    session = 0
    for suite, n in a.SIZES.items():
        names = (*a.MODELS, "reference") if suite == "sealed" else a.MODELS
        for m, name in enumerate(names):
            rows = []
            for i in range(n):
                session += 1
                site = i // (2 if suite == "original" else 4)
                # The first sealed witness fails. Preserve that task in all model scores.
                passed = [i % 2 == 0, i % 2 == 1, site == 0, i != 0][m]
                goal = f"Goal {i}"
                rows.append(dict(
                    id=f"{suite}-{i}", group="synthetic", family="example", site=f"site-{site}",
                    fixture=dict(goal=goal, blocks=[], items=[], drops=[], fuel=site, budget=3+i),
                    session=session, archive="world-0", success=passed,
                    errors=[] if passed else ["inventory stone", "inventory sand", "failed command at 1"],
                    elapsed_ms=1, calls=0, decisions=1,
                    trace=[dict(action="stop", request=goal,
                                obs=dict(entities=[[0], [1]][::(-1 if i % 2 else 1)]))],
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


class PairedTests(TestCase):
    def test_site_sign_flip_and_holm(self):
        self.assertEqual(a.sign_flip([4, 4, 4, 0]), 0.25)
        self.assertEqual(a.sign_flip([4, -4]), 1)
        self.assertEqual(a.sign_flip([0, 0]), 1)
        rows = [dict(p_swap=p) for p in (0.011, 0.01, 0.8, 0.7)]
        a.holm(rows)
        self.assertEqual([r["p_holm"] for r in rows], [0.04, 0.04, 1.0, 1.0])

    def test_cluster_sampling_and_stratification(self):
        sites = {"first": [0, 1, 2], "second": [3]}
        profiles = {m: {k: dict(success=m == "v6", group=k == 3) for k in range(4)}
                    for m in a.MODELS}
        result = a.paired(profiles, sites, False, np.random.default_rng(10), 1000)
        # 4 or 6 or 2 sampled tasks. The denominator must track the sampled sizes.
        self.assertEqual(result["v6-v4"]["ci95_pp"], [100, 100])
        profiles["v6"][3]["success"] = False
        strat = a.paired(profiles, sites, True, np.random.default_rng(10), 1000)
        self.assertEqual(strat["v6-v4"]["ci95_pp"], [75, 75])

    @patch.object(a, "SIZES", {"original": 3, "contrast": 8, "sealed": 8})
    def test_archive_and_pairing_guards(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample_archive(root)
            result = a.analyze(root, root)
            self.assertEqual(result["sessions"], 65)
            self.assertEqual(result["suites"]["original"]["sites"], 2)
            sealed = result["suites"]["sealed"]
            self.assertEqual(sealed["matched_sites"], 2)
            self.assertEqual(sealed["reference"]["failed_ids"], ["sealed-0"])
            self.assertEqual(sealed["models"]["v6"]["all_four"], 1)
            self.assertEqual(sealed["models"]["v4"]["errors"], {"inventory": 4, "failed command": 4})
            pair = sealed["paired"]["v6-v4"]
            self.assertEqual([pair[k] for k in ("wins", "losses", "both", "neither")], [2]*4)
            self.assertEqual(pair["ci95_pp"], [-50, 50])
            self.assertEqual(result, json.loads((root / "comparison.json").read_text()))
            for path, count in (("paired.csv", 9), ("outcomes.csv", 65)):
                with (root / path).open() as stream:
                    self.assertEqual(len(list(csv.DictReader(stream))), count)

            path = root / "original/v5/combined.json"
            doc = json.loads(path.read_text())
            doc["cases"][1]["fixture"]["fuel"] += 1
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "Changed"):
                a.analyze(root, root)
            doc["cases"][0]["session"] = doc["cases"][1]["session"]
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "Session reused"):
                a.analyze(root, root)
