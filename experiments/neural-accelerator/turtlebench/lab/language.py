"""Synthetic sequence supervision for a learned tagger, with no live task data."""
from collections import Counter
from random import Random
import gzip
import json
import re
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F

from ..v8.corpus import NUM, SIDE, TITLES, banned, norm, h, digest
from ..v8.spatial import PALETTE, BUILD, WORDS
from .motor import OUT, HERE, SEEDS
from .reader import Reader, windows, words

WIDTHS=(32,96)
COUNT=12000


def labeled(text, key, offset=0):
    parts=text.split()
    parts[offset]+=":"+key
    return " ".join(parts)


def quantity(r, rich):
    mode=r.randrange(6 if rich else 4)
    if mode in (0,1):
        i=r.randint(0,1)
        which=("first","second")[i]
        tag="k."+which
        number=r.choice((str(i+1),NUM[i+1]))
        return r.choice([f"the {which}:{tag} stack size",f"the number of items in slot {number}:{tag}",
                         f"the size of the {which}:{tag} stack", f"slot {number}:{tag}",
                         f"the count in the {which}:{tag} slot", f"stack {number}:{tag}"])
    if mode==5:
        mat=r.choice(BUILD[:2])
        return r.choice([f"your {mat}:k.{mat} count",f"the number of {mat}:k.{mat} items"])
    idx=r.randrange(len(TITLES))
    noun=TITLES[idx]+":k."+PALETTE[idx]
    facets=dict(left=["on the left","left of you","to your left","to the left","on your left"],
                right=["on the right","right of you","to your right","to the right","on your right"],
                center=["in the middle column","in the central column","in the center","in the centre column"],
                near=["in the nearest row","in the closest row","in the near row","in the front row"],
                far=["in the farthest row","in the furthest row","in the back row","in the far row"],
                west_edge=["in the leftmost column"], east_edge=["in the rightmost column"])
    region=""
    if r.random()<.55:
        key=r.choice(list(facets))
        term=r.choice(facets[key])
        i=next(i for i,s in enumerate(term.split()) if s not in "in the column row to your you on of".split())
        region=labeled(term,"s."+key,i)
    phrase=r.choice([f"the count of {noun} blocks",f"the number of {noun} blocks",f"{noun} blocks",
                     f"the {noun} count",f"the {noun} tiles",f"the count of {noun}"])
    if rich and r.random()<.3 and region.startswith("in the"):
        return f"{region} the count of {noun} blocks"
    return phrase+" "+region


def condition(r,rich):
    a=quantity(r,rich)
    n=r.randrange(0,10)
    b=quantity(r,rich) if r.random()<.6 else r.choice([NUM[n],str(n)])+f":k.{n}"
    if rich and r.random()<.45:
        c=quantity(r,True)
        a=r.choice([f"{a} plus:o.add {c}",f"{a} minus:o.sub {c}",
                    f"the sum:o.add of {a} and {c}",f"the difference:o.sub between {a} and {c}",
                    f"{a} added:o.add to {c}",f"{a} less:o.sub {c}"])
    rel=r.choice(["exceeds:q.gt","is greater:q.gt than","is more:q.gt than","outnumbers:q.gt",
                  "is larger:q.gt than","is higher:q.gt than","is above:q.gt","is smaller:q.lt than",
                  "is below:q.lt","is less:q.lt than","is lower:q.lt than","is fewer:q.lt than",
                  "falls short:q.lt of","is under:q.lt","equals:q.eq","is equal:q.eq to",
                  "matches:q.eq","is exactly:q.eq","is the same:q.eq as","is at least:q.ge",
                  "is at most:q.le","does not equal:q.ne","differs:q.ne from"])
    return f"{a} {rel} {b}"


def action(r):
    op=r.choice(["dig","move","place"])
    terms=dict(dig="cut pick mine break extract harvest dig take gather reap remove excavate clear collect",
               move="move go travel shift advance fly walk head step proceed glide",
               place="place build install put set add lay construct")
    verb=r.choice(terms[op].split())+":a."+op
    obj=r.choice(dict(dig=["the wheat","one plant","the crop","the ore","the rock","a block","the mineral",""],
                      move=["one step","one block","one cell","a single square","one square",""],
                      place=["one $","a $ block","a block of $","$","one $ block"])[op])
    if op=="place":
        mat=r.choice(BUILD)
        name=r.choice(("brick","bricks")) if mat=="bricks" else mat
        obj=obj.replace("$",name+":b."+mat)
    d=r.randrange(6 if op!="move" else 4)
    where=r.choice(SIDE[d])
    index=next(i for i,w in enumerate(where.split()) if w not in "the on to in of your you straight directly".split())
    return f"{verb} {obj} {labeled(where,'d.'+WORDS[d],index)}"


