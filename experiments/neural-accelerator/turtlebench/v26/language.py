"""Independent synthetic positive and negative condition supervision."""
from functools import lru_cache
from pathlib import Path
from random import Random
import sys

from ..world import compact
from ..v8.corpus import h, norm, read, store, NUM, TITLES
from ..v8.spatial import PALETTE
from ..v9.language import load, unpack, job, phrase
from ..v9.slots import words
from ..v10.language import REL, annotate, area
from ..v11.language import CUES, EXTRA
from ..v17.language import exclusions as previous, segment, MORE, group as legacy
from ..v17.frame import IGNORE, TEST, ACTION, CUE
from .logic import expression
from ..v10.spatial import action_jobs

HERE=Path(__file__).resolve().parent
CACHE=HERE.parents[1]/"deps/v26-cache"
DEV=HERE/"development.jsonl.gz"
SIZES=(12000,)*5
FILES=[HERE/f"training-{i+1}.jsonl.gz" for i in range(len(SIZES))]


@lru_cache(None)
def exclusions():
    m=read(HERE/"sealed/manifest.json")
    return tuple(s | set(m[field+"_hashes"]) for s,field in
                 zip(previous(),("geometry","vector","prompt","panel"),strict=True))


def number(r,n=None):
    if n is None:n=r.randrange(13)
    return r.choice([str(n),NUM[n]])+f":k.{n}"


def atom(r,level):
    i=r.randrange(4)
    name=TITLES[i]+":k."+PALETTE[i]
    m=r.choice([name+" blocks",name+" tiles",name+" squares",name,name+" markers"])
    zone=r.choice(["left","right","near","far","center","midrow","west_edge","east_edge"])
    reg=area(r,zone)
    opts=[f"the number of {m} {reg}",f"the count of {m} {reg}",f"{m} {reg}",
          f"the {name} count {reg}", f"the {zone}:s.{zone} {name} count" if zone in ("near","far","left","right","center") else f"{m} {reg}"]
    if level>1:
        opts += [f"the total of {m} {reg}",f"how many {m} are {reg}",f"{reg} the {name} tally",
                 f"the {name} total {reg}",f"{reg} count the {m}",f"all {m} {reg}",f"{name} blocks"]
    if level>2:
        opts += [f"the {name} count {area(r,r.choice(['near','far']))} {area(r,r.choice(['left','right']))}",
                 "the size of stack one:k.first","the amount in slot two:k.second","the first:k.first stack size",
                 "the number of items in the second:k.second slot"]
    return r.choice(opts)


def relation(r,level):
    op=r.choice(list(REL))
    pool=list(REL[op])
    if level>1:
        pool+=dict(gt=["@beats","is strictly @larger than","is @bigger than","is @higher than"],
          lt=["is @smaller than","is strictly @less than","falls @below"],
          le=["is not @above","is no @higher than","is at @most as large as"],
          ge=["is no @lower than","is not @below","is at @least as large as"],
          eq=["is @identical to","is the @same as","@is","comes @to","@matches"],
          ne=["does @not equal","@differs from","is @unequal to"])[op]
    return annotate(r.choice(pool),"q."+op)


def operation(r,level,op,a,b):
    forms=dict(
        mul=[f"{a} times:m.mul {b}",f"the product:m.mul of {a} and:sep {b}",f"{a} multiplied:m.mul by {b}"],
        scale=[f"twice:m.double {a}",f"three:k.3 times:m.mul {a}",f"double:m.double {a}",f"triple:m.triple {a}"],
        gap=[f"the absolute difference:m.gap between {a} and:sep {b}",f"the gap:m.gap between {a} and:sep {b}"],
        div=[f"the integer quotient:m.div of {a} and:sep {b}",f"{a} divided:m.div by {b} rounded down"],
        mod=[f"the remainder:m.mod of {a} after dividing:sep by {b}",f"{a} modulo:m.mod {b}"],
        min=[f"the minimum:m.min of {a} and:sep {b}",f"the smaller:m.min of {a} and:sep {b}"],
        max=[f"the maximum:m.max of {a} and:sep {b}",f"the larger:m.max of {a} and:sep {b}"])
    if level>1:
        forms["mul"] += [f"multiplying:m.mul {a} by:sep {b}",f"{a} multiplied:m.mul with {b}",
                         f"the result of {a} times:m.mul {b}",f"the product:m.mul of {a} with:sep {b}"]
        forms["scale"] += [f"{a} doubled:m.double",f"thrice:m.triple {a}",f"four:k.4 times:m.mul {a}",
                           f"{a} tripled:m.triple",f"quadruple:m.quad {a}",f"twice:m.double as many as {a}"]
        forms["gap"] += [f"the difference:m.gap in magnitude between {a} and:sep {b}",
            f"the unsigned gap:m.gap between {a} and:sep {b}",f"the absolute gap:m.gap from {a} to:sep {b}",
            f"the distance:m.gap between {a} and:sep {b}",f"the magnitude:m.gap of {a} minus:sep {b}"]
    if level>2:
        forms["gap"] += [f"the positive difference:m.gap of {a} and:sep {b}",
                         f"the larger less the smaller:m.gap of {a} and:sep {b}",
                         f"the absolute value:m.gap of {a} minus:sep {b}"]
        forms["scale"] += [f"{number(r,r.randint(2,9))} times:m.mul {a}",f"{a} times:m.mul two:k.2",
                           f"two:k.2 times:m.mul {a}",f"the doubled:m.double value of {a}"]
    return r.choice(forms[op])


