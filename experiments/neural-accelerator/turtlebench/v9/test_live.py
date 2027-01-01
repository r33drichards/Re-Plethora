"""Synthetic jobs only. These tests never open an evaluation set or load an actual checkpoint."""
from collections import Counter
from importlib.util import find_spec
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest import skipUnless, TestCase
from unittest.mock import Mock, patch

from ..lab import collect as prior
from ..v8.test_live import sources, sample
from ..world import ACTIONS, compact
from . import collect, jobs


def example():
    data = sources()
    data["blind"] = [dict(r, id=f"dummy-{i}", site=f"dummy-{i//4}", job=1, other=2, novel=False)
                     for i, r in enumerate(data["transfer"][:96])]
    data["order"] = [
        dict(data["transfer"][i%128], id=f"order-{i}", site=f"order-{i//4}", slot=i%4+1,
             assignment=i%4//2+1, order=["positive-first", "negative-first"][i%2],
             pair=f"pair-{i//8}", binding="synthetic", group="sample", novel=True,
             job=1, other=2, alternatives=[1,2])
        for i in range(256)
    ]
    for suite in data.values():
        for row in suite:
            row["fixture"]["budget"] = 5
    return data


def public(spec):
    return dict(spec,cases=[{k:r[k] for k in ("id","family","fixture")} for r in spec["cases"]])


