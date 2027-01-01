"""Grammar-supervised spatial roles. All data are generated from scratch."""
from functools import lru_cache
from random import Random

from ..lab.language import action
from ..v8.corpus import NUM, TITLES, h, norm, read, store
from ..v8.spatial import PALETTE
from ..v9.language import deny as previous, predicate, unpack, load
from ..world import compact
from .policy import HERE
from .spatial import action_jobs, expression

TRAIN = HERE/"training.jsonl.gz"
DEV = HERE/"development.jsonl.gz"
CACHE = HERE.parents[1]/"deps/v10-cache"
COUNT = 16000


@lru_cache(None)
def deny():
    order = read(HERE.parent/"v9/sealed/manifest.json")
    return tuple(x | set(order[field+"_hashes"])
                 for x,field in zip(previous(),("geometry","vector","prompt"),strict=True))


REGION = {
    "left": ("on the @left","to your @left","in the @left half","@left of center",
             "in the @left columns","on your @left side","@left of you","on the @left side",
             "in the two @left columns","in the @left portion"),
    "right": ("on the @right","to your @right","in the @right half","@right of center",
              "in the @right columns","on your @right side","@right of you","on the @right side",
              "in the two @right columns","in the @right portion"),
    "near": ("in the @nearest row","in the @closest row","in the @near row","in the @front row",
             "in the row @closest to you","in the @first row","in the row @nearest you",
             "in the @closest line","at the @front","in the @nearest rank"),
    "far": ("in the @farthest row","in the @furthest row","in the @far row","in the @back row",
            "in the @last row","in the most @distant row","in the @rear row",
            "in the row @farthest from you","in the @remote line","at the @back"),
    "center": ("in the @middle column","in the @central column","in the @center column",
               "in the @centre column","along the @center line","in the @middle file",
               "in the @middle","along the @centerline"),
    "midrow": ("in the @middle row","in the @central row","in the @center row","in the @second row"),
    "west_edge": ("in the @leftmost column","in the extreme @left column","along the @left edge",
                  "in the far @left column","at the @left end","in the @first column"),
    "east_edge": ("in the @rightmost column","in the extreme @right column","along the @right edge",
                  "in the far @right column","at the @right end","in the @last column"),
}

REL = {
    "gt": ("is @greater than","is @more than","@exceeds","is @above","is @higher than",
           "@outnumbers","is @larger than","is @over","@beats","@surpasses"),
    "lt": ("is @less than","is @below","is @lower than","is @under","is @fewer than",
           "falls @short of","is @smaller than","falls @below"),
    "eq": ("is @equal to","@equals","@matches","is @exactly","@is","is the @same as",
           "comes @to","is @identical to"),
    "ge": ("is at @least","is no @less than","@reaches or exceeds","is greater than or @equal to",
           "is @minimum","is @not below"),
    "le": ("is at @most","is no @more than","is at @maximum","is less than or @equal to",
           "is @not above","does @not exceed"),
    "ne": ("does @not equal","is @different from","@differs from","is @not","is @unequal to"),
}


def annotate(s, key):
    import re
    assert s.count("@")==1
    return re.sub(r"@(\w+)", lambda m:m[1]+":"+key,s)


def area(r, name):
    return annotate(r.choice(REGION[name]),"s."+name)


def numeral(r, n):
    return r.choice((str(n),NUM[n]))+":k."+str(n)


def stock(r):
    n = r.choice(["first","second","bricks","glass"])
    if n in ("bricks","glass"):
        word = r.choice(("brick","bricks")) if n=="bricks" else "glass"
        return annotate(r.choice(("the number of @! you carry","your @! count","your @! supply",
                                  "the @! in your inventory","the count of @! items","your stock of @!")).replace("!",word),
                        "k."+n)
    number = 1+int(n=="second")
    return annotate(r.choice(("the @! slot","the @! stack size","the number of items in the @! slot",
                              "the size of your @! stack","the items in slot @?","slot @?",
                              "the count in your @! slot","the number in slot @?","your @! stack",
                              "the number of items in slot @?")).replace("!",n).replace("?",r.choice([str(number),NUM[number]])),
                    "k."+n)


def noun(r, idx):
    return TITLES[idx]+":k."+PALETTE[idx]+r.choice((" blocks"," blocks"," tiles"," squares",""," markers"))


def count(r, idx, region):
    region = area(r,region) if region else ""
    what = noun(r,idx)
    if region and r.random()<.16:
        other = ("near","midrow","far") if not any(s in region for s in (":s.near",":s.far",":s.midrow")) else (
                 "left","center","right","west_edge","east_edge")
        region += " "+area(r,r.choice(other))
    prefix = r.choice(("the number of ","the count of ","the total of ","the quantity of ","",""))
    return r.choice((prefix+what+" "+region, what+" "+region, "the "+what+" count "+region,
                     region+", "+prefix+what, "the count "+region+" of "+what))


def operand(r):
    if r.random()<.21:
        return stock(r)
    return count(r,r.randrange(len(PALETTE)),r.choice([*REGION,"",""]))


def arithmetic(r,a,b):
    return r.choice((f"{a} plus:o.add {b}",f"{a} minus:o.sub {b}",f"{a} less:o.sub {b}",
                     f"the sum of {a} and:o.add {b}",f"the total of {a} and:o.add {b} together",
                     f"{a} combined:o.add with {b}",f"{a} added:o.add to {b}",
                     f"the difference of {a} and:o.sub {b}",f"{a} diminished:o.sub by {b}",
                     f"{a} and:o.add {b} together"))


