"""The benchmark and manifest are write-once artifacts. --check only reads them."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from ...lab.blind.design import distinct
from ...v9.sealed.design import prior as inherited
from ...v5.data import BENCH, identifiers, norm, read
from ...v6.sealed.design import encode
from ...v7.sealed.design import digest
from ...world import World, compact
from .sites import plan, sites
from .verifier import predicate, satisfies

HERE = Path(__file__).resolve().parent
DATA, MANIFEST = HERE/"benchmark.json", HERE/"manifest.json"
PREVIOUS = {
    "sealed/benchmark.json":"6ecdf16ce75b29d079bd46064d7ce477a0773f8720d1dba3eecd4f7da9d080a4",
    "training.jsonl.gz":"7a9ea77123d75f6148d51a91d9b18d6b16ee5f4fff42927efb4a7ae48525b3ee",
    "development.jsonl.gz":"53c7d540604a0a97c974c61051a4a409bc6d324c38dab265750cabc06ab209dd",
}


def prior():
    """V4 through V9 published checks, training and development starts."""
    geo,vectors,texts = inherited()
    old = BENCH/"v9"
    for file,expected in PREVIOUS.items():
        if digest((old/file).read_bytes())!=expected:
            raise ValueError(("Earlier V9 input changed",file))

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


def render():
    geo, vectors, texts = prior()
    prompts, layouts, readings = set(),set(),set()
    cases = []
    previous = {panel(g) for g in geo}
    patches = set()
    for i,(rule,group,family,twins) in enumerate(sites(previous),1):
        pair = f"spatial-{i:02d}"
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
    manifest = dict(**meta,rules=len(design["rules"]),sha256=digest(data),
                    source_sha256={k:digest((HERE/k).read_bytes())
                                   for k in ("design.py","sites.py","verifier.py")},
                    v9_sha256=PREVIOUS,panel_hashes=sorted(patches),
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
