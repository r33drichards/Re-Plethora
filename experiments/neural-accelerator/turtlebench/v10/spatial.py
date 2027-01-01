"""Spatial filters, signed arithmetic operands and strict action slot binding."""
import torch

from ..v8.spatial import local, JOBS, WORDS, BUILD, PALETTE
from ..v9.slots import structure, features
from ..world import HEADINGS, block_id

AXES = (("near","far","midrow"), ("left","right","center","west_edge","east_edge"))
RELATIONS = {"gt":lambda a,b:a>b, "ge":lambda a,b:a>=b, "lt":lambda a,b:a<b,
             "le":lambda a,b:a<=b, "eq":lambda a,b:a==b, "ne":lambda a,b:a!=b}


class Scene:
    """Coordinates are measured from the turtle at the first reading only."""

    def __init__(self, obs):
        heading = HEADINGS.index(obs["facing"])
        self.panel = []
        for x, y, z, name in obs["blocks"]:
            mat = block_id(name)
            if y == 0 and mat in PALETTE:
                depth, _, column = local(x, y, z, heading)
                self.panel.append((depth, column, mat))
        self.values = dict(first=0, second=0, bricks=0, glass=0, inventory=0, fuel=obs["fuel"])
        for slot, name, n in obs["items"]:
            if slot in (1,2):
                self.values[("first","second")[slot-1]] = n
            if name in BUILD:
                self.values[name] = self.values.get(name,0)+n
            self.values["inventory"] += n
        depths = [d for d,_,_ in self.panel] or [0]
        columns = [x for _,x,_ in self.panel] or [0]
        lo, hi = min(depths), max(depths)
        west, east = min(columns), max(columns)
        self.tests = dict(total=lambda d,x:True, left=lambda d,x:x<0,
                          right=lambda d,x:x>0, center=lambda d,x:x==0,
                          west_edge=lambda d,x:x==west, east_edge=lambda d,x:x==east,
                          near=lambda d,x:d==lo, far=lambda d,x:d==hi,
                          midrow=lambda d,x:2*d==lo+hi)

    def count(self, key):
        if key.isdigit():
            return int(key)
        if key in self.values:
            return self.values[key]
        mat, *regions = key.split(".")
        assert mat in PALETTE and regions
        return sum(m==mat and all(self.tests[r](d,x) for r in regions)
                   for d,x,m in self.panel)


def evaluate(program, obs):
    scene = Scene(obs)
    counts = [[scene.count(key) for key,sign in side] for side in program["operands"]]
    values = [sum(n*sign for n,(_,sign) in zip(ns,side,strict=True))
              for ns,side in zip(counts,program["operands"],strict=True)]
    truth = RELATIONS[program["relation"]](*values)
    return truth, values, counts


def action_jobs(tags):
    verbs = [(i,v[2:]) for i,v in enumerate(tags) if v.startswith("a.")]
    if len(verbs)!=2:
        return
    jobs = []
    for n,(i,verb) in enumerate(verbs):
        end = min(i+13, verbs[1][0] if not n else len(tags))
        tail = tags[i+1:end]
        ds = [v[2:] for v in tail if v.startswith("d.")]
        if not ds:
            return
        op = int(verb=="move")
        if verb=="place":
            mats = [v[2:] for v in tail if v.startswith("b.")]
            if not mats:
                return
            op = 2+BUILD.index(mats[0])
        jobs.append(op*6+WORDS.index(ds[0]))
    return jobs if jobs[0]!=jobs[1] else None


def term(part, shared):
    bases = [x[2:] for x in part if x.startswith("k.")]
    masks = {x[2:] for x in part if x.startswith("s.")}
    if not bases and masks and shared:
        bases = [shared]
    if len(bases)!=1:
        return
    key = bases[0]
    if key not in PALETTE:
        return key if not masks else None
    regions = []
    for axis in AXES:
        found = [name for name in axis if name in masks]
        if len(found)>1:
            return
        regions.extend(found)
    return ".".join([key]+(regions or ["total"]))


def side(parts, shared):
    # Operators delimit complete operand spans. A missing material is permitted
    # only if exactly one material is mentioned anywhere in the expression.
    result = []
    start, sign = 0, 1
    for i in range(len(parts)+1):
        if i==len(parts) or parts[i].startswith("o."):
            key = term(parts[start:i], shared)
            if not key or len(result)>=3:
                return
            result.append([key,sign])
            if i<len(parts):
                start, sign = i+1, -1 if parts[i]=="o.sub" else 1
    return result


def expression(tags):
    # Resolve infix comparisons, comparative determiners, and thresholds
    # which precede the counted material ("at least three ...").
    marks = [t for t in tags if t.startswith(("s.","k.","o.","q.")) or t=="pivot"]
    if not any(t.startswith(("o.","s.")) for t in marks):
        return
    q = [i for i,t in enumerate(marks) if t.startswith("q.")]
    if len(q)!=1:
        return
    index = q[0]
    rel = marks[index][2:]
    materials = {t[2:] for t in marks if t.startswith("k.") and t[2:] in PALETTE}
    shared = next(iter(materials)) if len(materials)==1 else None
    left, right = marks[:index], marks[index+1:]
    if "pivot" in marks:
        # A comparative word like "more" can itself precede both operands.
        raw = left+right
        if raw.count("pivot")!=1:
            return
        cut = raw.index("pivot")
        left, right = raw[:cut], raw[cut+1:]
    elif not any(t.startswith("k.") for t in left):
        digits = [t for t in right if t.startswith("k.") and t[2:].isdigit()]
        if len(digits)==1 and any(t.startswith("k.") and t not in digits for t in right):
            left, right = left+[t for t in right if t not in digits], digits
    a, b = side(left,shared), side(right,shared)
    if not a or not b or a==b:
        return
    if not any("." in k or not k.isdigit() for k,_ in a+b):
        return
    return dict(relation=rel, operands=[a,b])


def bind(tags, tokens, slot):
    if "unsupported" in tags:
        return
    expr = expression(tags)
    if not expr:
        return
    jobs = action_jobs(tags)
    if not jobs:
        return
    stream = structure(tags,tokens)
    logits = slot(torch.tensor(features(stream))).tolist()
    if logits[0][1]+logits[1][0] > logits[0][0]+logits[1][1]:
        true_job, false_job = jobs[::-1]
    else:
        true_job, false_job = jobs
    return dict(**expr,true_job=true_job,false_job=false_job,
                text_order=[JOBS[i] for i in jobs],structure=stream,slot_logits=logits)
