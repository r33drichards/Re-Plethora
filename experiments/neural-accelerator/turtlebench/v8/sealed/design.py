"""Generate the matched-wording holdout once. Later checks are read-only."""
import argparse
from collections import Counter
from pathlib import Path

from ...v5.data import BENCH, identifiers, norm, read, reader
from ...v6.sealed.design import encode
from ...v7.sealed.design import digest, distinct, prior as earlier_exclusions
from ...world import World, compact
from .sites import pairs
from .verifier import predicate, satisfies

HERE = Path(__file__).resolve().parent
DATA = HERE / "benchmark.json"
MANIFEST = HERE / "manifest.json"
PREVIOUS = "7ab9357db2715064efe70b62ba0a3ec834f1a4341ff837ccccbb7fedd92d2a39"


def prior():
    """Exclude all earlier suites plus V4–V7 training and development data."""
    geo, vectors, texts = earlier_exclusions()
    previous = BENCH / "v7/sealed/benchmark.json"
    if digest(previous.read_bytes()) != PREVIOUS:
        raise ValueError("The V7 rule holdout changed")
    for row in read(previous)["cases"]:
        f = row["fixture"]
        g,v = identifiers(f)
        geo.add(g)
        vectors.add(v)
        texts.add(norm(f["goal"]))
    source = BENCH / "v7/data"
    for name,expected in read(source/"manifest.json")["files"].items():
        if digest((source/name).read_bytes()) != expected:
            raise ValueError(("V7 training data changed",name))
        for row in reader(source/name):
            g,v = identifiers(row["fixture"])
            geo.add(g)
            vectors.add(v)
            for c in row["choices"]:
                texts.update(norm(t) for t in [c["goal"],*c.get("rewrites",[])])
    return geo, vectors, texts


def render():
    geo, vectors, texts = prior()
    prompts, layouts, readings = set(), set(), set()
    cases = []
    markers = Counter()
    for i, (rule, group, family, twins) in enumerate(pairs(), 1):
        rooms, n = distinct(twins, geo, vectors)
        markers[n] += 1
        pair = f"match-{group}-{i:02}"
        for left,right in zip(rooms[0][1], rooms[1][1], strict=True):
            if left[0] != right[0] or left[2:] != right[2:] or left[1][0] == right[1][0]:
                raise ValueError(("Non-matched task",pair))
            key = norm(left[0])
            if not key or key in prompts or key in texts:
                raise ValueError(("Request collision", pair))
            prompts.add(key)
        for label, (fixture, goals, truth) in zip("ab", rooms, strict=True):
            site = pair+"-"+label
            g, v = identifiers(fixture)
            layouts.add(digest(compact(g).encode()))
            readings.add(digest(v))
            obs = World(fixture).observe()
            if predicate(rule, obs) != truth:
                raise ValueError(("Bad author label", site))
            endpoints = set()
            for slot, (goal, plan, yes, no) in enumerate(goals, 1):
                if plan[-1] != "stop" or len(plan) > fixture["budget"]:
                    raise ValueError(("Invalid plan", site, slot))
                w = World(fixture)
                for action in plan:
                    if not w.step(action):
                        raise ValueError((site, slot, action, w.errors))
                targets = w.state()
                if not satisfies(rule, group, [yes, no], obs, targets):
                    raise ValueError(("Witness failed independent contract", site, slot))
                endpoints.add(compact({k:v for k,v in targets.items() if k != "fuel"}))
                target = dict(state=targets, allowed=[[op, list(p)] for op,p in w.edits])
                cases.append(dict(id=site+f"-{slot}", pair=pair, slot=slot, site=site,
                                  rule=rule, truth=truth, alternatives=[yes, no],
                                  group=group, family=family, fixture=dict(fixture, goal=goal),
                                  target=target, plan=plan))
            if len(endpoints) != 4 or len(goals) != 4:
                raise ValueError(("Inconsistent goals", site))
    if len(cases) != 128 or len(layouts) != 16 or len(prompts) != 64:
        raise ValueError("Unexpected design")
    design = dict(sites=32, pairs=16, instructions=128, unique_prompts=len(prompts),
                  rules=dict(Counter(row["rule"] for row in cases)),
                  groups=dict(Counter(row["group"] for row in cases)),
                  reference_decisions=sum(len(r["plan"]) for r in cases),
                  floor_inlays_per_pair=dict(markers))
    benchmark = encode(dict(design=design, cases=cases))
    manifest = dict(sites=32, pairs=16, instructions=128, unique_prompts=len(prompts),
                    rules=len(design["rules"]), sha256=digest(benchmark),
                    prompt_hashes=sorted(digest(p.encode()) for p in prompts),
                    geometry_hashes=sorted(layouts), vector_hashes=sorted(readings))
    return benchmark, encode(manifest)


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
