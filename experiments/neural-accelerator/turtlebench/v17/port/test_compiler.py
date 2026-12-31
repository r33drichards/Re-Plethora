"""Cross-language parity for synthetic frames, including invalid and reversed jobs."""
from collections import Counter
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import torch

from ...v9.slots import features, structure, words
from ..frame import compile_frame, interval, mask
from ..policy import Reader, windows
from .export import HERE, ROOT, base, lua, specification


def samples():
    intro = "left:s.left move:a.move gold:k.gold_block no:c.no ."
    condition = "gold:k.gold_block on the left:d.left minus:o.sub gold:k.gold_block on the right:d.right exceeds:q.gt two:k.2"
    for a,b,reverse,suffix in product(
        ["dig:a.dig up:d.above","place:a.place glass:b.glass below:d.below",
         "move:a.move right:s.right","place:a.place stone:b.stone above:d.above"],
        ["move:a.move left:d.left","place:a.place bricks:b.bricks in front:d.front","dig:a.dig ahead:d.front"],
        [False,True], [False,True]
    ):
        pieces = [(intro,0),(condition,1),(".",0)]
        for j,command in enumerate((a,b)):
            marker="if:c.if "+("false:c.no" if j^reverse else "true:c.yes")
            pieces.extend([(command,2),(marker,3)] if suffix else [(marker,3),(command,2)])
            pieces.append((".",0))
        pieces.append(("do not dig:a.dig left:d.left ever",0))
        yield pieces,reverse
    for bad in ("", "move:a.move", "dig:a.dig left:d.left right:d.right",
                "place:a.place up:d.above", "move:a.move up:d.above"):
        yield [(condition,1),(bad,2),("move:a.move up:d.above",2)],False
    yield [(intro,0),(condition,0)],False
    yield [(condition+" unsupported:unsupported",1)],False
    yield [("gold:k.gold_block",1),("?",0),("on the right",1)],False


CHECK = """
local function equal(a,b)
  if type(a)~="table" then return a==b end
  if type(b)~="table" then return false end
  for k,x in pairs(a) do if not equal(x,b[k]) then return false end end
  for k,x in pairs(b) do if a[k]==nil then return false end end
  return true
end
local function noalias(x,seen)
  if type(x)~="table" then return end
  assert(not seen[x])
  seen[x]=true
  for k,y in pairs(x) do noalias(y,seen) end
end
local cases=dofile(...)
for i,t in ipairs(cases.frames) do
  assert(equal(interval(t.roles),t.span),i)
  if t.span then assert(equal(maskFrame(t.tags,t.tokens,t.roles,t.span),t.mask),i) end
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
  local frame=compileFrame(reader,t.tags,t.roles,t.tokens)
  if t.goals then
    assert(equal(frame.goals,t.goals) and equal(frame.span,t.span),i)
    assert(frame.true_job==t.yes and frame.false_job==t.no,i)
    assert(equal(frame.operands,t.terms) and frame.relation==t.rel,i)
    assert(equal(frame.slot_logits,t.scores),i)
    frame.objective=frame.goals[1]
    noalias(independent(frame),{})
  else
    assert(not frame,i)
  end
end
for i,t in ipairs(cases.readers) do
  local H=t.H
  function H.linear(name,x)
    local w=H.w[name..".weight"]
    local row={}
    for j,v in ipairs(H.w[name..".bias"]) do
      for k,y in ipairs(x) do v=v+w[(j-1)*#x+k]*y end
      row[j]=v
    end
    return row
  end
  local tags,roles,tokens=predictFrame(H,t.goal)
  assert(equal(tags,t.tags) and equal(roles,t.roles) and equal(tokens,t.tokens),i)
end
"""


class TestCompiler(unittest.TestCase):
    def test_goals(self):
        frames=[]
        for pieces,reverse in samples():
            toks,tags,roles=[],[],[]
            for chunk,kind in pieces:
                for tok in chunk.split():
                    word,_,tag=tok.partition(":")
                    toks.append(word)
                    tags.append(tag or "_")
                    roles.append(kind)
            span=interval(roles)
            row=dict(tokens=toks,tags=tags,roles=roles,span=list(span) if span else None)
            if span:
                row["mask"]=mask(tags,toks,roles,span)
            scores=[[0,1],[1,0]] if reverse else [[1,0],[0,1]]
            p=compile_frame(tags,toks,roles,lambda _:torch.tensor(scores))
            if p:
                row.update(goals=p["goals"],yes=p["true_job"],no=p["false_job"],terms=p["operands"],
                           rel=p["relation"],scores=scores,features=features(structure(row["mask"],toks)))
            frames.append(row)
        self.assertEqual(sum("goals" in row for row in frames),48)
        readers=[]
        goal="Known, unknown: words! test-one? Yes."
        lex={"known":2,"words":3,".":4,"yes":5,"one":6}
        tokens=words(goal)
        labels=["_","k.1","q.gt","s.left","a.move"]
        with torch.random.fork_rng():
            torch.manual_seed(7701)
            for r in [2,3,4]:
                net=Reader(len(lex)+2,8,len(labels),r)
                x=windows(lex,tokens,r)
                y=net(x)
                weights={"framed.reader."+k:w.flatten().tolist() for k,w in net.state_dict().items()}
                cfg=dict(reader_width=8,reader_vocab=lex,reader_tags=labels,radius=r)
                readers.append(dict(H=dict(w=weights,framed=cfg),goal=goal,tokens=tokens,
                                    roles=y[:,:4].argmax(1).tolist(),
                                    tags=[labels[t] if word in lex else "_" for word,t in
                                          zip(tokens,y[:,4:].argmax(1).tolist(),strict=True)]))
        with TemporaryDirectory(dir=ROOT/"deps") as temp:
            runner = ROOT/"upstream/wasmcraft"
            program = Path(temp)/"test.lua"
            inputs = Path(temp)/"cases.lua"
            src=dict(base.files(challenger=True))["program.lua"] + (HERE/"frame.lua").read_bytes()
            program.write_text(src.decode().replace("return M\n", "") + CHECK)
            inputs.write_text("return "+lua(dict(frames=frames,readers=readers)))
            subprocess.run([str(ROOT/"deps/jdk/bin/java"),"-XX:ActiveProcessorCount=1",
                            "-XX:TieredStopAtLevel=1","-cp",str(runner/"vendor/Cobalt-0.7.3.jar"),
                            str(runner/"tools/CobaltRunner.java"),str(program),str(inputs)],check=True)

    def test_swaps(self):
        a,b=map(specification,("boundary2","boundary3"))
        self.assertEqual(a["goal"],b["goal"])
        self.assertEqual(Counter(v[3] for v in a["blocks"]),Counter(v[3] for v in b["blocks"]))
        self.assertEqual(sum(v!=w for v,w in zip(a["blocks"],b["blocks"],strict=True)),2)
        for i,scene in enumerate((a,b)):
            col=[x for x,_,_,name in scene["blocks"] if name=="gold_block"]
            self.assertEqual((col.count(0),sum(x>0 for x in col)),(i,1-i))
