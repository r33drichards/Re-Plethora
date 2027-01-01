"""Exercise the Lua compiler on hand-written tags, independent of held-out instructions."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import torch

from ...world import World
from ..logic import BINARY, SCALE, compile_math, evaluate
from .export import ROOT, candidate, lua, specification


CHECK = """
local function equal(x,y)
  if type(x)~="table" then return x==y end
  if type(y)~="table" then return false end
  for k,v in pairs(x) do if not equal(v,y[k]) then return false end end
  for k,v in pairs(y) do if x[k]==nil then return false end end
  return true
end
for i,case in ipairs(dofile(...)) do
  local j=0
  local H={linear=function(name,x)
    if name=="framed.slot.0" then return {0} end
    assert(name=="framed.slot.2")
    j=j+1
    return case.scores[j]
  end}
  local p=compileMath(H,case.tags,case.regions,case.tokens)
  if p and p.route=="conditional" then p=executeMath(p,case.obs) end
  if case.reason then
    assert(p.route=="abstain" and p.reason==case.reason,i)
  elseif case.program then
    for key,value in pairs(case.program) do assert(equal(p[key],value),i.." "..key) end
  else
    assert(not p,i)
  end
end
"""


def synthetic(condition, *, reverse=False, incomplete=False, panel=2):
    tags = condition.split()
    roles = [1] * len(tags)
    tags += "c.yes a.dig d.front c.no a.dig d.above".split()
    roles += [3, 2, 2] * 2
    if incomplete:
        tags[-2:] = ["_", "_"]
    tokens = ["x"] * len(tags)
    scores = [[1, 0], [0, 1]]
    if reverse:
        scores.reverse()
    cfg = specification("product"+str(panel))
    obs = World(dict(cfg, items=[], drops=[])).observe()
    case = dict(tags=tags, regions=roles, tokens=tokens, scores=scores, obs=obs)
    program, reason = compile_math(tags, tokens, roles, lambda _: torch.tensor(scores))
    if program:
        try:
            truth, values, counts = evaluate(program, obs)
        except ZeroDivisionError:
            reason = "zero_divisor"
        else:
            key = "true_job" if truth else "false_job"
            del program["structure"], program["text_order"]
            case["program"] = dict(program, job=program[key], branch=int(not truth),
                                   objective=program["goals"][int(not truth)],
                                   counts=counts, values=values)
    if reason:
        case["reason"] = reason
    return case


class CompilerTest(unittest.TestCase):
    def test_arithmetic(self):
        examples = []
        expected = dict(mul=35, gap=2, min=5, max=7, div=1, mod=2, add=12, sub=2)
        for op in BINARY:
            case = synthetic(f"k.7 m.{op} k.5 q.gt m.double k.gold_block s.near")
            self.assertEqual(case["program"]["values"], [expected[op], 4])
            examples.append(case)
        for panel in (2, 3):
            for op, factor in SCALE.items():
                case = synthetic(f"m.{op} k.gold_block s.near q.le k.5", panel=panel, reverse=True)
                self.assertEqual(case["program"]["values"], [int(factor)*panel, 5])
                examples.append(case)
        case = synthetic("m.dist k.gold_block s.left q.ne s.right")
        self.assertEqual(case["program"]["values"], [3, 1])
        examples.append(case)
        for text, reason in (
            ("k.fuel m.div k.0 q.lt k.3", "zero_divisor"),
            ("k.6 m.mod k.iron_block q.lt k.3", "zero_divisor"),
            ("m.sub m.add k.1 sep k.2 q.ge k.3", "incomplete_expression"),
            ("m.mul k.gold_block q.eq k.4", "incomplete_expression"),
            ("m.double k.gold_block unsupported q.eq k.1", "unsupported"),
            ("k.gold_block q.eq k.1", None),
        ):
            case = synthetic(text)
            self.assertEqual(case.get("reason"), reason)
            self.assertNotIn("program", case)
            examples.append(case)
        case = synthetic("m.double k.gold_block q.eq k.1", incomplete=True)
        self.assertEqual(case.get("reason"), "incomplete_goals")
        examples.append(case)
        # Reuse frozen V23 reader dimensions as dummy weights. Each synthetic
        # frame enters after prediction, so these tests can run before fitting.
        src = candidate(ROOT / "turtlebench/v17/challenger.npz")["program.lua"].decode()
        runner = ROOT / "upstream/wasmcraft"
        with TemporaryDirectory(dir=ROOT / "deps") as temp:
            test = Path(temp) / "test.lua"
            data = Path(temp) / "data.lua"
            test.write_text(src.rpartition("return M")[0] + CHECK)
            data.write_text("return " + lua(examples))
            subprocess.run([str(ROOT/"deps/jdk/bin/java"), "-XX:ActiveProcessorCount=1",
                            "-XX:TieredStopAtLevel=1", "-cp", str(runner/"vendor/Cobalt-0.7.3.jar"),
                            str(runner/"tools/CobaltRunner.java"), str(test), str(data)], check=True)