def balance(r,level):
    i=r.randrange(4)
    mat=TITLES[i]+":k."+PALETTE[i]
    side,other=r.choice([("left","right"),("right","left")])
    a,b=[f"on the {s}:s.{s}" for s in (side,other)]
    ref=r.choice(["from center","from the center column","to the middle","from the centre line"])
    def val(name,where):
        pool=[f"the sum of distances:m.dist {ref} for {name} blocks {where}",
              f"the total horizontal distance:m.dist {ref} of {name} {where}",
              f"the sum of {name} block distances:m.dist {ref} {where}"]
        if level>=2:
            pool += [f"the combined distance:m.dist of {name} blocks {where} {ref}",
                     f"the weighted:m.dist count of {name} tiles {where}",
                     f"the total distance:m.dist {ref} {where} for {name}",
                     f"the sum of the horizontal offsets:m.dist {ref} for {name} blocks {where}"]
        if level>=3:
            pool += [f"{where} the summed distances:m.dist of {name} blocks {ref}",
                     f"the {name} distance:m.dist sum {where}",f"the total {where} of {name} distances:m.dist {ref}",
                     f"the sum of the distances:m.dist of all {name} squares {where} {ref}"]
        return r.choice(pool)
    if level>=2 and r.random()<.25:
        return r.choice([f"the sums of {mat} distances:m.dist {ref} are equal:q.eq {a} and {b}",
                         f"the {mat} blocks balance:q.eq by distance:m.dist {ref} {a} and {b}",
                         f"the distance:m.dist sums for {mat} {a} and {b} are equal:q.eq"])
    lhs=val(mat,a)
    rhs=r.choice([val(mat,b),b,number(r),val("",b)])
    if rhs==b:rhs="the distance:m.dist sum "+b
    return lhs+" "+relation(r,level)+" "+rhs


def condition(r,level):
    kind=r.choice(["balance","balance","balance","scale","scale","gap","gap","mul","mul",
                   "div","mod","min","max","unavailable","unavailable","unavailable","zero"])
    if kind=="balance":return balance(r,level)
    a,b=atom(r,level),atom(r,level)
    q=relation(r,level)
    c=r.choice([number(r),number(r),atom(r,level)])
    if kind=="unavailable":
        desc=["yesterday:unsupported","tomorrow:unsupported","last week:unsupported","before the reboot:unsupported",
              "in a different dimension:unsupported","outside:unsupported sensor range","in an unreadable:unsupported book",
              "on the previous:unsupported scan","in a hidden:unsupported room","in the future:unsupported",
              "in an unloaded:unsupported chunk","behind a sealed:unsupported door","in an unknown:unsupported location"]
        if level>1:
            desc+=["in a distant village:unsupported","at midnight:unsupported","in another world:unsupported",
                   "in the next:unsupported reading","from the earlier:unsupported snapshot","on the prior:unsupported turn",
                   "from an inaccessible:unsupported log","beyond:unsupported the scanner","in a missing:unsupported record",
                   "one hour:unsupported ago","after this job finishes:unsupported","one minute:unsupported ago",
                   "from the last:unsupported run","before you arrived:unsupported","in an unseen:unsupported container"]
        if level>2:
            desc+=["on a remote:unsupported island","below the horizon:unsupported","out of view:unsupported",
                   "according to a deleted:unsupported file","in a locked:unsupported chest","on a separate server:unsupported",
                   "from a past:unsupported scan","on the next:unsupported day","on a lost:unsupported map",
                   "two days:unsupported ago","in a chest you cannot:unsupported scan","after a thousand ticks:unsupported"]
        if level>=5:
            desc+=["several minutes:unsupported ago","two hours:unsupported ago","four ticks:unsupported ago",
                   "at sunrise:unsupported","last night:unsupported","in an earlier:unsupported scan",
                   "from a previous:unsupported reading","when you started:unsupported","at another:unsupported site",
                   "from the next:unsupported observation","in an unobserved:unsupported area","out of range:unsupported",
                   "from memory:unsupported","on a hidden:unsupported board","after the next:unsupported scan",
                   "from a sensor that is offline:unsupported","a few hours:unsupported ago"]
        if r.random()<.3:
            other=r.choice(["median","variance","logarithm","sine","cosine","factorial","integral","percentile","entropy","rank"])
            return f"the {other}:unsupported of {a} {q} {c}"
        if r.random()<.55:a=operation(r,level,r.choice(["scale","gap","mul"]),a,b)
        return f"{a} {r.choice(desc)} {q} {c}"
    if kind=="zero":
        b=number(r,0)
        kind=r.choice(["div","mod"])
    elif kind in ("mod","div") or r.random()<.22:b=number(r,r.randint(1,7))
    expr=operation(r,level,kind,a,b)
    if level>=3 and r.random()<.22:
        c=operation(r,level,r.choice(["scale","gap","mul"]),atom(r,level),number(r))
    return f"{expr} {q} {c}" if r.random()<.8 else f"{c} {q} {expr}"


