"""Seal once and verify without rewriting either archived file."""
import argparse
from collections import Counter
import gzip
from itertools import combinations, product
import json
from pathlib import Path

from ...v5.data import BENCH, identifiers, norm, read
from ...v6.sealed.design import encode
from ...v7.sealed.design import digest
from ...v8.sealed.design import prior as inherited
from ...world import World, compact
from .sites import plan, sites
from .verifier import predicate, satisfies

HERE = Path(__file__).resolve().parent
DATA, MANIFEST = HERE/"benchmark.json", HERE/"manifest.json"
OLD = "b20ee81dbe0268415233388032fac05ea3f58d55f4b4ce961ebd0b6cda8e2986"


def prior():
    geo, vectors, texts = inherited()
    old = BENCH / "v8/sealed/benchmark.json"
    if digest(old.read_bytes()) != OLD:
        raise ValueError("V8 seal mismatch")
    for row in read(old)["cases"]:
        f = row["fixture"]
        g,v = identifiers(f)
        geo.add(g)
        vectors.add(v)
        texts.add(norm(f["goal"]))
    directory = BENCH/"v8/data"
    for name, expected in read(directory/"manifest.json")["files"].items():
        path = directory/name
        if digest(path.read_bytes()) != expected:
            raise ValueError(("V8 corpus mismatch",name))
        with gzip.open(path) as src:
            if name == "general.json.gz":
                texts.update(map(norm,json.load(src)))
                continue
            for row in map(json.loads,src):
                for f in row["worlds"]:
                    g,v = identifiers(f)
                    geo.add(g)
                    vectors.add(v)
                texts.update(norm(c["goal"]) for c in row["choices"])
    return geo,vectors,texts


def distinct(twins, geo, vectors):
    """Keep floor details identical across a pair. Wood is outside the count palette."""
    free = [(x,-1,z) for x,z in product(range(-1,2),repeat=2) if x or z]
    for n in range(len(free)+1):
        for cells in combinations(free,n):
            extra = [[*p,"oak_planks"] for p in cells]
            rooms = [(dict(f,blocks=f["blocks"]+extra),goals,truth) for f,goals,truth in twins]
            values = [identifiers(f) for f,_,_ in rooms]
            if any(g in geo or v in vectors for g,v in values):
                continue
            if values[0][0] != values[1][0]:
                raise ValueError("Paired geometry changed")
            for g,v in values:
                geo.add(g)
                vectors.add(v)
            return rooms
    raise ValueError("No unused opening signature")


def render():
    geo, vectors, texts = prior()
    prompts, layouts, readings = set(),set(),set()
    cases = []
    for i,(rule,group,family,twins) in enumerate(sites(),1):
        pair = f"lab-{i:02d}"
        rooms = distinct(twins,geo,vectors)
        for goal,alternatives,novel in rooms[0][1]:
            key = norm(goal)
            if not key or key in texts or key in prompts:
                raise ValueError(("Prompt collision",pair,goal))
            prompts.add(key)
        for side,(f,goals,truth) in zip("ab",rooms,strict=True):
            site = pair+"-"+side
            g,v = identifiers(f)
            layouts.add(digest(compact(g).encode()))
            readings.add(digest(v))
            obs = World(f).observe()
            if predicate(rule,obs) != truth:
                raise ValueError(("Mislabeled condition",site))
            endpoints = set()
            for slot,(goal,alternatives,novel) in enumerate(goals,1):
                job,other = alternatives if truth else reversed(alternatives)
                actions = plan(job)
                if len(actions)>f["budget"] or actions[-1]!="stop" or actions[0]==plan(other)[0]:
                    raise ValueError(("Invalid teacher",site,slot))
                w = World(f)
                for command in actions:
                    if not w.step(command):
                        raise ValueError(("Failed teacher",site,slot,command))
                end = w.state()
                if not satisfies(rule,group,alternatives,obs,end):
                    raise ValueError(("Invalid target",site,slot))
                endpoints.add(compact({k:v for k,v in end.items() if k!="fuel"}))
                target = dict(state=end,allowed=[[op,list(p)] for op,p in w.edits])
                cases.append(dict(id=site+f"-{slot}",pair=pair,slot=slot,site=site,
                                  family=family,group=group,rule=rule,truth=truth,
                                  job=job,other=other,alternatives=alternatives,novel=novel,
                                  fixture=dict(f,goal=goal),target=target,plan=actions))
            if len(endpoints)!=4:
                raise ValueError(("Ambiguous endpoints",site))
    if len(cases)!=96 or len(layouts)!=12 or len(prompts)!=48:
        raise ValueError("Unexpected size")
    meta = dict(sites=24,pairs=12,instructions=96,unique_prompts=48)
    design = dict(**meta,groups=dict(Counter(c["group"] for c in cases)),
                  rules=dict(Counter(c["rule"] for c in cases)),
                  novel=sum(c["novel"] for c in cases),
                  reference_decisions=sum(len(c["plan"]) for c in cases))
    data = encode(dict(design=design,cases=cases))
    manifest = dict(**meta,rules=len(design["rules"]),sha256=digest(data),
                    prompt_hashes=sorted(digest(p.encode()) for p in prompts),
                    geometry_hashes=sorted(layouts),vector_hashes=sorted(readings))
    return data, encode(manifest)


def seal(data, manifest, directory=HERE):
    files = [directory / DATA.name, directory / MANIFEST.name]
    if any(p.exists() for p in files):
        raise FileExistsError("Already sealed")
    for p, blob in zip(files, [data, manifest]):
        with p.open("xb") as destination:
            destination.write(blob)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seal", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data, manifest = render()
    if args.seal:
        seal(data, manifest)
    if DATA.read_bytes() != data or MANIFEST.read_bytes() != manifest:
        raise ValueError("Mismatch against seal")
    print(len(data), digest(data))


if __name__ == "__main__":
    main()