def generate(r,rich):
    a,b,c=action(r),action(r),condition(r,rich)
    forms=[f"If {c}, {a}. Otherwise {b}",f"When {c}, {a}. If not, {b}",
           f"{a} when {c}, else {b}",f"Is it true that {c}? If so, {a}. If not, {b}",
           f"Unless:inv {c}, {a}. Otherwise {b}",f"{a} unless:inv {c}. If true, {b}"]
    if rich:
        forms.extend([f"Check whether {c}. If true, {a}. If false, {b}",
                      f"Provided {c}, {a}. Failing that, {b}",
                      f"Test whether {c}. If false:inv, {a}. If true, {b}",
                      f"Decide if {c}. For yes, {a}. For no, {b}",
                      f"Determine whether {c}. If not:inv, {a}. If so, {b}",
                      f"{a} if {c}, {b} in all other cases",
                      f"Check if {c}. On success, {a}. On failure, {b}",
                      f"If {c} then {a}, else {b}",
                      f"Does this hold? {c}. Yes means {a}, no means {b}",
                      f"Evaluate whether {c}. For a negative:inv answer {a}. For a positive answer {b}",
                      f"If {c} is false:inv, {a}. In any other case, {b}"])
    start=r.choice(["","Please","From your starting position,","Using the initial reading,","Before acting,","Decide once."])
    end=r.choice(["Return to your initial heading.","Face forward again.","Keep the rest intact.",
                  "Stop in the original orientation.","Restore your slot and heading.","","Leave the other blocks alone."])
    s=" ".join((start+" "+r.choice(forms)+". "+end).split())
    labels=[t or "_" for _,t in re.findall(r"([a-z0-9]+)(?::([a-z0-9_.]+[a-z0-9_]))?",s.lower())]
    goal=re.sub(r":[a-z0-9_.]+[a-z0-9_]", "", s)
    assert len(labels)==len(words(goal)),(s,goal,labels)
    assert sum(t.startswith("a.") for t in labels)==2
    return dict(goal=goal,tags=labels)


def corpus():
    r=Random(9144)
    seen=set.union(*(m[2] for m in banned().values()))
    rows=[]
    while len(rows)<COUNT:
        item=generate(r,len(rows)>=COUNT//3)
        key=h(norm(item["goal"]))
        if key in seen:continue
        seen.add(key)
        rows.append(item)
    return rows


def fit(data,width,seed):
    torch.manual_seed(seed)
    vocab={s:i+2 for i,s in enumerate(sorted({s for row in data for s in words(row["goal"])}))}
    tags=sorted({t for row in data for t in row["tags"]})
    index={t:i for i,t in enumerate(tags)}
    inputs=torch.cat([windows(vocab,row["goal"]) for row in data])
    targets=torch.tensor([index[t] for row in data for t in row["tags"]])
    model=Reader(len(vocab)+2,width,len(tags))
    optimizer=torch.optim.AdamW(model.parameters(),lr=.009)
    gen=torch.Generator().manual_seed(seed+50)
    log=[]
    for i in range(1000):
        if i==800:optimizer.param_groups[0]["lr"]=.002
        idx=torch.randint(len(targets),(512,),generator=gen)
        x=inputs[idx].clone()
        # Occlude neighboring context to make paraphrases less disruptive.
        mask=torch.rand(x.shape,generator=gen)<.16
        mask[:,2]=False
        x[mask & (x!=0)]=1
        score=model(x)
        loss=F.cross_entropy(score,targets[idx])
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        if i%100==99:
            log.append([i+1,loss.item(),(score.argmax(1)==targets[idx]).float().mean().item()])
    path=OUT/f"reader-{width}-{seed}.npz"
    arrays={"reader."+k:v.numpy() for k,v in model.state_dict().items()}
    np.savez_compressed(path,**arrays,tags=tags,vocab=json.dumps(vocab,sort_keys=True),width=width)
    info=dict(width=width,seed=seed,updates=log,trainable=sum(a.size for a in arrays.values()),
              tokens=len(targets),labels=len(tags),vocab=len(vocab),sha256=digest(path))
    path.with_suffix(".json").write_text(json.dumps(info,sort_keys=True)+"\n")
    print(width,seed,log[-1],flush=True)


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    OUT.mkdir(exist_ok=True)
    data=corpus()
    blob=gzip.compress(("\n".join(json.dumps(r,sort_keys=True) for r in data)+"\n").encode(),mtime=0)
    path=HERE/"expressions.jsonl.gz"
    if not path.exists():path.write_bytes(blob)
    assert path.read_bytes()==blob
    for seed in SEEDS:
        for width in WIDTHS:
            fit(data,width,seed)