def generate(r,level):
    if r.random()<.15:
        batch=legacy(r,3)
        if not batch or any(p["blocked"] for p in batch):return
        return [dict(goal=p["goal"],regions=p["regions"],tags=p["tags"],kind="legacy") for p in batch[:2]]
    cond=condition(r,level)
    a,b=job(r),job(r)
    prefix=r.choice(["Check whether","Determine if","Decide whether","Test this claim.","Is it true that","Evaluate",""])
    note=""
    if level>=2:
        note=r.choice(["","Inspect this display once.","Use the current panel.","Do not move while reading.",
             "Ignore the previous estimate.","The earlier task is canceled.","Disregard the note about a distant room.",
             "The previous report is invalid.","The last command is canceled.","Use the scan now."])
    if level>=3 and r.random()<.5:
        old,_=unpack(condition(r,1))
        note=r.choice([f"Ignore this retired test. {old}.", f"Discard the old claim that {old}.",
                       "A previous note about yesterday is obsolete.","Ignore the previous order to dig to your left."])
    if level>=4 and r.random()<.4:
        note=r.choice(["If information is missing, stop.","Stop instead of guessing if evidence is unavailable.",
            "Act only when the test can be decided.","Stop when the answer cannot be determined.","Use no outside information."])
    if level>=5 and r.random()<.5:
        note=r.choice(["Forget what you saw two hours ago.","Do not use yesterday's statistics.",
            "Use only the present measurement.","Ignore the report from an offline sensor.",
            "Ignore the missing records.","Disregard the numbers from a previous observation.",
            "The remote site is out of scope.","Ignore the forecast for tomorrow."])
    cues=r.choice(CUES if level==1 else CUES+EXTRA+MORE)
    if level>2 and r.random()<.25:cues=phrase(r,True),phrase(r,False)
    mode=r.randrange(4 if level==1 else 7)
    suffix=r.choice(["","Keep the other blocks intact.","Restore your heading and slot.","Leave everything else alone."])
    out=[]
    for swap in (0,1):
        row=dict(tags=[],regions=[],chunks=[])
        add=lambda k,s:segment(row,k,s)
        add(IGNORE,note)
        def command(idx):
            if mode in (1,3,5):add(ACTION,[a,b][idx])
            add(CUE,cues[idx])
            if mode not in (1,3,5):
                add(IGNORE,",")
                add(ACTION,[a,b][idx])
        if mode==6:
            add(CUE,"unless:c.unless" if swap else "if:c.if")
        elif mode in (4,5):
            command(swap);add(IGNORE,".");command(1-swap);add(IGNORE,".")
        if mode!=6:add(IGNORE,prefix)
        add(TEST,cond)
        if mode==6:
            add(IGNORE,",");add(ACTION,[a,b][swap]);add(IGNORE,".")
            add(CUE,"otherwise:c.other");add(ACTION,[a,b][1-swap])
        elif mode not in (4,5):
            add(IGNORE,".");command(swap);add(IGNORE,".");command(1-swap)
        add(IGNORE,".");add(IGNORE,suffix)
        row["goal"]=" ".join(row.pop("chunks")).replace(" .",".").replace(" ,",",")
        assert len(row["tags"])==len(words(row["goal"]))
        if not action_jobs(row["tags"]):return
        row["kind"]="missing" if "unsupported" in row["tags"] else "math"
        if row["kind"]=="math" and not expression(row["tags"]):return
        out.append(row)
    return out


def create(i,check):
    r=Random(26071+i)
    used=set(exclusions()[2])
    for f in FILES[:i-1]:
        used.update(h(norm(row["goal"])) for row in load(f))
    for name in ("product","missing"):
        used.add(h(norm((HERE/f"port/{name}.txt").read_text().strip())))
    data=[]
    while len(data)<SIZES[i-1]:
        pair=generate(r,i)
        if pair:
            keys={h(norm(row["goal"])) for row in pair}
            if len(keys)==2 and used.isdisjoint(keys):
                data.extend(pair)
                used.update(keys)
    print(i,len(data),store(FILES[i-1],"".join(compact(row)+"\n" for row in data),check),flush=True)


if __name__=="__main__":
    for i in range(1,len(FILES)+1):
        create(i,"--check" in sys.argv)
