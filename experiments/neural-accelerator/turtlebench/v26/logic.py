"""A small typed expression interpreter over the opening scan. No target or case data."""
import torch

from ..v8.spatial import JOBS, PALETTE
from ..v9.slots import structure, features
from ..v10.spatial import Scene, RELATIONS, term
from ..v11.binding import scoped
from ..v17.frame import objectives, interval

# Special operations each have a fixed arity. Refuse malformed programs
# instead of silently dropping an operand or reinterpreting a ratio as a sum.
BINARY = ("mul","gap","min","max","div","mod","add","sub")
SCALE = {"double":"2","triple":"3","quad":"4"}


def side(seq,shared):
    ops=[x[2:] for x in seq if x.startswith("m.")]
    if len(set(ops))>1:
        return
    op=ops[0] if ops else "id"
    args=[]
    current=[]
    for tag in seq+["sep"]:
        if tag.startswith(("k.","s.")):
            if tag.startswith("k.") and any(x.startswith("k.") for x in current):
                args.append(current)
                current=[]
            current.append(tag)
        elif current and (tag=="sep" or tag[2:] in BINARY):
            args.append(current)
            current=[]
    keys=[term(a,shared) for a in args]
    if not keys or not all(keys):
        return
    if op in SCALE:
        keys.insert(0,SCALE[op])
        op="mul"
    if len(keys)!=(2 if op in BINARY else 1):
        return
    if op=="dist" and "." not in keys[0]:
        return
    return op,keys


def expression(tags):
    marks=[t for t in tags if t.startswith(("s.","m.","k.","q.")) or t=="sep"]
    rel=[i for i,t in enumerate(marks) if t.startswith("q.")]
    if len(rel)!=1:
        return
    i=rel[0]
    relation=marks[i][2:]
    materials={t[2:] for t in marks if t.startswith("k.") and t[2:] in PALETTE}
    shared=next(iter(materials)) if len(materials)==1 else None
    left,right=marks[:i],marks[i+1:]
    # A single material can name both sides of a balance comparison.
    if shared and "m.dist" in marks and not any(t.startswith("k.") and t[2:]!=shared for t in marks):
        sides=[x for x in marks if x in ("s.left","s.right")]
        if len(sides)==2 and sides[0]!=sides[1] and not any(
                x.startswith("s.") and x not in sides for x in marks):
            left,right=(["m.dist","k."+shared,x] for x in sides)
    a,b=side(left,shared),side(right,shared)
    if not a or not b or a[0]==b[0]=="id":
        return
    return dict(operators=[a[0],b[0]],operands=[a[1],b[1]],relation=relation)


def compile_math(tags,tokens,regions,slot):
    span=interval(regions)
    if not span:
        return None,None
    start,end=span
    active=[start<=i<end or r==1 for i,r in enumerate(regions)]
    math=any(on and t.startswith("m.") for on,t in zip(active,tags))
    unavailable=any(on and t=="unsupported" for on,t in zip(active,tags))
    if not math and not unavailable:
        return None,None
    labels=[]
    for i,(t,r) in enumerate(zip(scoped(tags,tokens),regions)):
        keep=(active[i] and (t.startswith(("s.","m.","k.","q.")) or t=="sep")) or (
            r==2 and t.startswith(("a.","b.","d."))) or (r==3 and t.startswith("c."))
        labels.append(t if keep else "_")
    # Only intercept conditional requests. Routine mining and farming still
    # use the frozen controller, even if the goal includes a numeric word.
    if not any(t.startswith("c.") for t in labels) and sum(t.startswith("a.") for t in labels)<2:
        return None,None
    if unavailable:
        return None,"unsupported"
    expr=expression(labels)
    if not expr:
        return None,"incomplete_expression"
    goals=objectives(labels)
    if not goals:
        return None,"incomplete_goals"
    stream=structure(labels,tokens)
    logits=slot(torch.tensor(features(stream))).tolist()
    reverse=logits[0][1]+logits[1][0] > logits[0][0]+logits[1][1]
    bound=goals[::-1] if reverse else goals
    return dict(**expr,regions=regions,span=list(span),goals=[g.describe() for g in bound],
                true_job=bound[0].job(),false_job=bound[1].job(),text_order=[JOBS[g.job()] for g in goals],
                structure=stream,slot_logits=logits),None


def reduce(op,values):
    a=values[0]
    if op in ("id","dist"):
        return a
    b=values[1]
    if op=="mul":return a*b
    if op=="gap":return abs(a-b)
    if op=="min":return min(a,b)
    if op=="max":return max(a,b)
    if op=="div":return a//b
    if op=="mod":return a%b
    if op=="add":return a+b
    if op=="sub":return a-b
    raise ValueError(op)


def evaluate(program,obs):
    scene=Scene(obs)
    counts=[]
    values=[]
    for op,keys in zip(program["operators"],program["operands"],strict=True):
        if op=="dist":
            mat,*regions=keys[0].split(".")
            numbers=[sum(abs(x) for d,x,m in scene.panel if m==mat and
                         all(scene.tests[r](d,x) for r in regions))]
        else:
            numbers=[scene.count(key) for key in keys]
        counts.append(numbers)
        values.append(reduce(op,numbers))
    return RELATIONS[program["relation"]](*values),values,counts
