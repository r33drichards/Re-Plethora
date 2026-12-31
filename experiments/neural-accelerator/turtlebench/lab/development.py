"""Fixed, matched development screen. Written separately from the tagger generator."""
import gzip
import json
from copy import deepcopy
from random import Random
from .motor import HERE
from ..world import World, compact, HEADINGS, DIRECTIONS
from ..v7.data import keys
from ..v8.corpus import rows, norm, h, banned, digest
from ..v8.spatial import JOBS, KEYS, scene

BLIND="7b337d27e418fc69fec0d6228f1853c715a32f0652db8785c88007cd32f80497"


def exclusions():
    data=banned()
    path=HERE/"blind/manifest.json"
    assert digest(path)==BLIND
    manifest=json.loads(path.read_text())
    data["blind"]=tuple(set(manifest[k+"_hashes"]) for k in ("geometry","vector","prompt"))
    return [set.union(*(a[i] for a in data.values())) for i in range(3)]


def clause(job):
    op,d=JOBS[job].split()
    name={"dig":"mine the ore","move":"move one block"}.get(op,"place one "+op+" block")
    direction=dict(front="ahead",left="to your left",right="on your right",above="above you",
                   below="underneath you",back="directly behind you")[d]
    return name+" "+direction


def operand(idx):
    key=KEYS[idx]
    if key in ("first","second"):return "the size of your "+key+" stack"
    if key.isdigit():return key
    name,side=key.split(".")
    scope=dict(left=" to the left",right=" to the right",center=" in the middle column",
               west_edge=" in the leftmost column", east_edge=" in the rightmost column",
               near=" in the closest row",far=" in the farthest row",total="")
    return "the number of "+name.removesuffix("_block")+" blocks"+scope[side]


def shifted(r,group,task,math):
    left,right,rel=group["query"]
    a,b=operand(left),operand(right)
    if math:
        if r.random()<.5:a,b=a+" minus "+b,"zero"
        else:a,b="the difference between "+a+" and "+b,"0"
    test=a+(" is larger than "," is smaller than "," equals ")[rel]+b
    yes,no=[clause(x) for x in task["options"][::1-2*task["inverted"]]]
    if group["domain"]=="farm":
        yes,no=[s.replace("mine the ore","harvest the wheat") for s in (yes,no)]
    return r.choice([f"Survey the area. If {test}, {yes}. Otherwise, {no}.",
                     f"Check this claim before moving. {test}. If false, {no}. If true, {yes}.",
                     f"Using what you see, {yes} when {test}. Else, {no}.",
                     f"Start by checking whether {test}. For yes, {yes}. For no, {no}."])+(
                     " Return to the original heading and inventory slot, then stop.")


def sparse(f,options):
    if not all(job//6==0 for job in options):return
    h0=HEADINGS.index(f["facing"])
    pts=[DIRECTIONS[(i+h0)%4] for i in range(4)]+[(0,1,0),(0,-1,0)]
    keep={pts[j%6] for j in options}
    f["blocks"]=[b for b in f["blocks"] if tuple(b[:3]) in keep or tuple(b[:3]) not in pts]


def cases():
    r=Random(25093)
    deny=exclusions()
    used=set()
    src=[g for g in rows("dev") if g["stage"]]
    r.shuffle(src)
    result=[]
    for i,group in enumerate(src):
        for variant in (["familiar"] if i%2==0 else ["paraphrase","arithmetic"]):
            task=group["choices"][i%4]
            goal=task["goal"] if variant=="familiar" else shifted(r,group,task,variant=="arithmetic")
            worlds=deepcopy(group["worlds"])
            for f in worlds:
                if variant!="familiar":sparse(f,task["options"])
            sig=[keys(f) for f in worlds]
            if h(norm(goal)) in deny[2] or h(norm(goal)) in used:continue
            if any(g in deny[0] or v in deny[1] for g,v in sig):continue
            used.add(h(norm(goal)))
            targets=[]
            for ix,f in enumerate(worlds):
                w=World(f)
                a,b,rel=group["query"]
                _,q=scene(w.observe())
                assert bool((q[a]>q[b],q[a]<q[b],q[a]==q[b])[rel])==(ix==0)
                for cmd in task["plans"][ix]:assert w.step(cmd)
                assert w.stopped
                targets.append(task["options"][ix^task["inverted"]])
            assert targets[0]!=targets[1]
            result.append(dict(goal=goal,worlds=worlds,plans=task["plans"],jobs=targets,site=group["site"],
                               variant=variant,domain=group["domain"]))
    return result


def validate(training,dev):
    deny=exclusions()
    texts={h(norm(t["goal"])) for t in training}
    checked={h(norm(t["goal"])) for t in dev}
    assert not texts & (deny[2]|checked)
    assert not checked & deny[2]
    for part in ("train","dev"):
        for group in rows(part):
            for f in group["worlds"]:
                g,v=keys(f)
                assert g not in deny[0] and v not in deny[1]
            for c in group["choices"]:assert h(norm(c["goal"])) not in deny[2]
    return dict(training=len(texts),screen=len(checked),seal=BLIND)


if __name__=="__main__":
    data=cases()
    train=[json.loads(x) for x in gzip.open(HERE/"expressions.jsonl.gz","rt")]
    print(validate(train,data))
    dest=HERE/"screen.jsonl.gz"
    blob=gzip.compress(("\n".join(map(compact,data))+"\n").encode(),mtime=0)
    if not dest.exists():dest.write_bytes(blob)
    assert dest.read_bytes()==blob
    from collections import Counter
    print(Counter(d["variant"] for d in data))
