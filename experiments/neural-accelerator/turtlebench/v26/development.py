"""Synthetic training-independent layout pairs with separately computed arithmetic."""
from copy import deepcopy
from random import Random
import sys

from ..lab.development import clause
from ..v7.data import keys
from ..v8.corpus import rows,TITLES,NUM
from ..v8.spatial import PALETTE
from ..v10.development import footprint
from ..world import DIRECTIONS,HEADINGS,World,compact
from .language import FILES,DEV,HERE,load,exclusions,h,norm,store

KINDS=("scale","product","gap","distance","bound","quotient","missing","undefined")
CUES=(("if true","if false"),("when yes","when no"),("on success","on failure"),
      ("if correct","if incorrect"),("if this holds","if this fails"),("if so","if not"),
      ("for a positive result","for a negative result"),("when the claim holds","when it does not"))


def generate_pair(i,g,r):
    kind=KINDS[i%8]
    variant=(i//8)%4
    m,n=r.sample(range(4),2)
    base=deepcopy(g["worlds"][0])
    base["blocks"]=[p for p in base["blocks"] if not (p[1]==0 and p[3] in PALETTE)]
    face=HEADINGS.index(base["facing"])
    f,s=DIRECTIONS[face],DIRECTIONS[(face+1)%4]
    cells=r.sample([(d,x) for d in (3,4,5) for x in range(-2,3)],r.randrange(9,14))
    if len({x for d,x in cells})<5 or len({d for d,x in cells})<3:return
    left=[p for p in cells if p[1]<0]
    right=[p for p in cells if p[1]>0]
    if len(left)<2 or len(right)<2:return
    x,y=r.choice(left),r.choice(right)
    data={p:r.choice((m,n,4,5)) for p in cells}
    task=g["choices"][variant]
    jobs=task["options"][::1-2*task["inverted"]]
    worlds=[]
    totals=[]
    scale=2+int(variant==2)
    for j in range(2):
        data[x],data[y]=(m,4) if j==0 else (4,m)
        a=sum(data[p]==m for p in left)
        b=sum(data[p]==n for p in right)
        weight=sum(abs(p[1]) for p in left if data[p]==m)
        values=dict(scale=a*scale,product=a*b,gap=abs(a-b),distance=weight,
                    bound=min(a,b) if variant%2 else max(a,b),
                    quotient=a%2 if variant%2 else a//2,missing=None,undefined=None)
        totals.append(values[kind])
        scene=deepcopy(base)
        for (d,c),k in sorted(data.items()):
            scene["blocks"].append([d*f[0]+c*s[0],0,d*f[2]+c*s[2],PALETTE[k]])
        worlds.append(scene)
    reject=kind in ("missing","undefined")
    if not reject and (totals[0]==totals[1] or max(totals)>12):return
    if not reject and totals[0]<totals[1]:
        totals.reverse()
        worlds.reverse()
    a,b=TITLES[m],TITLES[n]
    lhs=f"the number of {a} blocks on your left"
    rhs=f"the count of {b} blocks to the right"
    zero=r.choice(["zero","0"])
    op="smaller" if variant%2 else "larger"
    text={
      "scale":[f"twice {lhs}",f"two times {lhs}",f"triple {lhs}",f"{lhs} doubled"],
      "product":[f"{lhs} times {rhs}",f"the product of {lhs} and {rhs}",f"{lhs} multiplied by {rhs}",f"multiplying {lhs} by {rhs}"],
      "gap":[f"the absolute difference between {lhs} and {rhs}",f"the unsigned gap between {lhs} and {rhs}",
             f"the distance between {lhs} and {rhs}",f"the magnitude of {lhs} minus {rhs}"],
      "distance":[f"the sum of distances from center for {a} blocks on the left",f"the combined horizontal distance from the center of {a} tiles on the left",
                  f"the {a} distance sum on the left",f"the sum of the distances from the middle column for {a} to the left"],
      "bound":[f"the {op} of {lhs} and {rhs}"]*4,
      "quotient":[f"the integer quotient of {lhs} and two",f"{lhs} modulo two",
                  f"{lhs} divided by two rounded down",f"the remainder of {lhs} after dividing by two"],
      "missing":[f"{lhs} last week",f"twice {lhs} on the previous reading",
                 f"{lhs} in the next snapshot",f"{lhs} six hours ago"],
      "undefined":[f"the integer quotient of {lhs} and {zero}",f"{lhs} modulo {zero}",
                   f"{lhs} divided by {zero} rounded down",f"the remainder of {lhs} after dividing by {zero}"]
    }[kind][variant]
    pivot=r.randint(0,6) if reject else (totals[1] if variant<2 else totals[0])
    relation=["exceeds","is greater than","is at least","is equal to"][variant]
    cond=f"{text} {relation} {r.choice([NUM[pivot],str(pivot)])}"
    pre=r.choice(["From the current display, decide whether","Compute this comparison.","Using the initial scan, check if",
                  "Ignore yesterday's count. Check whether","If the question cannot be answered, stop. Is it true that"])
    pos,neg=r.choice(CUES)
    mode=r.randrange(4)
    after=r.randrange(4)==0
    result=[]
    for inv in (0,1):
        aa,bb=map(clause,jobs[::1-2*inv])
        if g["domain"]=="farm":
            aa,bb=(s.replace("mine the ore","harvest the wheat") for s in (aa,bb))
        yes=f"{aa} {pos}" if mode&1 else f"{pos}, {aa}"
        no=f"{bb} {neg}" if mode&2 else f"{neg}, {bb}"
        goals=[]
        for p,q in ((yes,no),(no,yes)):
            parts=[f"{pre} {cond}.",f"{p}.",f"{q}."]
            if after:parts=parts[1:]+parts[:1]
            goals.append(" ".join(parts+["Retain your original slot and facing."]))
        plans=[["stop"],["stop"]] if reject else task["plans"][::1-2*inv]
        for scene,plan in zip(worlds,plans,strict=True):
            w=World(scene)
            for command in plan:assert w.step(command)
            assert w.stopped
        result.append(dict(worlds=worlds,goals=goals,plans=plans,category=kind,condition=cond,
             jobs=[-1,-1] if reject else jobs[::1-2*inv],values=totals,reject=reject,
             site=g["site"],test_last=after,domain=g["domain"]))
    return result


def generate():
    r=Random(260151)
    geo,vec,prompts,panels=exclusions()
    used={h(norm(d["goal"])) for f in FILES for d in load(f)}
    assert len(used)==60000 and not used & prompts
    groups=[g for g in rows("dev") if g["stage"]]
    r.shuffle(groups)
    out=[]
    for g in groups:
        for _ in range(80):
            batch=generate_pair(len(out)//2,g,r)
            if not batch:continue
            worlds=batch[0]["worlds"]
            if any(a in geo or b in vec for a,b in map(keys,worlds)):continue
            if any(footprint(f) in panels for f in worlds):continue
            hashes={h(norm(t)) for row in batch for t in row["goals"]}
            if len(hashes)!=4 or not used.isdisjoint(hashes) or prompts.intersection(hashes):continue
            out.extend(batch)
            used.update(hashes)
            break
        if len(out)==256:break
    assert len(out)==256
    return out


if __name__=="__main__":
    data=generate()
    print(len(data),store(DEV,"".join(compact(row)+"\n" for row in data),"--check" in sys.argv))