def condition(r):
    mode = r.randrange(10)
    n = numeral(r,r.randrange(0,11))
    idx = r.randrange(len(PALETTE))
    region = r.choice(list(REGION))
    a = count(r,idx,region)
    b = r.choice([operand(r),n,operand(r)])
    rel = r.choice(list(REL))
    op = annotate(r.choice(REL[rel]),"q."+rel)
    if mode<2:
        q = r.choice(["more:q.gt than", "fewer:q.lt than", "exactly:q.eq", "at least:q.ge",
                      "at most:q.le", "no more:q.le than", "no fewer:q.ge than", "not:q.ne exactly"])
        stem = area(r,region)
        place = stem.removeprefix("in ").removeprefix("on ")
        mat = noun(r,idx)
        return r.choice((f"{place} contains {q} {n} {mat}", f"{place} has {q} {n} {mat}",
                         f"there are {q} {n} {mat} {stem}", f"{q} {n} {mat} are {stem}",
                         f"you see {q} {n} {mat} {stem}", f"{stem} you can find {q} {n} {mat}"))
    if mode==2:
        other = r.choice([k for k in REGION if k!=region])
        first, second = area(r,region), area(r,other)
        stem = r.choice(("more:q.gt","fewer:q.lt","less:q.lt"))
        mat = noun(r,idx)
        return r.choice((f"there are {stem} {mat} {first} than:pivot {second}",
                         f"there are {stem} {mat} {first} than:pivot {noun(r,r.randrange(6))} {second}",
                         f"there are as many:q.eq {mat} {first} as:pivot {second}",
                         f"the number of {mat} {first} {op} the count {second}",
                         f"the count {first} {op} the number of {mat} {second}"))
    if mode==3:
        return f"{stock(r)} {op} {a}"
    if mode in (4,5,6):
        a = arithmetic(r,a,operand(r))
    if mode==7:
        b = arithmetic(r,operand(r),operand(r))
    return f"{a} {op} {b}"


CUES = [
    ("If true:c.yes,","If false:c.no,"),
    ("If so:c.yes,","If not:c.no,"),
    ("If it holds:c.yes,","If it fails:c.no,"),
    ("When the statement is true:c.yes,","When the statement is false:c.no,"),
    ("For yes:c.yes,","For no:c.no,"),
    ("Yes:c.yes means","No:c.no means"),
    ("For a positive:c.yes answer,","For a negative:c.no answer,"),
    ("If the answer is yes:c.yes,","If the answer is no:c.no,"),
    ("On success:c.yes,","On failure:c.no,"),
    ("When satisfied:c.yes,","When unsatisfied:c.no,"),
    ("In that case:c.yes,","Otherwise:c.other,"),
    ("If correct:c.yes,","If incorrect:c.no,"),
    ("When this is the case:c.yes,","When this is not:c.no the case,"),
    ("If it passes:c.yes,","If it does not:c.no pass,"),
    ("On a match:c.yes,","On a mismatch:c.no,"),
]


def generate(r):
    blocked = r.randrange(14)==0
    cond = predicate(r,True) if blocked else condition(r)
    yes,no = action(r),action(r)
    prefix = r.choice(("","Before moving,","Using the initial observation,","From your first reading,",
                       "Consider the pattern ahead.","Look at the board.","First check the array.",
                       "Look at the display in front of you.","Use only blocks in the panel.",
                       "Inspect the far wall.","Using your starting position and facing,"))
    intro = r.choice(("Determine whether","Test if","Check this claim.","Decide if","See if",
                      "Decide whether","Check whether","Is it true that","The question is whether",
                      "Read this condition.","Test the following.",""))
    end = r.choice(("","Restore your heading and selected slot.","Keep all other blocks intact.",
                    "Face the initial direction and stop.","Restore your slot and orientation.",
                    "End facing the original direction with the same slot.","Leave everything else untouched."))
    pos,neg = r.choice(CUES)
    variant = r.randrange(12)
    pair = []
    for swap in (0,1):
        p,q,x,y = (neg,pos,no,yes) if swap else (pos,neg,yes,no)
        marker = "unless:c.unless" if swap else "if:c.if"
        if variant<2:
            s = f"{marker} {cond}, {x}. Otherwise:c.other {y}."
        elif variant==2:
            s = f"{x} {marker} {cond}. Else:c.other {y}."
        elif variant==3:
            s = f"{intro} {cond}? {p} {x}; {q} {y}."
        else:
            s = f"{intro} {cond}. {p} {x}. {q} {y}."
        text,tags = unpack(f"{prefix} {s} {end}")
        jobs = action_jobs(tags)
        if not jobs:
            return
        expr = expression(tags) if not blocked else None
        if not expr and not blocked:
            return
        pair.append(dict(goal=text,tags=tags,blocked=blocked,expression=expr,
                         true_job=jobs[swap],false_job=jobs[1-swap]))
    assert pair[0]["expression"]==pair[1]["expression"]
    assert pair[0]["true_job"]==pair[1]["true_job"]
    return pair


def corpus():
    r = Random(101733)
    used = set(deny()[2])
    output = []
    while len(output)<2*COUNT:
        pair = generate(r)
        if not pair:
            continue
        hashes = {h(norm(x["goal"])) for x in pair}
        if len(hashes)!=2 or hashes & used:
            continue
        used.update(hashes)
        output.extend(pair)
    return output


if __name__=="__main__":
    import sys
    rows = corpus()
    store(TRAIN,"".join(compact(row)+"\n" for row in rows),"--check" in sys.argv)
    print("Training",len(rows),"unsupported",sum(r["blocked"] for r in rows))
