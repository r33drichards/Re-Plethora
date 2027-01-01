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
from ..v8.test_live import sample
from ..v17.test_live import example as previous, public
from ..world import ACTIONS, compact
from . import collect, jobs


def example():
    data = previous()
    data["math"] = [dict(r, id=f"math-{i}", site=f"math-site-{i//4}")
                       for i,r in enumerate(data["order"])]
    return data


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
        self.assertEqual([len(s["cases"])*len(s["profiles"]) for s in specs], [27,1392,1392,1392,1389,1389,1024])
        self.assertEqual(len({r["id"] for s in specs for r in s["cases"]}), 2583)
        self.assertFalse(any("plan" in r for s in specs[:6] for r in s["cases"]))
        self.assertFalse(any(r["family"]=="beacon-build" for s in specs[1:] for r in s["cases"]))
        self.assertTrue(all(s["profiles"]==["v23","v26",jobs.CHALLENGER] for s in specs[:6]))
        self.assertEqual(specs[6]["profiles"],["v23","v26",jobs.CHALLENGER,"reference"])
        with TemporaryDirectory() as folder, patch.object(jobs, "deployment"):
            dest = Path(folder)
            jobs.build(dest, specs[6])
            root = dest/"tasks"/jobs.SUITE
            visible = json.loads((root/"instruction.md").read_text().split("\nCases\n")[1])
            self.assertEqual(visible,public(specs[6]))
            for row in jobs.read(root/"tests/targets.json")["cases"]:
                self.assertEqual(set(row), {"id","fixture","family","target"})
            with self.assertRaises(FileExistsError):
                jobs.build(dest,specs[6])
        data["math"][0]["fixture"] = dict(data["math"][0]["fixture"], binding="leak")
        with self.assertRaisesRegex(ValueError,"fixture metadata"):
            jobs.partition(data)
        del data["math"]
        self.assertEqual(jobs.partition(data),specs[:6])

    def test_lead_profile_balanced_even_with_fixed_slot_order(self):
        profiles = jobs.MATH_PROFILES
        lead = [jobs.rotation(profiles,i)[0] for i in range(256)]
        for slot in range(8):
            self.assertEqual(sorted(Counter(lead[slot::8]).values()), [8,8,8,8])
        for spec in jobs.partition(example()):
            counts = Counter(jobs.rotation(spec["profiles"],i)[0] for i in range(len(spec["cases"])))
            self.assertLessEqual(max(counts.values())-min(counts.values()),1)

    @skipUnless(find_spec("harbor"), "Requires the Harbor environment")
    def test_mixed_host_rotation_and_reset(self):
        from . import live
        spec = jobs.partition(example())[6]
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
        a,b,c,d = jobs.MATH_PROFILES
        self.assertEqual(order,[a,b,c,d,b,c,d,a,c,d,a,b,d,a,b,c])

    def test_contaminated_start_discards_whole_world(self):
        with TemporaryDirectory() as folder, patch.object(collect, "check_server"):
            root = Path(folder)
            (root/"ledger").mkdir()
            (root/"run.log").write_text("Game test server shutting down")
            spec = dict(cases=[dict(id="t1")], profiles=["v23"])
            (root/"spec.json").write_text(compact(spec))
            (root/"ledger/1.jsonl").write_text(compact(dict(
                request=dict(id="t1",profile="v23"),response=dict(before={},after={}))))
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
            collect.check_episode("v26",row,episode,{"v26":policy})
        policy.reset.assert_called_once_with()
        with patch.object(prior,"predict",return_value=(ACTIONS[0],.05,dict(step,routing={}))):
            with self.assertRaisesRegex(AssertionError,"routing"):
                collect.check_episode("v26",row,episode,{"v26":policy})

    def test_math_condition_assignment_and_endpoint(self):
        row = example()["math"][0]
        obs = {"fake": True}
        module = ModuleType("turtlebench.v26.sealed.verifier")
        module.predicate = Mock(return_value=True)
        module.satisfies = Mock(return_value=True)

        def combine():
            r = dict(id=row["id"],trace=[dict(obs=obs)],calls=0,decisions=1,success=True)
            return collect.combine("math",[row],"reference",{r["id"]:r})["cases"][0]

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

    def test_all_fresh_sessions_are_consumed_once(self):
        data = example()
        audit = ModuleType("turtlebench.v26.comparison")
        audit.compare = Mock()

        def world(root, spec, index, models, **kwargs):
            ordered = enumerate((p,r) for i,r in enumerate(spec["cases"])
                                for p in jobs.rotation(spec["profiles"],i))
            result = {p:[] for p in spec["profiles"]}
            for session,(p,row) in ordered:
                result[p].append(dict(session=session,archive=f"world-{index}",id=row["id"],
                                      success=True,calls=1,decisions=2))
            return result

        def combine(name, suite, profile, records):
            return dict(profile=profile, cases=[records.pop(r["id"]) for r in suite])

        with TemporaryDirectory() as folder, patch.dict("sys.modules",{audit.__name__:audit}), \
                patch.object(collect,"datasets",return_value=data), patch.object(collect,"world",world), \
                patch.object(collect,"digest",return_value=collect.TRANSFER_MANIFEST), \
                patch.object(collect,"combine",combine), patch.object(collect,"retries"):
            root = Path(folder)
            with patch("builtins.print"):
                collect.validate_all("synthetic", root, True, False)
            files = list(root.glob("*/*/combined.json"))
            self.assertEqual(len(files),34)
            sessions = set()
            for path in files:
                result = jobs.read(path)
                for r in result["cases"]:
                    sessions.add((r["archive"],r["session"]))
                if result["profile"] == "reference":
                    self.assertEqual(path.parent.parent.name,"math")
            self.assertEqual(len(sessions),8005)
            audit.compare.assert_called_once_with(root,write=True)

    def test_freeze_rejects_wrong_challenger(self):
        freeze = dict(checkpoint_sha256="policy.npz", challenger="v27",
                      challenger_sha256="wrong", sha256={"policy.py": "policy.py", "logic.py": "logic.py"})
        with patch.object(jobs, "CHALLENGER", "v27"), \
                patch.dict(jobs.PROFILES, v27="v26/challenger.npz"), \
                patch.object(jobs, "digest", side_effect=lambda p: p.name), \
                patch.object(jobs, "read", return_value=freeze):
            with self.assertRaisesRegex(ValueError, "Challenger differs"):
                jobs.frozen()
            freeze["challenger_sha256"] = "challenger.npz"
            self.assertEqual(jobs.frozen(), "policy.npz")
            freeze["sha256"]["logic.py"] = "changed"
            with self.assertRaisesRegex(ValueError, "logic.py"):
                jobs.frozen()
            freeze["challenger"] = "v28"
            with self.assertRaisesRegex(ValueError, "challenger label"):
                jobs.frozen()

    def test_each_quartet_uses_its_own_verifier(self):
        data = example()
        for suite, version in [("order", "v9"), ("spatial", "v10"), ("grammar", "v11"), ("boundary", "v17"), ("math", "v26")]:
            with self.subTest(suite=suite):
                row = data[suite][0]
                module = ModuleType("turtlebench." + version + ".sealed.verifier")
                module.predicate = Mock(return_value=True)
                module.satisfies = Mock(return_value=True)
                episode = dict(id=row["id"], trace=[dict(obs={})], calls=0, decisions=1, success=True)
                with patch.dict("sys.modules", {module.__name__: module}), patch.object(collect, "digest"):
                    collect.combine(suite, [row], "v23", {row["id"]: episode})
                module.predicate.assert_called_once_with(row["rule"], {})
                module.satisfies.assert_called_once()

    def test_paired_boundary_counts_and_clusters(self):
        from .comparison import summarize
        runs = {}
        for profile, wins in zip(jobs.MATH_PROFILES, (0, 4, 2, 64), strict=True):
            rows = runs[profile] = {}
            for i in range(256):
                pair, slot = divmod(i, 8)
                assignment, order = divmod(slot % 4, 2)
                actual = slot >= 4
                site = (pair, actual)
                rows[i] = dict(
                    site=site, group="example", family="action", _state=site, _initial=site,
                    rule="rule", pair=pair, slot=slot % 4, truth=actual, novel=True,
                    wanted="dig" if actual else "turn", opposite="turn" if actual else "dig",
                    assignment=assignment, goal=str((pair, assignment, order)), binding="normal",
                    order=("positive-first", "negative-first")[order], alternatives=[0, 1],
                    route="conditional", method="bound", job="dig", options=["dig", "turn"], branch=0,
                    success=pair*2+assignment < wins, errors=[], calls=1, decisions=2, first="dig", path="dig stop",
                )
        report = summarize(runs, "boundary", 101)
        self.assertEqual(report["episodes"]["wins"], 16)
        self.assertEqual(report["matches"]["wins"], 8)
        primary = report["all_four"]
        self.assertEqual(primary["wins"], 4)
        # Only two independently swappable clusters contain the four gains.
        self.assertEqual(primary["p_swap"], .5)
        self.assertEqual(report["extra"]["challenger_vs_v23"]["all_four"]["wins"], 2)
        self.assertEqual(report["extra"]["challenger_vs_v26"]["all_four"]["losses"], 2)
        runs[jobs.CHALLENGER][0]["_initial"] = "changed"
        with self.assertRaises(AssertionError):
            summarize(runs, "boundary", 101)

    def test_strict_no_call_required_even_if_docker_accepts_endpoint(self):
        spec = dict(group="unsupported", plan=["stop"], alternatives=[2, 4], truth=None, job=-1, other=-1)
        for actions in (["stop"], ["turnLeft", "turnRight", "stop"], ["select", "stop"]):
            episode = dict(trace=[dict(action=act) for act in actions], errors=[], success=True,
                           calls=len(actions)-1, decisions=len(actions))
            collect.check_task(spec, episode)
            self.assertTrue(episode["docker_success"])
            self.assertEqual(episode["success"], actions == ["stop"])
            self.assertEqual(bool(episode["errors"]), actions != ["stop"])

    def test_math_separates_intent_from_outcome_and_keeps_slots_paired(self):
        from .comparison import summarize
        runs = {}
        for m in jobs.MATH_PROFILES:
            rows = runs[m] = {}
            for i in range(256):
                pair, slot = divmod(i, 8)
                assignment, order = divmod(slot % 4, 2)
                t = slot >= 4
                site = pair, t
                supported = pair < 24
                win = m != "v23" or pair not in (0, 24)
                abstain = m == "v26" and (not supported or i == 9)
                stopped = abstain or (not supported and win)
                rows[i] = dict(
                    site=site, group="example" if supported else "unsupported", family="action",
                    _state=site, _initial=site, rule="rule", pair=pair, slot=slot % 4,
                    truth=t if supported else None, novel=True,
                    wanted=("dig" if t else "turn") if supported else "stop",
                    opposite=("turn" if t else "dig") if supported else "stop",
                    assignment=assignment, goal=str((pair, assignment, order)), binding="normal",
                    order=("positive-first", "negative-first")[order], alternatives=[0, 1],
                    route="abstain" if abstain else "conditional", method="test",
                    job=None if abstain else "dig", options=[], branch=None,
                    success=win and not (abstain and supported), errors=[], calls=0 if stopped else 1,
                    decisions=1 if stopped else 2, first="stop" if stopped else "dig",
                    path="stop" if stopped else "dig stop",
                )
        report = summarize(runs, "math", 301)
        stats = report["models"]["v26"]["math"]
        self.assertEqual(stats, dict(supported_complete=47, supported_passed=191, supported_stops=1,
                                     unsupported_complete=16, unsupported_passed=64,
                                     unsupported_stops=64, detected=64, false_alarm=1))
        self.assertEqual(report["models"]["v23"]["math"]["detected"], 0)
        self.assertEqual(report["models"]["v23"]["math"]["unsupported_stops"], 56)
        self.assertEqual(report["supported_episodes"]["n"], 192)
        self.assertEqual(report["unsupported_episodes"]["n"], 64)
        self.assertEqual(report["unsupported_episodes"]["wins"], 8)
        self.assertEqual(report["supported_four"]["n"], 48)
        self.assertEqual(report["supported_four"]["wins"], 2)
        self.assertEqual(report["supported_four"]["losses"], 1)
        self.assertEqual(report["unsupported_four"]["n"], 16)
        self.assertEqual(report["unsupported_four"]["wins"], 2)
        self.assertEqual(report["all_four"]["wins"], 4)

    def test_retention_gates(self):
        from .comparison import SIZES, gates
        suites = {name: dict(models={m: dict(passed=10, order=dict(complete=3),
                                             math=dict(supported_complete=3, unsupported_passed=58, false_alarm=9))
                                     for m in jobs.PROFILES}) for name in SIZES}
        # Math requires a strict gain on supported complete assignments.
        self.assertEqual(gates(suites, "v26"), dict(original=True, retention=True, order=True, spatial=True,
                                                   grammar=True, boundary=True, math=False, unsupported=True,
                                                   false_alarm=True))
        stats = suites["math"]["models"]["v26"]["math"]
        stats["supported_complete"] += 1
        suites["original"]["models"]["v26"]["passed"] -= 6
        self.assertTrue(all(gates(suites, "v26").values()))
        suites["original"]["models"]["v26"]["passed"] -= 1
        suites["contrast"]["models"]["v26"]["passed"] -= 1
        for name in ("order", "spatial", "grammar", "boundary"):
            suites[name]["models"]["v26"]["order"]["complete"] -= 1
        stats.update(unsupported_passed=57, false_alarm=10)
        self.assertEqual(gates(suites, "v26"), dict(original=False, retention=False, order=False, spatial=False,
                                                   grammar=False, boundary=False, math=True, unsupported=False,
                                                   false_alarm=False))
        self.assertFalse(gates(suites, jobs.CHALLENGER)["math"])

    def test_parallel_replay_is_read_only(self):
        for kwargs in ({}, dict(archive=True, replay=True), dict(replay=True, check_world=0)):
            with self.assertRaisesRegex(ValueError, "completed archive"):
                collect.collect(workers=4, **kwargs)
        for n in (0, len(jobs.WORLDS)+1):
            with self.assertRaisesRegex(ValueError, "worker count"):
                collect.collect(replay=True, workers=n)

    def test_parallel_replay_matches_serial_order_and_arguments(self):
        from concurrent.futures import ThreadPoolExecutor
        # A thread pool lets each synthetic job use the same world spy. The
        # actual harness starts fresh processes so no Torch state is inherited.
        def pool(*, max_workers, mp_context):
            self.assertEqual(mp_context.get_start_method(), "spawn")
            return ThreadPoolExecutor(max_workers=max_workers)

        def visit(src, spec, index, models, *, archived, dest=None):
            self.assertIsNone(dest)
            self.assertTrue(archived)
            self.assertEqual(src, Path("archive") / f"world-{index}")
            self.assertEqual(spec["index"], index)
            self.assertEqual(models, jobs.PROFILES)
            return index

        with patch.object(collect, "world", visit), patch.object(collect, "policies", dict), \
                patch.object(collect, "ProcessPoolExecutor", pool):
            specs = [dict(index=i) for i in jobs.WORLDS]
            args = ("mock", Path("archive"), specs, False, True)
            self.assertEqual(list(collect.scored_worlds(*args, 4)), list(collect.scored_worlds(*args, 1)))
