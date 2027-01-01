"""Exercise the Lua spatial compiler without a model or a benchmark."""
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from ...world import HEADINGS
from ..spatial import AXES, RELATIONS, action_jobs, evaluate, expression
from .export import HERE, ROOT, base, lua


def cases():
    for rel, depth, column in product(RELATIONS, *AXES):
        yield f"s.{column} k.gold_block s.{depth} q.{rel} k.1"
    for text in (
        "q.ge k.2 k.gold_block s.left",   # preposed threshold
        "q.lt s.left pivot s.right k.gold_block",  # single shared material
        "k.gold_block s.left o.sub k.first o.add k.2 q.ne k.glass",
        "k.second o.add k.bricks q.eq k.inventory",
        "k.fuel o.sub k.second q.ge k.0",
        "k.second q.lt k.first",  # no spatial or arithmetic cue
        "s.near s.far k.gold_block q.gt k.2",  # incompatible regions
        "k.iron_block s.near q.eq s.near",
        "s.near q.gt k.iron_block o.sub k.gold_block",
        "s.near k.gold_block q.eq k.1 o.sub",
        "k.first o.add k.first o.add k.first o.add k.first q.gt k.0",
        "k.1 o.sub k.2 q.gt k.3",
        "k.iron_block s.near q.lt q.eq k.gold_block",
        "q.ge k.2 pivot s.left pivot k.gold_block",
        "s.near k.first q.gt k.2",
        "unsupported s.near k.iron_block q.gt k.2",
    ):
        yield text


CHECK = """
local function equal(a,b)
  if type(a) ~= "table" then return a==b end
  if type(b) ~= "table" or #a~=#b then return false end
  for i,x in ipairs(a) do if not equal(x,b[i]) then return false end end
  return true
end
for i,t in ipairs(dofile(...)) do
  local sides,rel=expression(t.tags)
  assert(equal(sides,t.sides) and rel==t.rel,i)
  assert(equal(actionJobs(t.tags),t.jobs),i)
  if sides then
    local count=counter(t.obs)
    for k,side in ipairs(sides) do
      for j,v in ipairs(side) do assert(count(v[1])==t.counts[k][j],i) end
    end
  end
end
"""


class TestCompiler(unittest.TestCase):
    def test_spatial(self):
        generated = []
        for n, text in enumerate(cases()):
            tags = text.split() + "a.move d.front a.place b.glass d.above".split()
            record = dict(tags=tags, jobs=action_jobs(tags))
            expr = expression(tags) if "unsupported" not in tags else None
            if expr:
                obs = dict(facing=HEADINGS[n % 4], fuel=40,
                           items=[[1, "glass", 2], [2, "bricks", 7]],
                           blocks=[[d, 0, x, "gold_block" if x <= d else "iron_block"]
                                   for x, d in product(range(-1, 2), repeat=2) if d or x] +
                                  [[-3, 1, -3, "gold_block"], [3, 0, 3, "oak_log"]])
                _, _, counts = evaluate(expr, obs)
                record.update(obs=obs, sides=expr["operands"], rel=expr["relation"], counts=counts)
            generated.append(record)
        with TemporaryDirectory() as tmp:
            runner = ROOT / "upstream/wasmcraft"
            program = Path(tmp) / "verify.lua"
            fixtures = Path(tmp) / "inputs.lua"
            src = (base.HERE / "program.lua").read_text().rpartition("return M")[0]
            src += (HERE / "spatial.lua").read_text().rpartition("return M")[0]
            program.write_text(src + CHECK)
            fixtures.write_text("return " + lua(generated))
            subprocess.run([str(ROOT / "deps/jdk/bin/java"), "-XX:ActiveProcessorCount=1",
                            "-XX:TieredStopAtLevel=1", "-cp", str(runner / "vendor/Cobalt-0.7.3.jar"),
                            str(runner / "tools/CobaltRunner.java"), str(program), str(fixtures)], check=True)
