"""The benchmark and manifest are write-once artifacts. --check only reads them."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from ...lab.blind.design import distinct
from ...v10.sealed.design import prior as inherited
from ...v5.data import BENCH, identifiers, norm, read
from ...v6.sealed.design import encode
from ...v7.sealed.design import digest
from ...world import World, compact
from .sites import plan, sites, RULES, FORMS
from .verifier import predicate, satisfies

HERE = Path(__file__).resolve().parent
DATA, MANIFEST = HERE/"benchmark.json", HERE/"manifest.json"
PREVIOUS = {
    "sealed/benchmark.json":"51abb661ac54d154990a12240ed1ae7ce66340617729a8af62909e51e566df3b",
    "training.jsonl.gz":"6e0a6fb2399b371e5330067c4c6fde1fca59174e9b623cf1ca9fe96ecb566c12",
    "development.jsonl.gz":"84c0cd0ae4e8ad653a75399476709945646a6cf7c6133acea5811a12dcc60d31",
}


def prior():
    """V4 through V10 published checks, training and development starts."""
    geo,vectors,texts = inherited()
    old = BENCH/"v10"
    for file,expected in PREVIOUS.items():
        if digest((old/file).read_bytes())!=expected:
            raise ValueError(("Earlier V10 input changed",file))

    def include(f):
        g,v = identifiers(f)
        geo.add(g)
        vectors.add(v)

    for row in read(old/"sealed/benchmark.json")["cases"]:
        include(row["fixture"])
        texts.add(norm(row["fixture"]["goal"]))
    with gzip.open(old/"training.jsonl.gz") as src:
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
        raise ValueError("Grammar fragments are not distinct")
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
        pair = f"grammar-{i:02d}"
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
                job,other = alts if truth else reversed(alts)
                actions = plan(job)
                if len(actions)>f["budget"] or actions[-1]!="stop" or actions[0]==plan(other)[0]:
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
            if len(set(endpoints.values()))!=2:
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
                    v10_sha256=PREVIOUS,panel_hashes=sorted(patches),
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
