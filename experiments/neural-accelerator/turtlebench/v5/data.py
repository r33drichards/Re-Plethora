"""Build new demonstrations. Benchmark access is confined to the exclusion pass."""

import argparse
import json
import re
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from ..beacon.train import Practice
from ..generalization.audit import bits, geometry
from ..mc_harbor.v4 import BENCH, digest, read
from ..world import World, compact

HERE = Path(__file__).resolve().parent
SEED = 5301
ORIGINAL = BENCH / "training_data/v4.jsonl"
HOLDOUT = BENCH / "contrast/benchmark.json"
FROZEN = "97a5677e6ad6467e810eeff7a090542bc83f794154343595d52344b8902f7557"


def norm(text):
    return re.sub("[^a-z0-9]", "", text.lower())


def index(text, n):
    return int(sha256(f"{SEED}|{text}".encode()).hexdigest()[:12], 16) % n


def reader(file):
    with file.open() as stream:
        for line in stream:
            yield json.loads(line)


def identifiers(f):
    return geometry(f), bits(World(f).observe())


def signatures(fixtures):
    fixtures = list(fixtures)
    geo, vec = zip(*(identifiers(f) for f in fixtures))
    return set(geo), set(vec)


def exclusions():
    # Only compare fingerprints. Never use eval plans, terminal states or outcomes.
    from ..mc_harbor.v4 import suites
    assert digest(HOLDOUT) == FROZEN
    challenge = [c["fixture"] for c in read(HOLDOUT)["cases"]]
    original = [c["fixture"] for rows, _ in suites().values() for c in rows]
    replay = list(reader(ORIGINAL))
    legacy = signatures(r["fixture"] for r in replay)
    legacy_text = {norm(g) for r in replay for g in r["goals"]}
    geo, vec = signatures(challenge)
    protected = {norm(f["goal"]) for f in challenge}
    assert len(protected) == 480 and len(vec) == 120
    assert not (protected & legacy_text or geo & legacy[0] or vec & legacy[1])
    blocked = signatures(challenge + original)
    prompts = protected | legacy_text | {norm(f["goal"]) for f in original}
    return blocked, prompts, legacy


def simulator(fixture, family):
    return (Practice if family in ("beacon-build", "partial-platform") else World)(fixture)


def endpoint(f, family, plan):
    w = simulator(f, family)
    assert plan and plan[-1] == "stop" and len(plan) <= 64
    for action in plan:
        assert w.step(action), (action, w.errors, plan, f)
    state = w.state()
    state.pop("fuel")
    return compact(state)


