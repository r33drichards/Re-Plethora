"""Generate the rule holdout once. All subsequent checks are read-only."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path

from ...v5.data import BENCH, identifiers, norm, read
from ...v6.sealed.design import prior as earlier_exclusions, encode
from ...world import World, compact
from .sites import pairs
from .verifier import predicate, satisfies

HERE = Path(__file__).resolve().parent
DATA = HERE / "benchmark.json"
MANIFEST = HERE / "manifest.json"
PREVIOUS = "c805ee763896145bf2e322fa3a602e1d49d88f44dc708e183b4a299dd896ff5b"


def digest(blob):
    return sha256(blob).hexdigest()


def prior():
    geo, vectors, texts, _ = earlier_exclusions()
    previous = BENCH / "v6/sealed/benchmark.json"
    if digest(previous.read_bytes()) != PREVIOUS:
        raise ValueError("The V6 holdout changed")
    for row in read(previous)["cases"]:
        fixture = row["fixture"]
        g, v = identifiers(fixture)
        geo.add(g)
        vectors.add(v)
        texts.add(norm(fixture["goal"]))
    with gzip.open(BENCH / "v6/episodes.jsonl.gz") as stream:
        for line in stream:
            episode = json.loads(line)
            texts.update(norm(g) for g in episode["base"] + episode["rewrites"])
    texts.update(norm(g) for g in read(BENCH / "v6/training.json")["training"]["retention_probes"].values())
    return geo, vectors, texts


def distinct(twins, geo, vectors):
    """Choose neutral, shared inlays only to exclude earlier training starts.

    Within a pair, initial V4 features may intentionally alias. The raw observable
    state must change on exactly one attribute while the geometry stays fixed.
    """
    used = {tuple(b[:3]) for b in twins[0][0]["blocks"]}
    free = [(x, -1, z) for x, z in product((-1, 0, 1), repeat=2)
            if (x, -1, z) not in used and (x, 0, z) not in used]
    for n in range(len(free)+1):
        for subset in combinations(free, n):
            inlays = [[*p, "emerald_block"] for p in subset]
            rooms = [(dict(f, blocks=f["blocks"]+inlays), goals, truth)
                     for f, goals, truth in twins]
            signatures = [identifiers(room[0]) for room in rooms]
            if any(g in geo or v in vectors for g, v in signatures):
                continue
            a, b = [room[0] for room in rooms]
            if (signatures[0][0] != signatures[1][0] or
                    sum(x != y for k in ("blocks","items") for x,y in zip(a[k], b[k], strict=True)) != 1):
                raise ValueError("Twins must change exactly one observable attribute")
            for g, v in signatures:
                geo.add(g)
                vectors.add(v)
            return rooms, n
    raise ValueError("No new start geometry and sensor vector for this pair")


def render():
    geo, vectors, texts = prior()
    prompts, layouts, readings = set(), set(), set()
    cases = []
    markers = Counter()
    for i, (rule, group, family, twins) in enumerate(pairs(), 1):
        rooms, n = distinct(twins, geo, vectors)
        markers[n] += 1
        pair = f"if-{group}-{i:02}"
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
                key = norm(goal)
                if not key or key in prompts or key in texts:
                    raise ValueError(("Request collision", site, goal))
                prompts.add(key)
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
    if len(cases) != 160 or len(layouts) != 20:
        raise ValueError("Unexpected design")
    design = dict(sites=40, pairs=20, instructions=160,
                  rules=dict(Counter(row["rule"] for row in cases)),
                  groups=dict(Counter(row["group"] for row in cases)),
                  reference_decisions=sum(len(r["plan"]) for r in cases),
                  floor_inlays_per_pair=dict(markers))
    benchmark = encode(dict(design=design, cases=cases))
    manifest = dict(sites=40, pairs=20, instructions=160, rules=len(design["rules"]),
                    sha256=digest(benchmark),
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
