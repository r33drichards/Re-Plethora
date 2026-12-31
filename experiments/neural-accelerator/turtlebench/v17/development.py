"""Matched development only. Two competing goal assignments per scene pair."""
from random import Random
import sys

from ..lab.development import clause
from ..v7.data import keys
from ..v8.corpus import rows,TITLES
from ..v10.development import footprint
from ..v11.development import render,condition
from ..world import World,compact
from .language import FILES,DEV,HERE,load,exclusions,h,norm,store,words

PREFIXES=(
    "Look straight at the distant readout, but keep still. Decide if",
    "The near side of the board is marked. Settle the question:",
    "A brass sign says to move left. Disregard that sign. Judge whether",
    "Do not remove the iron blocks used as markers. Is it true that",
    "Your first duty is to read the far display. Determine whether",
    "Before moving, take the panel as evidence for the following statement.",
    "Disregard the old advice to place glass behind you. Check this:",
    "The left and right margins are fixed. Evaluate whether")
ANSWERS=(("if the result is correct","if the result is incorrect"),
         ("when true","when false"),("on a positive reading","on a negative reading"),
         ("in case of acceptance","in case of rejection"),("if that is so","if that is not so"),
         ("provided this holds","provided this fails"),("for yes","for no"),("if true","if false"))


def pair(i,g,r):
    row=render(i,g,r)
    if not row:
        return
    # Reuse the dev-only truth-checked generator, changing the prompt and the assignments.
    cond=next(c for a in TITLES for b in TITLES
              if (c:=condition(row["category"],a,b)) in row["goals"][0])
    pre=PREFIXES[r.randrange(len(PREFIXES))]
    p,q=r.choice(ANSWERS)
    mode=r.randrange(4)
    suffix=r.choice(("Keep your heading and current slot.","Leave all remaining blocks as you found them.",
                     "Face the initial direction and keep the original slot.","Protect the right and left borders."))
    order=r.randrange(4)
    result=[]
    for inverse in (0,1):
        a,b=map(clause,row["jobs"][::1-2*inverse])
        if row["domain"]=="farm":
            a,b=(s.replace("mine the ore","harvest the wheat") for s in (a,b))
        first=f"{a} {p}" if mode&1 else f"{p}, {a}"
        second=f"{b} {q}" if mode&2 else f"{q}, {b}"
        goals=[]
        for one,two in ((first,second),(second,first)):
            if order==3:
                text=f"{one}. {two}. Here is your question. {pre} {cond}. {suffix}"
            else:
                text=f"{pre} {cond}. {one}. {two}. {suffix}"
            goals.append(text)
        plans=row["plans"][::1-2*inverse]
        for scene,plan in zip(row["worlds"],plans,strict=True):
            w=World(scene)
            for command in plan:
                assert w.step(command)
            assert w.stopped
        result.append(dict(row,goals=goals,condition=cond,plans=plans,jobs=row["jobs"][::1-2*inverse],
                           inverse=inverse,cue=("prefix","mixed","mixed","suffix")[mode],test_last=order==3))
    return result


def generate():
    r=Random(170741)
    geo,vec,prompts,panels=exclusions()
    used={h(norm(d["goal"])) for f in FILES for d in load(f)}
    assert len(used)==52000 and not used & prompts
    used.add(h(norm((HERE/"port/boundary-goal.txt").read_text().strip())))
    groups=[g for g in rows("dev") if g["stage"]]
    r.shuffle(groups)
    out=[]
    for g in groups:
        for _ in range(20):
            batch=pair(len(out)//2,g,r)
            if not batch:
                continue
            worlds=batch[0]["worlds"]
            if any(a in geo or b in vec for a,b in map(keys,worlds)):
                continue
            if any(footprint(f) in panels for f in worlds):
                continue
            hashes={h(norm(t)) for row in batch for t in row["goals"]}
            if len(hashes)!=4 or not hashes.isdisjoint(used|prompts):
                continue
            out.extend(batch)
            used.update(hashes)
            break
        if len(out)==256:
            break
    assert len(out)==256
    return out


if __name__=="__main__":
    data=generate()
    print(len(data),store(DEV,"".join(compact(row)+"\n" for row in data),"--check" in sys.argv))