def make():
    from . import construction, extraction, harvest, operations
    blocked, old_text, legacy = exclusions()
    counts, groups = Counter(), []
    used = set()
    for module in (construction, extraction, harvest, operations):
        domain = module.__name__.split(".")[-1]
        for i, (f, choices) in enumerate(module.groups(SEED)):
            f = json.loads(compact(f))
            assert "goal" not in f
            f["budget"] = 64
            geo, vec = identifiers(f)
            if geo in blocked[0] or vec in blocked[1]:
                counts["eval_collision"] += 1
                continue
            if compact(f) in used:
                counts["duplicate_hardware"] += 1
                continue
            used.add(compact(f))
            rows, states, requests = [], set(), set()
            name = f"{domain}-{i:04}"
            for family, goal, plan in choices:
                goal = " ".join(goal.split())
                text = norm(goal)
                if text in old_text or text in requests:
                    counts["excluded_prompt"] += 1
                    continue
                end = endpoint(f, family, plan)
                if end in states:
                    counts["duplicate_outcome"] += 1
                    continue
                requests.add(text)
                states.add(end)
                rows.append(dict(family=family, goal=goal, plan=plan))
            if len(rows) < 4 or len({r["plan"][0] for r in rows}) < 2:
                counts["insufficient_contrast"] += 1
                continue
            groups.append((geo, vec, dict(site=name, domain=domain, fixture=f, choices=rows)))

    # Separate groups by starting feature vector. Also exclude geometries used
    # for development from training, even if inventory or direction differs.
    # Stratify by domain while keeping all groups with the same start vector
    # together. Do not let one highly repeated start dominate validation.
    by_domain = defaultdict(Counter)
    for g, v, row in groups:
        if v not in legacy[1] and g not in legacy[0]:
            by_domain[row["domain"]][v] += 1
    dev = set()
    for domain, weights in sorted(by_domain.items()):
        limit = max(1, sum(weights.values()) // 6)
        used_count = sum(n for v, n in weights.items() if v in dev)
        for v in sorted(weights, key=lambda v: index(v.hex(), 2**40)):
            if v not in dev and used_count + weights[v] <= limit:
                dev.add(v)
                used_count += weights[v]
    dev_geo = {g for g, v, _ in groups if v in dev}
    partitions = dict(train=[], validation=[])
    for g, v, row in groups:
        if v in dev:
            if g in legacy[0]:
                counts["validation_replay_geometry"] += 1
                continue
            partitions["validation"].append(row)
        elif g in dev_geo:
            counts["validation_geometry"] += 1
        else:
            # Reserve a deterministic slice of wording for joint novelty tests.
            options = [c for c in row["choices"] if index(norm(c["goal"]), 7) != 0]
            if len(options) >= 4 and len({c["plan"][0] for c in options}) >= 2:
                partitions["train"].append(dict(row, choices=options))
            else:
                counts["insufficient_after_text_split"] += 1
    stats = {}
    prior = set()
    for part, rows in partitions.items():
        goals = [c for row in rows for c in row["choices"]]
        words = {norm(c["goal"]) for c in goals}
        geo, vec = signatures(row["fixture"] for row in rows)
        assert not (words & old_text or geo & blocked[0] or vec & blocked[1])
        if part == "train":
            first = geo, vec
            prior = words
        else:
            assert not (geo & first[0] or vec & first[1] or geo & legacy[0] or vec & legacy[1])
        stats[part] = dict(
            sites=len(rows), geometries=len(geo), start_vectors=len(vec),
            demonstrations=len(goals), decisions=sum(len(c["plan"]) for c in goals),
            distinct_instructions=len(words), families=dict(Counter(c["family"] for c in goals)),
            unique_paths=len({tuple(c["plan"]) for c in goals}), domains=dict(Counter(row["domain"] for row in rows)),
            first_choices=dict(Counter(str(len({c["plan"][0] for c in row["choices"]})) for row in rows)),
            first_actions=dict(Counter(c["plan"][0] for c in goals)),
            zero_call_goals=sum(len(c["plan"]) == 1 for c in goals),
        )
        if part == "validation":
            stats[part].update(unseen_text=sum(norm(c["goal"]) not in prior for c in goals))
    return partitions, dict(
        seed=SEED, frozen480_sha256=FROZEN, excluded=dict(counts), replay_sha256=digest(ORIGINAL),
        benchmark_overlap=dict(added_instructions=0, added_geometries=0, added_start_vectors=0,
                               v4_vs_contrast_instructions=0, v4_vs_contrast_geometries=0, v4_vs_contrast_start_vectors=0),
        splits=stats,
    )


def build(check):
    assert __debug__
    parts, manifest = make()
    folder = HERE / "data"
    folder.mkdir(exist_ok=True)
    hashes = {}
    for part, rows in parts.items():
        text = "".join(compact(r)+"\n" for r in rows)
        path = folder / (part + ".jsonl")
        if check:
            assert path.read_text() == text
        else:
            path.write_text(text)
        hashes[path.name] = digest(path)
        print(part, {k:v for k,v in manifest["splits"][part].items() if k not in ("families", "first_actions")})
    report = json.dumps(dict(manifest, sha256=hashes), indent=2, sort_keys=True)+"\n"
    if check:
        assert (folder/"manifest.json").read_text() == report
    else:
        (folder/"manifest.json").write_text(report)
    print(manifest["excluded"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    build(parser.parse_args().check)
