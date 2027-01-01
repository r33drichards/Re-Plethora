"""Scope intervention on synthetic programs only. No checkpoint or evaluation fixtures."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from ..v9.policy import Policy as V9
from . import totals
from .policy import Policy
from .spatial import evaluate


def observation():
    # One near-left gold block, three gold blocks on the panel and one off its plane.
    return dict(facing="north", fuel=32, entities=[], floor="grass_block", items=[[1,"stone",1]],
                blocks=[[-1,0,-2,"gold_block"], [1,0,-2,"gold_block"], [1,0,-3,"gold_block"],
                        [0,0,-3,"stone"], [1,1,-2,"gold_block"]])


def program():
    return dict(true_job=0, false_job=4, relation="gt", text_order=["dig above","dig front"],
                operands=[[["gold_block.near.left",1],["first",-1]],[["0",1]]])


def routing(cls):
    # Exercise the actual V10 evaluation and commitment, with only the parser stubbed.
    model = cls.__new__(cls)
    with patch.object(Policy,"parse",return_value=program()):
        model.commit("synthetic",observation())
        return model.details


class TotalsTests(unittest.TestCase):
    def test_no_mutation_or_arithmetic_changes(self):
        original = program()
        original["operands"][1] = [["stone",1],["stone.total",-1],["iron_block.far.east_edge",1]]
        snapshot = deepcopy(original)
        updated = totals.whole_display(original)
        self.assertEqual(original,snapshot)
        self.assertEqual(updated["original_operands"],original["operands"])
        self.assertEqual(updated["operands"],[[["gold_block.total",1],["first",-1]],
                                              [["stone",1],["stone.total",-1],["iron_block.total",1]]])
        self.assertEqual(evaluate(updated,observation()),(True,[2,0],[[3,1],[1,1,0]]))

    def test_original_binding_with_changed_measurements(self):
        before,after = routing(Policy),routing(totals.TotalsPolicy)
        self.assertEqual((before["method"],before["job"],before["branch"]),("spatial","dig above",1))
        self.assertEqual((after["method"],after["job"],after["branch"]),("totals","dig front",0))
        self.assertEqual(before["alternatives"],after["alternatives"])
        self.assertEqual(before["values"],[0,0])
        self.assertEqual(after["values"],[2,0])
        self.assertEqual(after["counts"],[[3,1],[0]])

    def test_matching_totals_do_not_force_fallback(self):
        source = program() | dict(relation="eq", operands=[[["gold_block.left",1]],[["gold_block.right",1]]])
        self.assertEqual(evaluate(totals.whole_display(source),observation()),(True,[3,3],[[3],[3]]))

    def test_v9_fallback_keeps_its_region(self):
        model = totals.TotalsPolicy.__new__(totals.TotalsPolicy)
        source = program() | dict(operands=[[["gold_block.left",1]],[["1",1]]])
        with patch.object(Policy,"parse",return_value=None), patch.object(V9,"program",return_value=source):
            model.commit("synthetic",observation())
        self.assertEqual(model.details["method"],"slots")
        self.assertEqual(model.details["program"],source)
        self.assertEqual(model.details["values"],[1,1])
        self.assertEqual(model.job,4)

    def test_compare_rejects_changed_start_or_binding(self):
        before,after = routing(Policy),routing(totals.TotalsPolicy)
        main,control = [],[]
        for i in range(256):
            row = dict(id=i,fixture={},pair=i//8,assignment=(i%4)//2+1,
                       order=("positive-first","negative-first")[i%2])
            main.append(dict(row,success=True,trace=[dict(obs=observation(),routing=before)]))
            control.append(dict(row,success=False,trace=[dict(obs=observation(),routing=deepcopy(after))]))
        payload = dict(checkpoint_sha256="test",benchmark_sha256=totals.SPATIAL_HASH,profile="v10",cases=main)
        with patch.object(totals,"read",return_value=payload), patch.object(totals,"digest",return_value="test"):
            report = totals.compare(control,"fixture")
            self.assertEqual(report["changed_jobs"],256)
            self.assertEqual(report["v10"]["complete"],64)
            self.assertEqual(report["totals"]["complete"],0)
            step = control[0]["trace"][0]
            step["obs"]["fuel"] += 1
            with self.assertRaises(AssertionError):
                totals.compare(control,"fixture")
            step["obs"] = observation()
            step["routing"]["program"]["true_job"] = 1
            with self.assertRaises(AssertionError):
                totals.compare(control,"fixture")
