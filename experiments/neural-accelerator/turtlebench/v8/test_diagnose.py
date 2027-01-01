"""Synthetic CC ledgers and job decompositions. No access to evaluation archives."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from ..world import compact, World
from . import diagnose as d


def sample(suite, i, name):
    prompt = "Go one step" if suite == "transfer" else f"Move {i}"
    setup = dict(goal=prompt, budget=4, fuel=7, facing="south", blocks=[], drops=[],
                 items=[[1, "bricks", 2+i]])
    w = World(setup)
    key = f"{suite}-{i}"
    move = ("forward", "back")[i]
    options = ["move front", "move back"]
    route = dict(route="conditional", job=options[i], alternatives=options, branch=i)
    trace = []
    session = i+1

    def sensors(state):
        items = [dict(slot=s, name=m, count=n) for s, m, n in state["items"]]
        return dict(blocks=[], entities=[], inventory=items, fuel=state["fuel"], slot=1)

    def record(request, state, **more):
        return dict(request=dict(nonce="xyz", session=session, **request),
                    response=dict(nonce="xyz", session=session, after=dict(pos=state["pos"],
                                  facing="south", **sensors(state)), **more))

    request = dict(id=key, profile=name, kind="run", commands=[], **setup)
    ledger = [record(request, w.state(), steps=[], initial=sensors(w.state()))]
    for action in (move, "stop"):
        trace.append(dict(request=prompt, obs=w.observe(), action=action, features=[0],
                          routing=route, ok=True))
        assert w.step(action)
    receipt = dict(ok=True, command=move, args=[], **sensors(w.state()))
    ledger.append(record(dict(kind="step", commands=[move]), w.state(), steps=[receipt]))
    ledger.append(record(dict(kind="finish", stopped=True), w.state()))
    spec = dict(id=key, family="example", fixture=setup, target=dict(state=w.state(), allowed=[]))
    row = dict(id=key, archive=f"world-{suite}-{name}", session=session, fixture=setup, trace=trace,
               rule="synthetic", pair="p", slot=1, truth=bool(i), calls=1, decisions=2, success=True,
               errors=[], after=ledger[-1]["response"]["after"])
    return row, spec, ledger


def save(folder, suite, name):
    docs, cases = [], []
    for i in range(2):
        row, spec, records = sample(suite, i, name)
        world = folder / row["archive"]
        log = world / "ledger" / f"{row['session']}.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("".join(compact(r)+"\n" for r in records))
        docs.append(spec)
        cases.append(row)
    (world / "spec.json").write_text(compact(dict(cases=docs)))
    path = folder / suite / name / "combined.json"
    path.parent.mkdir(parents=True)
    path.write_text(compact(dict(profile=name, checkpoint_sha256=name, cases=cases)))


class DiagnosticTests(TestCase):
    def test_turned_placement_and_selected_material(self):
        w = World(dict(facing="west", fuel=12, blocks=[], drops=[], items=[[2, "glass", 3]]))
        trace = []
        for action in ("select2", "turnLeft", "place", "stop"):
            trace.append(dict(action=action, ok=True, obs=w.observe()))
            self.assertTrue(w.step(action))
        row = dict(trace=trace, _target=dict(state=w.state(), allowed=[["place", [0, 0, 1]]]))
        self.assertEqual(d.requested(row), "glass left")
        self.assertEqual(d.first_effect(row), "glass left")
        self.assertEqual(d.job("dig", (0, -1, 0), "east"), "dig below")
        self.assertEqual(d.job("move", (1, 0, 0), "north"), "move right")

    def test_two_block_direction_and_completion(self):
        case, spec, _ = sample("transfer", 1, "v8")
        case["_target"] = spec["target"]
        self.assertEqual(d.distance(case), 1)
        case["_target"]["state"]["pos"] = [0, 0, -2]
        case["success"] = False
        self.assertEqual(d.requested(case), "move back")
        self.assertEqual(d.distance(case), 2)
        progress = d.travel(case, "move back")
        self.assertTrue(progress["direction_matched_one_block_short"])
        self.assertFalse(progress["reached_destination"] or progress["passed"])
        case["after"]["pos"] = [0, 0, 1]
        self.assertFalse(d.travel(case, "move back")["one_block_short"])
        case["after"]["pos"] = [0, 0, -2]
        self.assertTrue(d.travel(case, "move back")["reached_destination"])
        self.assertFalse(d.travel(case, "move back")["passed"])
        case["_target"]["state"]["pos"] = [1, 0, -1]
        with self.assertRaisesRegex(ValueError, "diagonal"):
            d.requested(case)

    def test_receipt_corruption(self):
        case, spec, ledger = sample("rules", 0, "v8")
        self.assertEqual(d.verify_receipts(spec, "v8", case, ledger), 1)
        ledger[1]["response"]["steps"][0]["args"] = [2]
        with self.assertRaisesRegex(ValueError, "Grade mismatch|Receipt mismatch"):
            d.verify_receipts(spec, "v8", case, ledger)

    def test_choice_and_execution_are_separate(self):
        case, _, _ = sample("rules", 0, "v8")
        case["success"] = False
        case["trace"][0]["ok"] = False
        info = d.choices(case, "move front", "move back")
        self.assertTrue(info["correct_job_failed"] and info["correct_job_rejected_command"])
        self.assertFalse(info["first_effect_matches_job"])
        info = d.choices(case, "move back", "move front")
        self.assertTrue(info["both_options"] and info["different_job"])
        self.assertFalse(info["correct_job_failed"] or info["chose_correct_with_both"])
        for step in case["trace"]:
            step["routing"] = dict(route="general", job=None)
        self.assertTrue(d.choices(case, "move front", "move back")["no_job"])

    def test_stability(self):
        a, _, _ = sample("rules", 0, "v6")
        b = dict(a, trace=a["trace"][1:], success=False)
        info = d.stability({"example": a}, {"example": b})
        self.assertEqual([info[k] for k in ("first_changed", "path_changed", "losses", "grade_changed")], [1]*4)
        with self.assertRaisesRegex(ValueError, "Task sets"):
            d.stability({"example": a}, {})

    @patch.object(d, "SIZES", {"rules": 2, "transfer": 2})
    def test_full_archive_and_check(self):
        with TemporaryDirectory() as tmp:
            old, new = Path(tmp) / "old", Path(tmp) / "new"
            for m in ("v6", "v7", "reference"):
                save(old, "rules", m)
            for suite in d.SIZES:
                for m in d.MODELS:
                    save(new, suite, m)
            save(new, "transfer", "reference")
            data = d.run(new, old)
            self.assertEqual(data["audit"]["current"]["commands"], 14)
            self.assertEqual(data["audit"]["previous"]["commands"], 6)
            self.assertEqual(data["repeat"]["rules"]["v7"]["grade_changed"], 0)
            self.assertEqual(data["matched"]["rules"]["pairs"]["same_text"], 0)
            p = data["matched"]["transfer"]["pairs"]
            self.assertEqual([p[k] for k in ("same_text", "tokens_changed", "facts_changed",
                                            "v8_job_changed", "v8_both_passed")], [1]*5)
            self.assertEqual(p["v7_bits_changed"], 0)
            self.assertEqual(data["matched"]["transfer"]["choices"]["correct_job_passed"], 2)
            self.assertEqual(d.run(new, old, check=True), data)
            path = new / "diagnostics.json"
            self.assertEqual(json.loads(path.read_bytes()), data)
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "Diagnostics differ"):
                d.run(new, old, check=True)
            self.assertEqual(path.read_text(), "{}")
