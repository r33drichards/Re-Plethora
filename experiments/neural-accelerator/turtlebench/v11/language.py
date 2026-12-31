"""Synthetic parallel instructions. Draw roles and jobs without any Minecraft test rows."""
from functools import lru_cache
from pathlib import Path
from random import Random
import sys

from ..v8.corpus import h, norm, store, read, TITLES, NUM
from ..v8.spatial import PALETTE
from ..v9.language import load, predicate, job, unpack, phrase
from ..v10 import language as old
from ..v10.spatial import action_jobs, expression
from ..world import compact

HERE = Path(__file__).resolve().parent
DEV = HERE/"development.jsonl.gz"
CACHE = HERE.parents[1]/"deps/v11-cache"
SIZES = (12000,6000,6000)
FILES = tuple(HERE/f"training-{i}.jsonl.gz" for i in range(1,len(SIZES)+1))


@lru_cache(None)
def historic():
    m = read(HERE.parent/"v10/sealed/manifest.json")
    return tuple(s|set(m[name+"_hashes"]) for s,name in zip(old.deny(),("geometry","vector","prompt")))


def term(r,i,level):
    name = TITLES[i]+":k."+PALETTE[i]
    material = r.choice((name+" blocks",name+" squares",name+" tiles",name,name+" markers"))
    row = old.area(r,r.choice(("near","midrow","far")))
    col = old.area(r,r.choice(("left","right","center","west_edge","east_edge")))
    region = r.choice((row,col,col,row+" "+col,col+" "+row))
    if level>=2 and r.random()<.35:
        region = r.choice(("in the two columns to the left:s.left","in the two columns to the right:s.right",
                          "in the row furthest:s.far away","along the outer left:s.west_edge edge",
                          "down the central:s.center column","on the right:s.right hand side",
                          "across the front:s.near row","in the center:s.midrow row","at the outer right:s.east_edge edge"))
    return r.choice((f"the count of {material} {region}",f"the number of {material} {region}",
                     f"{region}, the number of {material}",f"the {name} count {region}",
                     f"{material} {region}",f"the total {region} of {material}"))


def test(r,level):
    if r.random()<(.52 if level==1 else .25):
        return old.condition(r)
    i,j = r.sample(range(6),2)
    a,b = term(r,i,level),term(r,r.choice([i,j]),level)
    rel = r.choice(list(old.REL))
    op = old.annotate(r.choice(old.REL[rel]),"q."+rel)
    if level>=2 and r.random()<.4:
        op = r.choice(("is as many:q.eq as","does not fall below:q.ge","is no higher:q.le than",
                       "is strictly smaller:q.lt than","is larger:q.gt than","is the same:q.eq as",
                       "is unequal:q.ne to","is at least:q.ge as large as","is at most:q.le as large as"))
    mode = r.randrange(9)
    if mode==0:
        b = old.numeral(r,r.randint(0,5))
    elif mode in (1,2):
        a = old.arithmetic(r,a,r.choice((old.stock(r),term(r,j,level))))
    elif mode==3:
        b = old.arithmetic(r,b,r.choice((old.stock(r),term(r,i,level))))
    elif mode==4:
        left,right = r.choice([("left","right"),("right","left"),("far","near"),("west_edge","east_edge")])
        a = "the number of "+old.noun(r,i)+" "+old.area(r,left)
        b = r.choice(("the number ","the count ","those ",""))+old.area(r,right)
    elif mode==5 and level>=2:
        a = old.arithmetic(r,a,term(r,j,level))
        b = old.arithmetic(r,b,old.stock(r))
    elif mode==6 and level==3:
        a = old.arithmetic(r,a,term(r,j,level))+" minus:o.sub "+old.stock(r)
    return f"{a} {op} {b}"


CUES = [("if:c.if true:c.yes","if:c.if false:c.no"),
        ("if:c.if yes:c.yes","if:c.if no:c.no"),
        ("when:c.if it holds:c.yes","when:c.if it fails:c.no"),
        ("if:c.if the claim is true:c.yes","if:c.if the claim is false:c.no"),
        ("when:c.if correct:c.yes","when:c.if incorrect:c.no"),
        ("for a positive:c.yes answer","for a negative:c.no answer"),
        ("if:c.if so:c.yes","if:c.if not:c.no"),("on success:c.yes","on failure:c.no"),
        ("if:c.if it passes:c.yes","if:c.if it does not:c.no"),
        ("when:c.if this is true:c.yes","when:c.if this is false:c.no")]
