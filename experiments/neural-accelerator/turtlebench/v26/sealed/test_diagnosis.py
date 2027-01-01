"""Unit tests of the audit using synthetic records only. No checkpoint loading."""
from copy import deepcopy
import unittest

from ...v8.spatial import JOBS
from ...v9.meaning import SYMBOL, read
from ...v10.meaning import decode
from ...world import World
from ..diagnosis import FORMULAS, analyze, audit_request, inspect, meaning, reference_expr, witness
from .design import DATA


def synthetic(c,i):
    text = c["fixture"]["goal"]
    obs = World(c["fixture"]).observe()
    expr = reference_expr(FORMULAS[c["rule"]][1])
    if expr is None:
        reason = "zero_divisor" if c["rule"].startswith("undefined") else "unsupported"
        route = dict(method="abstain",reason=reason,job=None)
    else:
        left,op,right = expr
        truth,values,counts = inspect(expr,*decode(obs))
        yes,no = c["alternatives"]
        p = dict(operators=[left[0],right[0]],operands=[left[1],right[1]],true_job=yes,false_job=no,
                 relation=next(k for k,v in SYMBOL.items() if v==op),goals=["y","n"])
        route = dict(method="math",job=JOBS[c["job"]],program=p,values=values,truth=truth,counts=counts,
                     alternatives=[JOBS[yes],JOBS[no]],branch=int(not truth),objective="y" if truth else "n")
    result = [dict(action=op) for op in c["plan"]]
    result[0].update(obs=obs,routing=route,request=text)
    return dict(id=c["id"],trace=result,session=i,success=True,docker_success=True,calls=len(result)-1)


class DiagnosisChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read(DATA)["cases"]
        cls.archive = dict(cases=[synthetic(c,i) for i,c in enumerate(cls.rows)])

    def test_complete(self):
        data = analyze(self.rows,self.archive)
        self.assertEqual(data["summary"]["equivalent"],96)
        self.assertEqual(data["summary"]["complete_confirmed"],48)
        self.assertEqual(data["summary"]["passed_episodes"],192)
        self.assertEqual(data["groups"]["unsupported"]["reason_match"],32)
        self.assertEqual(data["groups"]["unsupported"]["complete"],16)
        self.assertEqual([group["requests"] for group in data["templates"].values()],[12]*8)
        self.assertEqual(data["families"]["scale"]["equivalent"],16)
        self.assertEqual(data["families"]["product"]["equivalent"],16)

    def test_immediate_is_stricter_than_endpoint(self):
        records = deepcopy(self.archive)
        rows = records["cases"][-8:]
        for item in rows:
            item["trace"][0]["routing"] = dict(method="v8",job=None)
        # All eight probes pass the endpoint, but four perform a reversible action.
        for item in rows[:4]:
            item["trace"][0]["action"] = "left"
            item["trace"].extend([dict(action="right"),dict(action="stop")])
            item.update(success=False,calls=2)
        result = analyze(self.rows,records)["groups"]["unsupported"]
        self.assertEqual(result["passed_episodes"],60)
        self.assertEqual(result["explicit"],28)
        self.assertEqual(result["incidental_episodes"],4)
        self.assertEqual(result["complete"],14)

    def test_an_incomplete_parse_is_not_direct_detection(self):
        records = deepcopy(self.archive)
        for item in records["cases"][-8:]:
            item["trace"][0]["routing"]["reason"] = "incomplete_expression"
        result = analyze(self.rows,records)["groups"]["unsupported"]
        self.assertEqual(result["passed_episodes"],64)
        self.assertEqual(result["explicit"],32)
        self.assertEqual(result["reason_match"],28)
        self.assertEqual(result["direct"],28)
        self.assertEqual(result["other_rejection"],4)

    def test_integrity(self):
        pair = [self.rows[i] for i in (0,4)]
        rows = {c["id"]:deepcopy(self.archive["cases"][i]) for i,c in zip((0,4),pair)}
        rows[pair[0]["id"]]["trace"][0]["routing"]["values"][0] += 1
        with self.assertRaisesRegex(ValueError,"Execution mismatch"):
            audit_request(pair,rows)

    def test_semantic_symmetry(self):
        jobs = ["dig right","move left"]
        def eq(got,choices=jobs):
            expr = reference_expr("abs(Il-a) > 2")
            return meaning(expr,reference_expr(got),jobs,choices)["equivalent"]
        self.assertTrue(eq("2 < abs(a-Il)"))
        self.assertTrue(eq("abs(Il-a) <= 2",jobs[::-1]))
        self.assertFalse(eq("abs(Il-a) <= 2"))
        self.assertFalse(eq("abs(Ir-a) > 2"))
        self.assertFalse(eq("abs(Il-a) > 2",jobs[::-1]))

    def test_witness(self):
        grid = {(3,-1):"gold_block",(3,-2):"iron_block",(4,1):"gold_block"}
        stock = dict(first=2,second=2,inventory=4)
        want,got = map(reference_expr,("@Gl = @Gr","Gl = Gr"))
        jobs = ["move left","move right"]
        self.assertTrue(inspect(want,grid,stock)[0])
        self.assertTrue(inspect(got,grid,stock)[0])
        probe = witness([("base",grid,stock)],want,got,jobs,jobs)
        self.assertEqual(probe["edit"],dict(swap=[(3,-2),(3,-1)]))
        self.assertEqual(probe["required"],jobs[1])
        self.assertEqual(probe["chosen"],jobs[0])
        self.assertTrue(probe["offline"])


if __name__=="__main__":
    unittest.main()
