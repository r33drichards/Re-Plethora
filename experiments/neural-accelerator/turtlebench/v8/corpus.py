"""Curriculum generator. Raw worlds and demonstrations, never evaluation labels."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import gzip
import json
from pathlib import Path
from random import Random
import re

from ..v5.data import digest, norm, read
from ..v7.common import legacy
from ..v7.data import keys, protected
from ..world import ACTIONS, HEADINGS, DIRECTIONS, World, compact
from .spatial import BUILD, JOBS, KEYS, PALETTE, scene

HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
CACHE=HERE.parents[1]/"deps/v8-cache"
SEED=8137
COUNT={"train":(1600,1600,1800),"dev":(120,140,180)}
NAMES=("direct","simple","mixed")
# Directions follow the framing in the world model, relative to the opening heading.
SIDE=(("ahead","in front","straight forward","directly ahead","in front of you"),
      ("to your right","on the right","rightward","right","to the right"),
      ("behind","back","directly behind you","to the rear","backward"),
      ("left","to the left","on your left","leftward","to your left"),
      ("above","overhead","straight up","above you","upward"),
      ("underfoot","below","down","under you","downward"))
TITLES=("gold","iron","diamond","emerald","stone","cobblestone")
NUM=("zero","one","two","three","four","five","six","seven","eight","nine","ten","eleven","twelve")


def h(s):
    return sha256(s.encode()).hexdigest()


def teacher(f,job):
    op,d=divmod(job,6)
    left,right="turnLeft","turnRight"
    spin=[[],[right],[left,left],[left],[],[]][d]
    if op==1 and d==2:
        plan=["back"]
    else:
        core=[]
        if op>=2 and next(s for s,m,n in f["items"] if m==BUILD[op-2])==2:
            core=["select2"]
        cmd=("dig","forward","place")[min(op,2)]
        if d>=4:
            cmd=("up" if op==1 else cmd+"Up") if d==4 else cmd+"Down"
        plan=spin+core+[cmd]+(["select1"] if core else [])
        plan+=[right if a==left else left for a in reversed(spin)]
    return plan+["stop"]


def phrase(rng,domain,job):
    op,d=divmod(job,6)
    where=rng.choice(SIDE[d])
    if op==0:
        verb=rng.choice(("gather","harvest","reap","cut","pick") if domain=="farm" else
                        ("mine","dig","extract","remove","break","take"))
        item=rng.choice(("the wheat","the crop","one plant","the ripe wheat")) if domain=="farm" else rng.choice(
            ("the ore","the block","one ore block","the rock","the mineral",""))
    elif op==1:
        verb=rng.choice(("shift","travel","go","move","fly","step","walk","advance"))
        item=rng.choice(("one block","one step","a single square","one cell","",""))
    else:
        material=BUILD[op-2]
        if material=="bricks" and rng.random()<.5:
            material="brick"
        verb=rng.choice(("place","put","install","lay","set","add","build"))
        item=rng.choice((material,"one "+material,"a block of "+material,material+" block"))
    return " ".join(("@"+verb+" "+item+" "+where).split())


def wording(rng,domain,pair,condition,stage,dev):
    a,b=[phrase(rng,domain,j) for j in pair]
    end=rng.choice(("Finish facing the way you started.","Restore the starting heading and selected slot.",
                    "End with the same orientation and slot.","Face the original direction again.",
                    "Stop facing forward.","Leave all other blocks alone.",""))
    sign=0
    if stage==0:
        text=rng.choice([a,"Please "+a,"Only "+a,"For this job, "+a])
    else:
        c=condition
        forms=[(f"If {c}, {a}. Otherwise {b}",0),
               (f"{a} when {c}, else {b}",0),
               (f"When {c}, {a}. If not, {b}",0),
               (f"Is it true that {c}? If so, {a}. If not, {b}",0)]
        if stage==2:
            forms.extend([(f"Unless {c}, {a}. Otherwise {b}",1),
                          (f"{a} unless {c}. If true, {b}",1),
                          (f"Test if {c}. If false, {a}. If true, {b}",1),
                          (f"Provided {c}, {a}. Failing that, {b}",0),
                          (f"Decide whether {c}. On success, {a}. On failure, {b}",0),
                          (f"Check if {c}. If not, {a}. If yes, {b}",1),
                          (f"{a} if {c}. In every other case, {b}",0)])
        text,sign=rng.choice(forms)
    if dev:
        text=rng.choice(("Today's order is to ","Your assignment. ","At this location, "))+text
    marked=(text+". "+end).strip()
    indices=[len(re.findall("[a-z0-9]+",marked[:i].lower())) for i,c in enumerate(marked) if c=="@"]
    return marked.replace("@",""),indices,sign


def question(rng,stage):
    # Two quantities and a comparison, supervised during training only.
    n=rng.randint(2,7)
    num=rng.choice((str(n),NUM[n]))
    area=rng.randrange(4 if stage==1 else 7)
    if area==0:
        left=rng.choice(("first","second"))
        label="the number of items in "+rng.choice((left+" slot","slot "+("one" if left=="first" else "two")))
        right=str(n)
        other=num
    elif area==1:
        left,right=rng.choice((("first","second"),("second","first")))
        label=f"the {left} stack size"
        other=f"the {right} stack size"
    else:
        material=rng.randrange(len(PALETTE))
        facet="total" if area in (2,3) else rng.choice(("left","right","center","near","far","west_edge","east_edge"))
        side={"left":"on the left","right":"on the right","center":"in the middle column",
              "near":"in the closest row","far":"in the furthest row","west_edge":"in the leftmost column",
              "east_edge":"in the rightmost column","total":""}[facet]
        label=("the count of "+TITLES[material]+" blocks "+side).strip()
        left=PALETTE[material]+"."+facet
        if area==3:
            competitor=(material+rng.randint(1,len(PALETTE)-1))%len(PALETTE)
            right=PALETTE[competitor]+".total"
            other="the count of "+TITLES[competitor]+" blocks"
        else:
            if facet!="total":
                n=rng.choice((0,1,2))
                num=rng.choice((str(n),NUM[n]))
            right,other=str(n),num
    rel=rng.randrange(3)
    word=rng.choice((("is greater than","exceeds","is more than","is above"),
                     ("is below","is smaller than","is less than","is under"),
                     ("is exactly","equals","is equal to","matches"))[rel])
    return f"{label} {word} {other}",[KEYS.index(left),KEYS.index(right),rel]


def options(rng,domain):
    if domain=="ore":
        return rng.sample(range(6),4)
    if domain=="farm":
        return rng.sample(range(4),4)
    if domain=="walk":
        return rng.sample(range(6,10),4)
    return None


def generate(rng,stage):
    domain=rng.choice(("ore","farm","walk","build"))
    heading=rng.randrange(4)
    front,right=DIRECTIONS[heading],DIRECTIONS[(heading+1)%4]
    def cell(f,y,r):
        return (front[0]*f+right[0]*r,y,front[2]*f+right[2]*r)
    blocks={}
    choice=options(rng,domain)
    stocks=rng.sample(BUILD,2)
    if domain=="build":
        choice=[(2+BUILD.index(rng.choice(stocks)))*6+d for d in rng.sample(range(6),4)]
        blocks[0,-1,0]="air"
    if domain in ("ore","farm"):
        for k in range(4):
            a=DIRECTIONS[k]
            if domain=="farm":
                blocks[a]="wheat[age=7]"
                blocks[a[0],-1,a[2]]="farmland[moisture=7]"
            else:
                blocks[a]=rng.choice(("gold_ore","iron_ore","coal_ore","copper_ore"))
        if domain=="ore":
            for y in (-1,1):
                blocks[0,y,0]=rng.choice(("iron_ore","coal_ore","copper_ore"))
    # Vary geometry and irrelevant background, independently of the answers.
    for p in rng.sample([cell(f,y,r) for f in range(-6,-1) for y in (-1,0,1)
                         for r in range(-3,4)],rng.randint(1,4)):
        blocks[p]=rng.choice(("bedrock","oak_log","barrel"))
    drops=[]
    if rng.random()<.45:
        drops.append([*cell(-2,0,0),"wheat_seeds",1])
        blocks.pop(cell(-2,0,0),None)
    if stage:
        cond,args=question(rng,stage)
    else:
        cond,args="",[0,1,0]
    left,other,rel=args
    qa,qb=KEYS[left],KEYS[other]
    a,b=rng.randint(2,11),rng.randint(2,11)
    if qa in ("first","second"):
        k=int(qb) if qb.isdigit() else rng.randint(3,10)
        value=k+int(rel==0)-int(rel==1)
        if qa=="first":
            a=value
            if not qb.isdigit():b=k
        else:
            b=value
            if not qb.isdigit():a=k
    pattern=[(f,r) for f in range(3,6) for r in range(-2,3)]
    if qa not in ("first","second"):
        goal,facet=qa.split(".")
        rival=qb.split(".")[0] if not qb.isdigit() else None
        field=[(f,r) for f,r in pattern if dict(total=True,left=r<0,right=r>0,center=r==0,
                  near=f==3,far=f==5,west_edge=r==-2,east_edge=r==2)[facet]]
        k=int(qb) if not rival else rng.randint(2,5)
        count=k+int(rel==0)-int(rel==1)
        if count<0 or count>len(field):return
        palette=[m for m in PALETTE if m not in (goal,rival)]
        filled=rng.sample(field,count)
        for f,r in pattern:
            blocks[cell(f,0,r)]=goal if (f,r) in filled else rng.choice(palette)
        if rival:
            for f,r in rng.sample([p for p in field if p not in filled],k):
                blocks[cell(f,0,r)]=rival
        pool=filled if (rel==0 or (rel==2 and count>0)) else [p for p in field if p not in filled]
        f,r=rng.choice(pool)
        switch=cell(f,0,r)
        replacement=goal if blocks[switch]!=goal else rng.choice(palette)
    elif rng.random()<.65:
        for f,r in rng.sample(pattern,rng.randint(3,13)):
            blocks[cell(f,0,r)]=rng.choice(PALETTE)
    f=dict(blocks=[[*p,m] for p,m in sorted(blocks.items())],
           facing=HEADINGS[heading],drops=drops,items=[[1,stocks[0],a],[2,stocks[1],b]],
           fuel=rng.choice([18,30,43,55,63,85,112]),budget=12)
    worlds=[f]
    if stage:
        g=deepcopy(f)
        if qa in ("first","second"):
            g["items"][left][2]+=(-1 if rel!=1 else 1)
        else:
            row=next(x for x in g["blocks"] if tuple(x[:3])==switch)
            row[3]=replacement
        worlds.append(g)
        for i,s in enumerate(worlds):
            _,q=scene(World(s).observe())
            assert bool((q[left]>q[other],q[left]<q[other],q[left]==q[other])[rel])==(i==0)
    return domain,choice,worlds,cond,args


def banned():
    # Only hashes from the new independent benchmark are read here.
    checks=protected()
    path=HERE/"sealed/manifest.json"
    assert digest(path)=="3131881a95b11b2dae4706ee0b45842cc5721dd77b551f476ee692329ad2c614"
    manifest=read(path)
    checks["transfer"]=tuple(set(manifest[k+"_hashes"]) for k in ("geometry","vector","prompt"))
    old=HERE.parent/"v7/sealed/manifest.json"
    assert read(old)["sha256"]=="7ab9357db2715064efe70b62ba0a3ec834f1a4341ff837ccccbb7fedd92d2a39"
    return checks


def store(path,text,check):
    blob=gzip.compress(text.encode(),mtime=0) if path.suffix==".gz" else text.encode()
    if check or path.exists():
        assert path.read_bytes()==blob,path
    else:
        path.write_bytes(blob)
    return sha256(blob).hexdigest()


def generate_split(rng,name,deny,counts):
    used=[set() for _ in range(3)]
    stats={}
    output=[]
    for level,wanted in enumerate(counts):
        n=tries=0
        jobset,phrases,domain_counts=set(),set(),Counter()
        while n<wanted:
            tries+=1
            assert tries<wanted*200
            example=generate(rng,level)
            if not example:continue
            domain,choices,worlds,cond,args=example
            if name=="dev":
                # A visible, non-interactive overhead obstacle reserves a new context.
                for f in worlds:
                    x,_,z=DIRECTIONS[HEADINGS.index(f["facing"])]
                    f["blocks"].append([x,1,z,"obsidian"])
            sigs=[keys(f) for f in worlds]
            if any(g in deny[0] or v in deny[1] for g,v in sigs):continue
            tasks=[]
            # Cyclic pairing keeps the four jobs mutually exclusive in both worlds.
            for j,one in enumerate(choices):
                pair=[one,choices[(j+1)%len(choices)]]
                goal,indices,flip=wording(rng,domain,pair,cond,level,name=="dev")
                if h(norm(goal)) in deny[2]:break
                plans=[]
                if not level:pair=pair[:1]
                for i,f in enumerate(worlds):
                    job=pair[i^flip]
                    plan=teacher(f,job)
                    w=World(f)
                    for a in plan:assert w.step(a),(domain,job,plan)
                    assert w.stopped and len(plan)<=f["budget"]
                    plans.append(plan)
                tasks.append(dict(goal=goal,positions=indices,options=pair,inverted=flip,plans=plans))
            if len(tasks)!=4:continue
            for task in tasks:
                z=h(norm(task["goal"]))
                used[2].add(z)
                phrases.add(z)
                jobset.update(task["options"])
            for g,v in sigs:
                used[0].add(g)
                used[1].add(v)
            domain_counts[domain]+=1
            output.append(dict(site=f"{name}-{level}-{n:04d}",stage=level,domain=domain,
                               query=args,worlds=worlds,choices=tasks))
            n+=1
        stats[NAMES[level]]=dict(groups=n,requests=n*4*(1 if not level else 2),
                                unique_text=len(phrases),domain=domain_counts,attempts=tries,jobs=len(jobset))
        print(name,NAMES[level],n,"from",tries,"unique requests",len(phrases),flush=True)
    return output,stats,used


def rows(name):
    with gzip.open(DATA/(name+".jsonl.gz"),"rt") as src:
        for line in src:yield json.loads(line)


def build(check=False):
    if not __debug__:raise RuntimeError("Keep verification assertions enabled")
    DATA.mkdir(exist_ok=True)
    checks=banned()
    deny=[set.union(*(v[i] for v in checks.values())) for i in range(3)]
    seen=[set() for _ in range(3)]
    general=set()
    for part in ("train","dev"):
        for _,f,c,_ in legacy(part):
            a,b=keys(f)
            seen[0].add(a)
            seen[1].add(b)
            texts=[c["goal"],*c.get("rewrites",[])]
            seen[2].update(h(norm(t)) for t in texts)
            if part=="train":general.update(texts)
    def intersections(bag):
        return {name:[len(a&b) for a,b in zip(bag,other)] for name,other in checks.items()}
    before=intersections(seen)
    assert not any(any(row) for row in before.values()),before
    # Also avoid exact overlap with the retention benchmark in the new corpus.
    from ..mc_harbor.v4 import suites
    for tasks,_ in suites().values():
        for r in tasks:
            g,v=keys(r["fixture"])
            deny[0].add(g)
            deny[1].add(v)
            deny[2].add(h(norm(r["fixture"]["goal"])))
    summary=dict(seed=SEED,files={},splits={},old_exclusions=before,overlap_fields=[
        "geometry","initial_197_bits","normalized_text"],generator=digest(Path(__file__)),
        new_seal=digest(HERE/"sealed/manifest.json"),general_prompts=len(general))
    filename="general.json.gz"
    summary["files"][filename]=store(DATA/filename,compact(sorted(general))+"\n",check)
    combined=[set() for _ in range(3)]
    for i,name in enumerate(("train","dev")):
        output,stats,used=generate_split(Random(SEED+i),name,deny,COUNT[name])
        for a,b in zip(deny,used):a.update(b)
        for a,b in zip(combined,used):a.update(b)
        filename=name+".jsonl.gz"
        summary["files"][filename]=store(DATA/filename,"".join(compact(r)+"\n" for r in output),check)
        summary["splits"][name]=dict(stages=stats,unique=[len(x) for x in used])
    summary["new_exclusions"]=intersections(combined)
    assert not any(any(row) for row in summary["new_exclusions"].values())
    store(DATA/"manifest.json",json.dumps(summary,sort_keys=True,indent=2)+"\n",check)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    build(p.parse_args().check)
