"""GameTest harness tests on fictitious data. Never open the blind benchmark."""
from importlib.util import find_spec
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import skipUnless, TestCase
from unittest.mock import Mock, patch

import numpy as np

from ..v8.test_live import sources, sample
from ..world import ACTIONS, compact
from . import collect, comparison, jobs


def example():
    source = sources()
    source["blind"] = [dict(r, id=f"dummy-{i}", site=f"dummy-{i//4}", job=1, other=2, novel=False)
                       for i, r in enumerate(source["transfer"][:96])]
    for group in source.values():
        for r in group:
            r["fixture"]["budget"] = 5
    return source


class LabTests(TestCase):
    def test_schedule_and_labels(self):
        data = example()
        specs = jobs.partition(data)
        self.assertEqual([len(s["cases"])*len(s["profiles"]) for s in specs], [9,599,599,288])
        self.assertEqual(len({r["id"] for s in specs for r in s["cases"]}), 1303)
        del data["blind"]
        self.assertEqual(jobs.partition(data), specs[:3])
        with TemporaryDirectory() as folder, patch.object(jobs, "deployment"):
            dest = Path(folder)
            jobs.build(dest, specs[3])
            root = dest/"tasks"/jobs.SUITE
            visible = json.loads((root/"instruction.md").read_text().split("\nCases\n")[1])
            self.assertTrue(all(set(r) == {"id", "family", "fixture"} for r in visible["cases"]))
            for row in jobs.read(root/"tests/targets.json")["cases"]:
                self.assertFalse(set(row) & {"plan", "rule", "job", "other", "truth", "novel"})

    @skipUnless(find_spec("harbor"), "Requires the Harbor environment")
    def test_mixed_host_rotation_and_reset(self):
        from . import live
        spec = jobs.partition(example())[3]
        spec["cases"] = spec["cases"][:3]
        public = dict(spec, cases=[{k:r[k] for k in ("id","family","fixture")} for r in spec["cases"]])
        models = {m:Mock() for m in jobs.PROFILES}
        order = []

        def play(row, name, decide):
            order.append(name)
            if name == "reference":
                self.assertEqual(decide("text", {}), ("stop", None))
            else:
                self.assertEqual(models[name].reset.call_count, order.count(name))
                self.assertEqual(decide("text", {}), (name, .9))
            return dict(session=len(order), elapsed_ms=1, trace=[dict(action="stop")])

        def choose(model, text, obs):
            self.assertEqual((text,obs), ("text",{}))
            return next(name for name, m in models.items() if model is m), .9

        with TemporaryDirectory() as folder, patch.dict(os.environ, TB_MC_ROOT=folder), \
                patch.object(live.client,"BASE"), patch.object(live.client,"POLL_SECONDS"), \
                patch.object(live, "deployment", return_value={}), patch.object(live, "policies", return_value=models), \
                patch.object(live, "run_episode", play), patch.object(live, "predict", choose):
            (Path(folder)/"spec.json").write_text(compact(spec))
            live.play(public, Path(folder))
        a,b,c = jobs.BLIND_PROFILES
        self.assertEqual(order, [a,b,c,b,c,a,c,a,b])

    def test_corrupt_snapshot_rejects_entire_world(self):
        with TemporaryDirectory() as folder, patch.object(collect, "check_server"):
            root = Path(folder)
            (root/"ledger").mkdir()
            (root/"run.log").write_text("Game test server shutting down")
            spec = dict(cases=[dict(id="t1")], profiles=["trial"])
            (root/"spec.json").write_text(compact(spec))
            (root/"ledger/1.jsonl").write_text(compact(dict(
                request=dict(id="t1",profile="trial"),response=dict(before={},after={}))))
            for errors in ([["starting blocks"],[]], [[],["starting drops"]]):
                with patch.object(collect, "initial_errors", side_effect=errors):
                    with self.assertRaisesRegex(ValueError, "Rejecting all of world"):
                        collect.world(root, spec, 1)
            with patch.object(collect, "initial_errors", return_value=[]):
                with self.assertRaisesRegex(ValueError, "cannot be discarded"):
                    collect.world(root, spec, 1, rejected=True)

    def test_replay_resets_and_verifies_route(self):
        row, episode = sample()
        step = episode["trace"][0]
        step.update(features=list(compact(step["obs"]).encode()), routing=dict(route="general"))
        policy = Mock()
        with patch.object(collect, "predict", return_value=(ACTIONS[0], .05, step)):
            collect.check_episode("trial", row, episode, {"trial": policy})
        policy.reset.assert_called_once_with()
        with patch.object(collect, "predict", return_value=(ACTIONS[0], .05, dict(step, routing={}))):
            with self.assertRaisesRegex(AssertionError, "routing"):
                collect.check_episode("trial", row, episode, {"trial": policy})

    def test_paired_success_requires_both_scenes(self):
        rows = {}
        for i in range(8):
            passed = i < 4
            rows[i] = dict(
                id=i, goal=f"job {i%4}", slot=i%4+1, site=i//4, pair="pair", rule="rule",
                truth=i<4, group="domain", family="moves", calls=1, decisions=2, errors=[],
                success=passed, first="forward", path="forward stop", route="general", method="v8",
                options=[], job=None, branch=None, _bits=bytes([i//4]), _initial=i//4,
                _fixture=i, _state=i//4, novel=i%2==0,
                wanted="move front" if passed else "move back", opposite="move back" if passed else "move front")
        after = {k:dict(r, route="conditional", success=True, job=r["wanted"]) for k,r in rows.items()}
        result = comparison.summarize(dict(v8=rows,trial=after), "blind", np.random.default_rng(1))
        paired = result["paired"]["trial-v8"]
        self.assertEqual(result["route_changes"], 8)
        self.assertEqual(paired["delta_pp"], 50)
        self.assertEqual(paired["complete"]["wins"], 4)
        self.assertEqual(paired["complete"]["ci95_pp"], [100,100])
