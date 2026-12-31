"""Curriculum extension prompted by missing equality markers in the simulator."""
from random import Random
import sys
from .language import FILES, HERE, DEV, old, load, h, norm, compact, store, historic, generate

EXTRA = HERE/"training-4.jsonl.gz"


def curriculum(r,level):
    from .language import term
    i,j=r.sample(range(6),2)
    a,b=term(r,i,level),term(r,j,level)
    if r.random()<.72:
        a=old.arithmetic(r,a,b)
    target=r.choice([old.numeral(r,r.randrange(0,11)),old.stock(r),term(r,r.randrange(6),level)])
    relation=r.choice(["is:q.eq","is:q.eq","is:q.eq","is:q.eq","is exactly:q.eq",
                       "is equal:q.eq to","is above:q.gt","is below:q.lt","is no less:q.ge than",
                       "is not:q.ne","is at most:q.le","is larger:q.gt than"])
    return f"{a} {relation} {target}"


def build():
    used=set(historic()[2])
    used.update(h(norm(x["goal"])) for f in FILES for x in load(f))
    used.update(h(norm(g)) for x in load(DEV) for g in x["goals"])
    used.add(h(norm((HERE/"port/spatial-goal.txt").read_text().strip())))
    data=[]
    rng=Random(141134)
    while len(data)<10000:
        pair=generate(rng,2,condition=curriculum)
        if not pair or pair[0]["blocked"]:
            continue
        hashes={h(norm(r["goal"])) for r in pair}
        if len(hashes)==2 and not hashes.intersection(used):
            data.extend(pair)
            used.update(hashes)
    return data


if __name__=="__main__":
    data=build()
    print(EXTRA.name,len(data),store(EXTRA,"".join(compact(r)+"\n" for r in data),"--check" in sys.argv))