class LiveTests(TestCase):
    def test_freeze_required_before_reading_any_suite(self):
        with patch.object(jobs,"read",return_value={"checkpoint_sha256":"wrong"}), \
                patch.object(jobs,"digest",return_value="actual"), patch.object(jobs.history,"datasets") as old:
            with self.assertRaisesRegex(ValueError, "frozen"):
                jobs.datasets()
            old.assert_not_called()

    def test_dispatch_and_public_projection(self):
        data = example()
        specs = jobs.partition(data)
        self.assertEqual([len(s["cases"])*len(s["profiles"]) for s in specs], [9,647,647,1024])
        self.assertEqual(len({r["id"] for s in specs for r in s["cases"]}), 1559)
        self.assertFalse(any("plan" in r for s in specs[:3] for r in s["cases"]))
        self.assertFalse(any(r["family"]=="beacon-build" for s in specs[1:] for r in s["cases"]))
        self.assertTrue(all(s["profiles"]==["v9"] for s in specs[:3]))
        self.assertEqual(specs[3]["profiles"],["v8","lab","v9","reference"])
        with TemporaryDirectory() as folder, patch.object(jobs, "deployment"):
            dest = Path(folder)
            jobs.build(dest, specs[3])
            root = dest/"tasks"/jobs.SUITE
            visible = json.loads((root/"instruction.md").read_text().split("\nCases\n")[1])
            self.assertEqual(visible,public(specs[3]))
            for row in jobs.read(root/"tests/targets.json")["cases"]:
                self.assertEqual(set(row), {"id","fixture","family","target"})
            with self.assertRaises(FileExistsError):
                jobs.build(dest,specs[3])
        data["order"][0]["fixture"] = dict(data["order"][0]["fixture"], binding="leak")
        with self.assertRaisesRegex(ValueError,"fixture metadata"):
            jobs.partition(data)
        del data["order"]
        self.assertEqual(jobs.partition(data),specs[:3])

    def test_lead_profile_balanced_even_with_fixed_slot_order(self):
        profiles = jobs.ORDER_PROFILES
        lead = [jobs.rotation(profiles,i)[0] for i in range(256)]
        for slot in range(8):
            self.assertEqual(Counter(lead[slot::8]), {k:8 for k in profiles})

    @skipUnless(find_spec("harbor"), "Requires the Harbor environment")
    def test_mixed_host_rotation_and_reset(self):
        from . import live
        spec = jobs.partition(example())[3]
        spec["cases"] = spec["cases"][:4]
        models = {m:Mock() for m in jobs.PROFILES}
        order = []

        def play(row,name,decide):
            order.append(name)
            if name == "reference":
                self.assertEqual(decide("text",{}), ("stop",None))
            else:
                self.assertEqual(models[name].reset.call_count, order.count(name))
                self.assertEqual(decide("text",{}), (name,.9))
            return dict(session=len(order),elapsed_ms=1,trace=[dict(action="stop")])

        def choose(model,text,obs):
            self.assertEqual((text,obs), ("text",{}))
            return next(name for name,m in models.items() if model is m),.9

        with TemporaryDirectory() as folder, patch.dict(os.environ, TB_MC_ROOT=folder), \
                patch.object(live.client,"BASE"), patch.object(live.client,"POLL_SECONDS"), \
                patch.object(live,"deployment",return_value={}), patch.object(live,"policies",return_value=models), \
                patch.object(live,"run_episode",play), patch.object(live,"predict",choose):
            (Path(folder)/"spec.json").write_text(compact(spec))
            live.play(public(spec),Path(folder))
        a,b,c,d = jobs.ORDER_PROFILES
        self.assertEqual(order,[a,b,c,d,b,c,d,a,c,d,a,b,d,a,b,c])

    def test_contaminated_start_discards_whole_world(self):
        with TemporaryDirectory() as folder, patch.object(collect, "check_server"):
            root = Path(folder)
            (root/"ledger").mkdir()
            (root/"run.log").write_text("Game test server shutting down")
            spec = dict(cases=[dict(id="t1")], profiles=["v9"])
            (root/"spec.json").write_text(compact(spec))
            (root/"ledger/1.jsonl").write_text(compact(dict(
                request=dict(id="t1",profile="v9"),response=dict(before={},after={}))))
            for errors in ([["starting blocks"],[]], [[],["starting drops"]]):
                with patch.object(prior,"initial_errors",side_effect=errors):
                    with self.assertRaisesRegex(ValueError,"Rejecting all of world"):
                        collect.world(root,spec,1)
            with patch.object(prior,"initial_errors",return_value=[]):
                with self.assertRaisesRegex(ValueError,"cannot be discarded"):
                    collect.world(root,spec,1,rejected=True)

    def test_replay_resets_and_verifies_route(self):
        row,episode = sample()
        step = episode["trace"][0]
        step.update(features=list(compact(step["obs"]).encode()), routing=dict(route="general"))
        policy = Mock()
        with patch.object(prior,"predict",return_value=(ACTIONS[0],.05,step)):
            collect.check_episode("v9",row,episode,{"v9":policy})
        policy.reset.assert_called_once_with()
        with patch.object(prior,"predict",return_value=(ACTIONS[0],.05,dict(step,routing={}))):
            with self.assertRaisesRegex(AssertionError,"routing"):
                collect.check_episode("v9",row,episode,{"v9":policy})

    def test_order_condition_assignment_and_endpoint(self):
        row = example()["order"][0]
        obs = {"fake": True}
        module = ModuleType("turtlebench.v9.sealed.verifier")
        module.predicate = Mock(return_value=True)
        module.satisfies = Mock(return_value=True)

        def combine():
            r = dict(id=row["id"],trace=[dict(obs=obs)],calls=0,decisions=1,success=True)
            return collect.combine("order",[row],"reference",{r["id"]:r})["cases"][0]

        with patch.dict("sys.modules",{module.__name__:module}), patch.object(collect,"digest",return_value="fake"):
            case = combine()
            for k in ("slot","assignment","order","binding","truth","job","other","alternatives"):
                self.assertEqual(case[k],row[k])
            module.predicate.assert_called_once_with(row["rule"],obs)
            module.satisfies.assert_called_once_with(row["rule"],row["group"],[1,2],obs,row["target"]["state"])
            row["job"] = 2
            with self.assertRaises(AssertionError):
                combine()
            module.predicate.return_value = False
            with self.assertRaisesRegex(AssertionError,"wrong condition"):
                combine()
