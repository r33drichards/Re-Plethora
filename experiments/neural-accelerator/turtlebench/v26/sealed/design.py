"""The benchmark and manifest are write-once artifacts. --check only reads them."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from ...lab.blind.design import distinct
from ...v17.sealed.design import prior as inherited
from ...v5.data import BENCH, identifiers, norm, read
from ...v6.sealed.design import encode
from ...v7.sealed.design import digest
from ...world import World, compact
from .sites import plan, sites, RULES, FORMS
from .verifier import predicate, satisfies

HERE = Path(__file__).resolve().parent
DATA, MANIFEST = HERE/"benchmark.json", HERE/"manifest.json"
PREVIOUS = {
    "sealed/benchmark.json":"1b2a22412108e25ddad72df0fbb96ebe8b3428cff7730a02b29a59d8759ea1ca",
    "training-1.jsonl.gz":"5d859351391f6c3e28d28ffc5e5956b6de2fe56c23409fef48060bcce39365fd",
    "training-2.jsonl.gz":"a27dbc566031f6249d9b47b9400ba707ead12be9c6981829b5d09b29781a492f",
    "training-3.jsonl.gz":"ad6143e32ecb89f49d70e7ccfe2d38e21aff287b96bb0dcdcc5ed85d849bf9a4",
    "training-4.jsonl.gz":"f22c2027b7cca8e08bf5f983f9be502826f5df0e25a293a5dd9372c137d7a905",
    "development.jsonl.gz":"0fb6ad1f122a0d54c740521a3e37d5d39178905e0509b3a04e9e84b35a0d4392",
    "sealed/design.py":"8b57f366944fd11bfd5faae256daf43605ba94c538c0da87a51219a0ee5e5ce9",
    "sealed/sites.py":"b31d7d687a8df5a54f68c02e54b4ce1c33f283fa7d57038473eaa403f1fe7f56",
    "sealed/verifier.py":"674c6dcd0cf76e9c0adc3f9d75740fdb82db0b81c3acc4c71f6c4bf8fbc9b312",
    "../v9/sealed/sites.py":"6dc5098cb11dca343e883519f3495120ddf9d4ec2960e62bff97316a945ce83e",
}


def prior():
    """V4 through V17 published checks, training and development starts."""
    geo,vectors,texts = inherited()
    old = BENCH/"v17"
    for file,expected in PREVIOUS.items():
        if digest((old/file).read_bytes())!=expected:
            raise ValueError(("Earlier V17 input changed",file))

    def include(f):
        g,v = identifiers(f)
        geo.add(g)
        vectors.add(v)

    for row in read(old/"sealed/benchmark.json")["cases"]:
        include(row["fixture"])
        texts.add(norm(row["fixture"]["goal"]))
    for file in sorted(old.glob("training-*.jsonl.gz")):
        with gzip.open(file) as src:
            texts.update(norm(row["goal"]) for row in map(json.loads,src))
    with gzip.open(old/"development.jsonl.gz") as src:
        for row in map(json.loads,src):
            texts.update(map(norm,row["goals"]))
            for f in row["worlds"]:
                include(f)
    return geo,vectors,texts


def panel(geometry):
    """Ignore all task hardware and floor inlays in this extra exclusion check."""
    return frozenset((d,c) for c,y,d,air in geometry[0]
                     if y==0 and 3<=d<=5 and -2<=c<=2 and not air)


def patch_hash(geometry):
    return digest(compact(sorted(panel(geometry))).encode())


def fragments():
    """Exclude answer cues independent of action wording and surrounding punctuation."""
    conditions = {norm(text) for rows in RULES.values() for _,text,_,_ in rows}
    cues = {norm(frame.format(a="",A="")) for _,yes,no in FORMS for frame in (yes,no)}
    if len(conditions)!=32 or len(cues)!=16:
        raise ValueError("Math fragments are not distinct")
    return conditions,cues


def disjoint(texts):
    conditions,cues = fragments()
    merged = "|".join(texts)
    for fragment in conditions | cues:
        if fragment in merged:
            raise ValueError("Previously used condition or action cue")


def render():
    geo, vectors, texts = prior()
    disjoint(texts)
    prompts, layouts, readings = set(),set(),set()
    cases = []
    previous = {panel(g) for g in geo}
    patches = set()
    for i,(rule,group,family,twins) in enumerate(sites(previous),1):
        pair = f"math-{i:02d}"
        rooms = distinct(twins,geo,vectors)
        for goal,*_ in rooms[0][1]:
            key = norm(goal)
            if not key or key in texts or key in prompts:
                raise ValueError(("Prompt collision",pair))
            prompts.add(key)
        for side,(f,goals,truth) in zip("ab",rooms,strict=True):
            site = pair+"-"+side
            g,v = identifiers(f)
            layouts.add(digest(compact(g).encode()))
            readings.add(digest(v))
            if panel(g) in previous:
                raise ValueError("Panel footprint reused")
            patches.add(patch_hash(g))
            obs = World(f).observe()
            if predicate(rule,obs)!=truth:
                raise ValueError(("Mislabeled condition",site))
            endpoints = {}
            for slot,(goal,alts,assignment,order,binding) in enumerate(goals,1):
                if truth is None:
                    job = other = -1
                    actions = ["stop"]
                else:
                    job,other = alts if truth else reversed(alts)
                    actions = plan(job)
                if len(actions)>f["budget"] or actions[-1]!="stop" or plan(alts[0])[0]==plan(alts[1])[0]:
                    raise ValueError(("Invalid teacher",site,slot))
                w = World(f)
                for command in actions:
                    if not w.step(command):
                        raise ValueError(("Failed teacher",site,slot,command))
                end = w.state()
                if not satisfies(rule,group,alts,obs,end):
                    raise ValueError(("Invalid target",site,slot))
                result = compact({k:v for k,v in end.items() if k!="fuel"})
                if endpoints.setdefault(assignment,result)!=result:
                    raise ValueError(("Order changed meaning",site,slot))
                target = dict(state=end,allowed=[[op,list(p)] for op,p in w.edits])
                cases.append(dict(id=site+f"-{slot}",pair=pair,slot=slot,site=site,
                                  family=family,group=group,rule=rule,truth=truth,
                                  job=job,other=other,alternatives=alts,novel=True,
                                  assignment=assignment,order=order,binding=binding,
                                  fixture=dict(f,goal=goal),target=target,plan=actions))
            if len(set(endpoints.values()))!=(1 if truth is None else 2):
                raise ValueError(("Compatible assignments",site))
    if len(cases)!=256 or len(layouts)!=32 or len(prompts)!=128 or len(patches)!=32:
        raise ValueError("Unexpected size")
    meta = dict(sites=64,pairs=32,instructions=256,unique_prompts=128,assignments=64)
    design = dict(**meta,groups=dict(Counter(c["group"] for c in cases)),
                  rules=dict(Counter(c["rule"] for c in cases)),
                  bindings=dict(Counter(c["binding"] for c in cases)),
                  families=dict(Counter(c["family"] for c in cases)),
                  reference_decisions=sum(len(c["plan"]) for c in cases))
    data = encode(dict(design=design,cases=cases))
    conditions,cues = fragments()
    manifest = dict(**meta,rules=len(design["rules"]),sha256=digest(data),
                    source_sha256={k:digest((HERE/k).read_bytes())
                                   for k in ("design.py","sites.py","verifier.py")},
                    v17_sha256=PREVIOUS,panel_hashes=sorted(patches),
                    condition_hashes=sorted(digest(s.encode()) for s in conditions),
                    cue_hashes=sorted(digest(s.encode()) for s in cues),
                    prompt_hashes=sorted(digest(p.encode()) for p in prompts),
                    geometry_hashes=sorted(layouts),vector_hashes=sorted(readings))
    return data, encode(manifest)


def seal(data, manifest, directory=HERE):
    paths = [directory/DATA.name,directory/MANIFEST.name]
    if any(p.exists() for p in paths):
        raise FileExistsError("Already sealed")
    for path,blob in zip(paths,[data,manifest],strict=True):
        with path.open("xb") as dst:
            dst.write(blob)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seal",action="store_true")
    mode.add_argument("--check",action="store_true")
    args = parser.parse_args()
    data, manifest = render()
    if args.seal:
        seal(data,manifest)
    if DATA.read_bytes()!=data or MANIFEST.read_bytes()!=manifest:
        raise ValueError("Mismatch against seal")
    print("Benchmark",len(data),digest(data))
    print("Manifest",len(manifest),digest(manifest))


if __name__=="__main__":
    main()