EXTRA = [("if:c.if the answer is affirmative:c.yes","if:c.if the answer is negative:c.no"),
         ("for a true:c.yes verdict","for a false:c.no verdict"),
         ("should the test succeed:c.yes","should the test fail:c.no"),
         ("upon confirmation:c.yes","upon rejection:c.no"),
         ("is the condition satisfied:c.yes","is the condition unmet:c.no"),
         ("the yes:c.yes choice","the no:c.no choice"),
         ("with a positive:c.yes result","with a negative:c.no result"),
         ("provided:c.if it is true:c.yes","provided:c.if it is false:c.no"),
         ("in the affirmative:c.yes case","in the negative:c.no case"),
         ("if:c.if that checks out:c.yes","if:c.if that fails:c.no"),
         ("for a match:c.yes","for a mismatch:c.no"),
         ("on a pass:c.yes","on a fail:c.no")]


def generate(r,level,condition=test):
    blocked = r.randrange(18)==0
    cond = predicate(r,True) if blocked else condition(r,level)
    yes,no = job(r),job(r)
    pos,neg = r.choice(CUES+old.CUES if level==1 else EXTRA+CUES)
    if level>1 and r.random()<.20:
        pos,neg = phrase(r,True),phrase(r,False)
    prefix = r.choice(("Check whether","Is it true that","Using the initial scan, decide whether",
                     "Evaluate the following.","Read the display.","Do you see that",
                     "Consider this claim.","Before you move, test if","", "The condition is this."))
    tail = r.choice(("","Keep the rest unchanged.","Restore the initial heading and selected slot.",
                     "Stop with the same slot and heading.","Return to the original orientation.",
                     "End facing the way you started.","Leave everything else alone."))
    mode = r.randrange(8 if level==1 else 14)
    punct = r.choice((". ","; ",", and ", ". Then "))
    pair=[]
    for swap in (0,1):
        p,q,x,y = (neg,pos,no,yes) if swap else (pos,neg,yes,no)
        marker = "unless:c.unless" if swap else "if:c.if"
        a,b = f"{p}, {x}",f"{q}, {y}"
        c,d = f"{x} {p}",f"{y} {q}"
        if mode==0:
            body = f"{marker} {cond}, {x}. Otherwise:c.other {y}."
        elif mode==1:
            body = f"{x} {marker} {cond}. Otherwise:c.other {y}."
        else:
            forms = [(a,b),(c,d),(a,b),(c,d),(a,d),(c,b),
                     (f"{x} for {p}",f"{y} for {q}"),(f"{p} means {x}",f"{q} means {y}"),
                     (f"{x} ({p})",f"{y} ({q})"),(a,f"otherwise:c.other {y}"),
                     (f"{p}: {x}",f"{q}: {y}"),(f"{x} — {p}",f"{y} — {q}")]
            first,second=forms[mode-2]
            body = f"{prefix} {cond}. {first}{punct}{second}."
        text,tags = unpack(f"{body} {tail}")
        jobs = action_jobs(tags)
        if not jobs:
            return
        expr = None if blocked else expression(tags)
        if not expr and not blocked:
            return
        pair.append(dict(goal=text,tags=tags,slots=[swap,1-swap],blocked=blocked,
                         expression=expr,true_job=jobs[swap],false_job=jobs[1-swap]))
    assert pair[0]["true_job"]==pair[1]["true_job"] and pair[0]["expression"]==pair[1]["expression"]
    return pair


def corpus(check=False):
    used = set(historic()[2])
    used.add(h(norm((HERE/"port/spatial-goal.txt").read_text().strip())))
    for i,(size,path) in enumerate(zip(SIZES,FILES),1):
        r=Random(110143+i)
        out=[]
        while len(out)<2*size:
            pair = generate(r,i)
            if pair:
                keys={h(norm(item["goal"])) for item in pair}
                if len(keys)==2 and not used.intersection(keys):
                    out.extend(pair)
                    used.update(keys)
        print(path.name,len(out),store(path,"".join(compact(o)+"\n" for o in out),check),flush=True)


if __name__=="__main__":
    corpus("--check" in sys.argv)
