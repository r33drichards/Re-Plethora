"""Independent matched layout development using the old simulator, never a test case."""
from collections import Counter
from copy import deepcopy
from random import Random
import sys

from ..v5.data import identifiers
from ..v7.data import keys
from ..v8.corpus import digest, h, norm, read, store, rows, TITLES
from ..v8.spatial import PALETTE, local
from ..lab.development import clause
from ..world import HEADINGS, DIRECTIONS, World, compact
from .language import HERE, TRAIN, DEV, deny, load

SEAL = "32456cc5de7aff505550e848390d6e3df5a9f1ce3dcaa7d36103a4fa6020668b"


def exclusions():
    path = HERE/"sealed/manifest.json"
    assert digest(path)==SEAL
    meta = read(path)
    blocked = [old | set(meta[k+"_hashes"]) for old,k in zip(deny(),("geometry","vector","prompt"),strict=True)]
    return (*blocked,set(meta["panel_hashes"]))


def footprint(f):
    return h(compact(sorted((d,x) for x,y,d,empty in identifiers(f)[0][0]
                            if y==0 and 3<=d<=5 and -2<=x<=2 and not empty)))


def render(group, i, cells, r):
    base = deepcopy(group["worlds"][0])
    t = group["choices"][i%4]
    jobs = t["options"][::1-2*t["inverted"]]
    a,b = [clause(x) for x in jobs]
    if group["domain"]=="farm":
        a,b = [s.replace("mine the ore","harvest the wheat") for s in (a,b)]
    face = HEADINGS.index(base["facing"])
    fwd, side = DIRECTIONS[face],DIRECTIONS[(face+1)%4]
    base["blocks"] = [x for x in base["blocks"] if not (x[1]==0 and x[3] in PALETTE)]
    x,z = r.sample(range(4),2)
    m,n = PALETTE[x],PALETTE[z]
    one,two = TITLES[x],TITLES[z]
    left,right = r.choice([(d,c) for d,c in cells if c<0]),r.choice([(d,c) for d,c in cells if c>0])
    near,far = r.choice([p for p in cells if p[0]==3]),r.choice([p for p in cells if p[0]==5])
    mode = i%4
    if mode==0:
        yes,no = left,right
        test = f"the number of {one} blocks on the left exceeds the number on the right"
    elif mode==1:
        yes,no = near,far
        test = f"the closest row has exactly one {one} block"
    elif mode==2:
        yes,no = far,near
        test = f"the {one} count in the far row minus the {two} count in the far row is above zero"
    else:
        yes,no = right,left
        test = f"the sum of {one} blocks to your right and {two} blocks to your left is equal to two"
    # Both colors are present once. Swap their positions, preserving global counts.
    clutter = {p:r.choice(("stone","cobblestone")) for p in cells}
    worlds = []
    for j in range(2):
        f = deepcopy(base)
        data = dict(clutter)
        data[yes], data[no] = (m,n) if j==0 else (n,m)
        for (d,c),mat in sorted(data.items()):
            f["blocks"].append([d*fwd[0]+c*side[0],0,d*fwd[2]+c*side[2],mat])
        w = World(f)
        for call in t["plans"][j]:
            assert w.step(call)
        assert w.stopped
        worlds.append(f)
    assert Counter(row[3] for row in worlds[0]["blocks"])==Counter(row[3] for row in worlds[1]["blocks"])
    positive, negative = r.choice([("When true","When false"), ("If yes","If no"),
                                  ("If the test succeeds","If the test fails"),("If it holds","If it does not")])
    prefix = r.choice(["Take a reading.","Survey the site.","From the initial scan,","Using the display,"])
    lead = f"{prefix} decide whether {test}. "
    goals = [lead+u+". "+v+". Restore the initial heading and inventory slot."
             for u,v in [(positive+", "+a,negative+", "+b),(negative+", "+b,positive+", "+a)]]
    return dict(site=group["site"],worlds=worlds,goals=goals,domain=group["domain"],
                category=("sides","row","difference","sum")[mode],jobs=jobs,plans=t["plans"])


def dataset():
    r = Random(104351)
    bg,bv,bt,bp = exclusions()
    train = load(TRAIN)
    seen = {h(norm(row["goal"])) for row in train}
    assert len(seen)==len(train) and not seen & bt
    candidates = [group for group in rows("dev") if group["stage"]]
    r.shuffle(candidates)
    result = []
    all_cells = [(d,c) for d in (3,4,5) for c in range(-2,3)]
    for group in candidates:
        if len(result)==240:
            break
        for _ in range(12):
            cells = r.sample(all_cells,r.randint(8,13))
            if len({d for d,_ in cells})<3 or len({c for _,c in cells})<5:
                continue
            trial = render(group,len(result),cells,r)
            if footprint(trial["worlds"][0]) in bp:
                continue
            if any(g in bg or v in bv for g,v in map(keys,trial["worlds"])):
                continue
            texts = {h(norm(x)) for x in trial["goals"]}
            if len(texts)!=2 or texts & (bt|seen):
                continue
            result.append(trial)
            seen.update(texts)
            break
    assert len(result)==240, len(result)
    return result


if __name__=="__main__":
    data = dataset()
    store(DEV,"".join(compact(row)+"\n" for row in data),"--check" in sys.argv)
    print("Dev quartets",Counter(x["category"] for x in data))
