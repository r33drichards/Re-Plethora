"""Cross-runtime checks for spatial scope and slot binding on synthetic data."""
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import torch

from ...v9.slots import features, structure
from ...v10.spatial import evaluate
from ...world import HEADINGS
from ..binding import bind, scoped
from .export import HERE, ROOT, base, lua


def samples():
    # Deliberately confuse direction and area tags to exercise the boundary repair.
    for i, (a, b, postfix, reverse) in enumerate(product(
        ["on the left:d.left", "to your right", "the far:s.far left", "on the right edge",
         "left of you", "in the extreme right:d.right column"],
        ["on the right:d.right", "at the left", "in its right half", "left edge"],
        [False, True], [False, True],
    )):
        stem = f"gold:k.gold_block {a} plus:o.add iron:k.iron_block {b} exceeds:q.gt gold:k.gold_block {b} ."
        x, y = "walk:a.move to your left:s.left", "dig:a.dig to the right:s.right"
        u, v = ("true", "false") if not reverse else ("false", "true")
        commands = f"{x} if:c.if {u} . {y} if:c.if {v} ." if postfix else f"if:c.if {u} , {x} . if:c.if {v} , {y} ."
        yield stem + " " + commands, reverse
    for fragment in ("not true", "not false", "yes", "if no", "no fewer", "no less", "no more",
                     "true that", "unsupported:unsupported", "dig:a.dig near:s.near when right half",
                     "right", "on your left", "left side", "gold:k.gold_block on your left"):
        yield fragment, False


CHECK = """
local function equal(a,b)
  if type(a)~="table" then return a==b end
  if type(b)~="table" or #a~=#b then return false end
  for i,x in ipairs(a) do if not equal(x,b[i]) then return false end end
  return true
end
for i,t in ipairs(dofile(...)) do
  assert(equal(scoped(t.tags,t.tokens),t.scoped),i)
  local j=1
  local reader={linear=function(name,x)
    if name=="slot.0" then
      assert(equal(x,t.features[j]),i)
      return {0}
    end
    assert(name=="slot.2")
    local scores=t.scores[j]
    j=j+1
    return scores
  end}
  local jobs,sides,rel,logits=boundProgram(reader,t.tags,t.tokens)
  assert(equal(jobs,t.jobs) and equal(sides,t.sides) and rel==t.rel,i)
  assert(equal(logits,t.scores),i)
  if sides then
    local count=counter(t.obs)
    for k,side in ipairs(sides) do
      for j,v in ipairs(side) do assert(count(v[1])==t.counts[k][j],i) end
    end
  end
end
"""


class TestCompiler(unittest.TestCase):
    def test_scope_and_binding(self):
        generated = []
        for n, (text, reverse) in enumerate(samples()):
            entries = [s.partition(":") for s in text.split()]
            tokens = [w for w, _, _ in entries]
            tags = [tag or "_" for _, _, tag in entries]
            normalized = scoped(tags, tokens)
            item = dict(tokens=tokens, tags=tags, scoped=normalized)
            logits = [[0, 1], [1, 0]] if reverse else [[1, 0], [0, 1]]
            program = bind(tags,tokens,lambda x: torch.tensor(logits))
            if program:
                obs = dict(facing=HEADINGS[n % 4], fuel=40, items=[],
                           blocks=[[d, 0, x, "gold_block" if x <= d else "iron_block"]
                                   for x,d in product(range(-1, 2), repeat=2) if d or x])
                _, _, counts = evaluate(program, obs)
                item.update(sides=program["operands"], rel=program["relation"], obs=obs, counts=counts,
                            scores=logits, features=features(structure(normalized,tokens)),
                            jobs=[program["true_job"], program["false_job"]])
            generated.append(item)
        self.assertEqual(sum("jobs" in item for item in generated),96)
        with TemporaryDirectory(dir=ROOT/"deps") as temp:
            runner = ROOT / "upstream/wasmcraft"
            program = Path(temp)/"verify.lua"
            fixtures = Path(temp)/"inputs.lua"
            sources = (base.base.HERE/"program.lua",base.HERE/"spatial.lua",HERE/"binding.lua")
            program.write_text("".join(s.read_text().rpartition("return M")[0] for s in sources) + CHECK)
            fixtures.write_text("return " + lua(generated))
            subprocess.run([str(ROOT/"deps/jdk/bin/java"), "-XX:ActiveProcessorCount=1",
                            "-XX:TieredStopAtLevel=1", "-cp", str(runner/"vendor/Cobalt-0.7.3.jar"),
                            str(runner/"tools/CobaltRunner.java"), str(program), str(fixtures)], check=True)
