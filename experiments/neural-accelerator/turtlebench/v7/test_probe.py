"""Synthetic first-step probes with known wording and sensor responses."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import probe as p


def predict(name, model, goal, obs):
    # One model sees the changed fact, the other is blind to it and responds to wording.
    feature = obs["fuel"] % 2 if model == "sensor" else 0
    turn = feature if model == "sensor" else goal.endswith("B")
    return ("turnLeft" if turn else "stop"), None, {"features": [feature]}


def sample(model):
    specs, cases = [], []
    for i in range(2):
        goal = "Instruction " + "AB"[i]
        obs = dict(previous="start", fuel=10+i)
        action, _, detail = predict("example", model, goal, obs)
        row = dict(id=str(i), pair="example", slot=1, rule="synthetic", truth=bool(i),
                   group="domain", fixture=dict(goal=goal))
        specs.append(dict(row, alternatives=[0, 1]))
        cases.append(dict(row, trace=[dict(request=goal, obs=obs, action=action, **detail)]))
    return specs, cases[::-1]


@patch.object(p, "predict", predict)
class ProbeTests(TestCase):
    def test_crossed_interventions(self):
        sensor = p.probe("example", "sensor", *sample("sensor"))
        self.assertEqual(sensor["originals_verified"], 2)
        self.assertEqual(sensor["fixed_text"], dict(n=2, changed_raw=2, changed_bits=2, changed_action=2))
        self.assertEqual(sensor["fixed_observation"], dict(n=2, changed_raw=0, changed_bits=0, changed_action=0))
        wording = p.probe("example", "wording", *sample("wording"))
        self.assertEqual(wording["fixed_text"], dict(n=2, changed_raw=2, changed_bits=0, changed_action=0))
        self.assertEqual(wording["fixed_observation"], dict(n=2, changed_raw=0, changed_bits=0, changed_action=2))
        self.assertEqual(wording["by_rule"]["synthetic"]["fixed_text"], wording["fixed_text"])

    def test_inconsistent_pairs_and_failed_replay(self):
        specs, cases = sample("sensor")
        cases[0]["trace"][0]["action"] = "stop"
        with self.assertRaisesRegex(ValueError, "reproduce"):
            p.probe("example", "sensor", specs, cases)
        specs[0]["alternatives"].reverse()
        with self.assertRaisesRegex(ValueError, "Invalid matched"):
            p.probe("example", "sensor", specs, cases)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            p.probe("example", "sensor", specs, cases[:1])

    def test_archive_and_check(self):
        with TemporaryDirectory() as folder:
            archive = Path(folder)
            hashes = {"v7/sealed/benchmark.json": "benchmark"}
            models = dict(v6="sensor", v7="wording")
            for name, model in models.items():
                hashes[p.PROFILES[name]] = name
                specs, cases = sample(model)
                target = archive / "rules" / name / "combined.json"
                target.parent.mkdir(parents=True)
                target.write_text(json.dumps(dict(profile=name, checkpoint_sha256=name,
                                                  benchmark_sha256="benchmark", cases=cases)))
            saved = archive / "world-3" / p.SUITE / "model.json"
            saved.parent.mkdir(parents=True)
            saved.write_text(json.dumps(hashes))
            seal = archive / "fixture.json"
            seal.write_text(json.dumps(dict(cases=specs)))
            with patch.object(p, "RULES", seal), patch.object(p, "deployment", return_value=hashes), \
                    patch.object(p, "policies", return_value=models):
                self.assertEqual(p.run(archive), p.run(archive, check=True))
                dest = archive / "probes.json"
                dest.write_text("damaged")
                with self.assertRaisesRegex(ValueError, "differs"):
                    p.run(archive, check=True)
                self.assertEqual(dest.read_text(), "damaged")
                saved.write_text("{}")
                with self.assertRaisesRegex(ValueError, "deployment"):
                    p.run(archive)
