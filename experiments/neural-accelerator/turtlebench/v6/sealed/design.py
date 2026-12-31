"""Create once with --seal. A subsequent --check only reads and compares bytes."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path

from ...mc_harbor.v4 import suites
from ...v5.data import BENCH, FROZEN, HOLDOUT, ORIGINAL, identifiers, norm, read, reader
from ...world import ACTIONS, World
from .sites import sites


HERE = Path(__file__).resolve().parent
DATA = HERE / "benchmark.json"
MANIFEST = HERE / "manifest.json"


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def prior():
    """Read only for exclusion. No labels, plans or model scores are used."""
    geo, vectors, texts = set(), set(), set()
    stats = {}

    def include(f, goals):
        g, v = identifiers(f)
        geo.add(g)
        vectors.add(v)
        texts.update(map(norm, goals))

    for row in reader(ORIGINAL):
        include(row["fixture"], row["goals"])
    for name in ("train", "validation"):
        for row in reader(BENCH / "v5/data" / (name + ".jsonl")):
            include(row["fixture"], [c["goal"] for c in row["choices"]])
    for rows, _ in suites().values():
        for row in rows:
            f = row["fixture"]
            include(f, [f["goal"]])
    if sha256(HOLDOUT.read_bytes()).hexdigest() != FROZEN:
        raise ValueError("Prior contrast suite has changed")
    for row in read(HOLDOUT)["cases"]:
        f = row["fixture"]
        include(f, [f["goal"]])
    # Include archived live initial features to cover differences in sensor replay.
    for folder in ("v5/results/post799/contrast", "v5/results/post799/original"):
        for row in read(BENCH / folder / "combined.json")["cases"]:
            v = bytes(row["trace"][0]["features"])
            if len(v) != 197:
                raise ValueError("Bad legacy features")
            vectors.add(v)
    stats.update(geometries=len(geo), vectors=len(vectors), normalized_prompts=len(texts))
    return geo, vectors, texts, stats


def distinct(f, geometries, vectors):
    """If necessary add a visible inlaid floor marker, shared by all four requests."""
    used = {tuple(b[:3]) for b in f["blocks"]}
    free = [(x, -1, z) for x, z in product((-1, 0, 1), repeat=2)
            if (x, -1, z) not in used and (x, 0, z) not in used]
    for n in range(len(free) + 1):
        for subset in combinations(free, n):
            blocks = f["blocks"] + [[*p, "emerald_block"] for p in subset]
            test = dict(f, blocks=blocks)
            g, v = identifiers(test)
            if g not in geometries and v not in vectors:
                geometries.add(g)
                vectors.add(v)
                return test, n
    raise ValueError("No novel geometry and initial sensor vector")


def render():
    geo, vectors, excluded, stats = prior()
    prompts, actions, cases = set(), set(), []
    markers = Counter()
    for index, (group, family, fixture, choices) in enumerate(sites(), 1):
        site = f"sealed-{group}-{index:02}"
        f, n = distinct(fixture, geo, vectors)
        markers[n] += 1
        states = set()
        for i, (goal, plan) in enumerate(choices, 1):
            key = norm(goal)
            if not key or key in excluded or key in prompts:
                raise ValueError(f"Instruction collision at {site}-{i}")
            prompts.add(key)
            actions.update(plan)
            if len(plan) > f["budget"] or plan[-1] != "stop":
                raise ValueError("Bad plan")
            world = World(f)
            for a in plan:
                if not world.step(a):
                    raise ValueError((site, i, a, world.errors))
            target = dict(state=world.state(), allowed=[[a, list(p)] for a, p in world.edits])
            state = dict(target["state"])
            state.pop("fuel")
            states.add(encode(state))
            cases.append(dict(id=f"{site}-{i}", site=site, group=group, family=family,
                              fixture=dict(f, goal=goal), target=target, plan=plan))
        if len(choices) != 4 or len(states) != 4:
            raise ValueError(f"Invalid contrast set at {site}")
    if len(cases) != 120 or actions != set(ACTIONS):
        raise ValueError("Suite must exercise every primitive and contain 120 tasks")
    summary = dict(sites=sum(markers.values()), instructions=len(cases),
                   groups=dict(Counter(c["group"] for c in cases)),
                   reference_decisions=sum(len(c["plan"]) for c in cases),
                   emerald_floor_tiles_added=dict(markers), excluded=stats)
    data = encode(dict(cases=cases, design=summary))
    seal = dict(sha256=sha256(data).hexdigest(), sites=summary["sites"], instructions=len(cases),
                prompt_hashes=sorted(sha256(p.encode()).hexdigest() for p in prompts))
    return data, encode(seal)


def seal(data, manifest, directory=HERE):
    paths = [directory / DATA.name, directory / MANIFEST.name]
    if any(path.exists() for path in paths):
        raise FileExistsError("Already sealed. Use --check or create another benchmark.")
    for path, payload in zip(paths, (data, manifest)):
        with path.open("xb") as stream:
            stream.write(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--seal", action="store_true")
    modes.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data, manifest = render()
    if args.seal:
        seal(data, manifest)
    if DATA.read_bytes() != data or MANIFEST.read_bytes() != manifest:
        raise ValueError("Benchmark or seal no longer matches deterministic regeneration")
    print(sha256(data).hexdigest(), json.loads(data)["design"])


if __name__ == "__main__":
    main()
