"""Fixed development-only assignment screen. Own layouts, templates and truth checks."""
from collections import Counter
from copy import deepcopy
from random import Random
import sys

from ..lab.development import clause
from ..v7.data import keys
from ..v8.corpus import rows, TITLES, digest
from ..v8.spatial import PALETTE, local
from ..v10.development import footprint
from ..world import HEADINGS, DIRECTIONS, World, compact
from .language import DEV, FILES, HERE, h, norm, read, load, store, historic

MANIFEST = "1eac242d6f3d7e59ce3c9b2f4aaeb3312f9d7600b0cc8169858aa517b0f13c5b"
KINDS = ("elision","near","difference","sum","compound","mixed","repeated","compare")


def exclusions():
    manifest=HERE/"sealed/manifest.json"
    assert digest(manifest)==MANIFEST
    data=read(manifest)
    deny=tuple(old|set(data[key+"_hashes"]) for old,key in zip(historic(),("geometry","vector","prompt")))
    return (*deny,set(data["panel_hashes"]))


def condition(kind,a,b):
    return {
        "elision":f"the number of {a} blocks to your left is higher than the number to your right",
        "near":f"there is exactly one {a} block in the nearest row",
        "difference":f"the count of {a} on the right minus the count of {b} on the right exceeds zero",
        "sum":f"the sum of {a} tiles on the left and {b} tiles on the right is two",
        "compound":f"the left half of the far row has at least one {a} block",
        "mixed":f"your first stack size plus the {a} count on the left is greater than the size of your first stack",
        "repeated":f"the number of {a} blocks in the far row is less than the number of {a} blocks in the closest row",
        "compare":f"there are more {a} blocks on the left than {b} blocks on the left"
    }[kind]


def render(i,group,r):
    kind=KINDS[i%8]
    fixture=deepcopy(group["worlds"][0])
    fixture["blocks"]=[p for p in fixture["blocks"] if not (p[1]==0 and p[3] in PALETTE)]
    head=HEADINGS.index(fixture["facing"])
    f,side=DIRECTIONS[head],DIRECTIONS[(head+1)%4]
    i1,i2=r.sample(range(4),2)
    m,n=PALETTE[i1],PALETTE[i2]
    col=r.choice((-2,-1))
    depth=5 if kind=="compound" else r.choice((3,4,5))
    a,b=(depth,col),(depth,r.choice((1,2)))
    if kind in ("near","repeated"):
        a,b=(3,col),(5,col)
    if kind=="difference":
        a,b=b,a
    cells=[(d,c) for c in range(-2,3) for d in range(3,6) if (d,c) not in [a,b]]
    cells=r.sample(cells,r.randint(6,11))+[a,b]
    if len(set(d for d,c in cells))!=3 or len(set(c for d,c in cells))!=5:
        return
    clutter={p:r.choice(["stone","cobblestone"]) for p in cells}
    task=group["choices"][(i//8)%4]
    jobs=task["options"][::1-2*task["inverted"]]
    worlds=[]
    for j in (0,1):
        cfg=deepcopy(fixture)
        clutter[a],clutter[b] = (m,n) if not j else (n,m)
        for (d,c),name in sorted(clutter.items()):
            cfg["blocks"].append([d*f[0]+c*side[0],0,d*f[2]+c*side[2],name])
        w=World(cfg)
        scan=w.observe()
        positions={mat:local(x,y,z,head) for x,y,z,mat in scan["blocks"] if y==0 and mat in (m,n)}
        dm,_,xm=positions[m]
        dn,_,xn=positions[n]
        desired={"elision":xm<0,"near":dm==3,"difference":xm>0 and xn<0,"sum":xm<0 and xn>0,
                 "compound":xm<0 and dm==5,"mixed":xm<0,"repeated":dm==3,"compare":xm<0 and xn>0}
        assert desired[kind]==(j==0) and len(positions)==2
        for call in task["plans"][j]:
            assert w.step(call)
        assert w.stopped
        worlds.append(cfg)
    assert Counter(x[3] for x in worlds[0]["blocks"])==Counter(x[3] for x in worlds[1]["blocks"])
    yes,no=map(clause,jobs)
    if group["domain"]=="farm":
        yes,no=(x.replace("mine the ore","harvest the wheat") for x in (yes,no))
    cond=condition(kind,TITLES[i1],TITLES[i2])
    intro=r.choice(("Decide this from the initial readings.","Before taking a step, decide whether",
                    "Judge this claim.","Looking from where you start, check if","Evaluate this question."))
    p,q=r.choice((("if true","if false"),("when it succeeds","when it fails"),("on acceptance","on rejection"),
                  ("if the statement is correct","if the statement is incorrect"),
                  ("for a positive answer","for a negative answer"),("if so","if not")))
    mode=((i//8)+i)%4
    a1=f"{yes} {p}" if mode&1 else f"{p}, {yes}"
    a2=f"{no} {q}" if mode&2 else f"{q}, {no}"
    goals=[f"{intro} {cond}. {x}. {y}. Keep your initial heading and slot."
           for x,y in ((a1,a2),(a2,a1))]
    return dict(worlds=worlds,plans=task["plans"],jobs=jobs,goals=goals,category=kind,
                cue=["prefix","mixed","mixed","suffix"][mode],site=group["site"],domain=group["domain"])


def dataset():
    r=Random(11871)
    geo,vec,texts,panels=exclusions()
    used={h(norm(s["goal"])) for path in FILES for s in load(path)}
    assert len(used)==48000 and not used & texts
    used.add(h(norm((HERE/"port/spatial-goal.txt").read_text().strip())))
    groups=[g for g in rows("dev") if g["stage"]]
    r.shuffle(groups)
    data=[]
    for g in groups:
        for _ in range(30):
            row=render(len(data),g,r)
            if not row or footprint(row["worlds"][0]) in panels:
                continue
            if any(a in geo or b in vec for a,b in map(keys,row["worlds"])):
                continue
            hashes={h(norm(t)) for t in row["goals"]}
            if len(hashes)!=2 or hashes.intersection(used|texts):
                continue
            data.append(row)
            used.update(hashes)
            break
        if len(data)==256:
            break
    assert len(data)==256,len(data)
    return data


if __name__=="__main__":
    data=dataset()
    store(DEV,"".join(compact(row)+"\n" for row in data),"--check" in sys.argv)
    print(len(data),Counter(r["category"] for r in data),Counter(r["cue"] for r in data))
