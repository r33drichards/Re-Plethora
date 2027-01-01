"""Freeze four distinct objectives on each site before any checkpoint is evaluated."""

import argparse
import itertools
import json
import re
from collections import Counter
from pathlib import Path

from ..beacon.train import Practice
from ..generalization.full.jobs import PROFILES, verify_weights
from ..mc_harbor.v4 import BENCH, digest, read
from ..unified import features
from ..world import ACTIONS, DIRECTIONS, HEADINGS, World, compact
from . import building, green, industry, routes

HERE = Path(__file__).resolve().parent
GROUPS = (building, green, industry, routes)


def norm(g):
    return re.sub("[^a-z0-9]", "", g.lower())


def bits(f):
    return bytes(map(int, features(World(f).observe())))


def prior():
    rows = [json.loads(line) for line in (BENCH / "training_data/v4.jsonl").read_text().splitlines()]
    original = read(BENCH / "mc_harbor/results/v4/combined.json")
    archive = [*original["cases"], original["control"]]
    design = read(BENCH / "generalization/results/design.json")
    prompts = {norm(t) for r in rows for t in r["goals"]}
    prompts.update(norm(r["fixture"]["goal"]) for r in archive)
    prompts.update(norm(t) for v in design["wordings"].values() for g in v.values() for t in g)
    old = {bits(r["fixture"]) for r in rows}
    old.update(bytes(r["trace"][0]["features"]) for r in archive)
    old.update(bits(r["fixture"]) for g in design["layouts"].values() for r in g)
    return prompts, old


class MineralWorld(World):
    """Include the two mineral foundation materials and beacon as placeable blocks."""

    def step(self, action):
        if action == "placeDown" and self.items.get(self.slot, [""])[0] in {
            "gold_block",
            "emerald_block",
            "beacon",
        }:
            p = (self.pos[0], self.pos[1] - 1, self.pos[2])
            assert self.block(p) == "air"
            self.edits.append(("place", p))
            return Practice.step(self, action)
        return super().step(action)


def solution(f, plan, family):
    world = MineralWorld(f)
    assert len(plan) <= f["budget"] and plan[-1] == "stop"
    footprint = set()
    for action in plan:
        assert action in ACTIONS and world.step(action), (plan, world.errors)
        footprint.add(world.pos)
    assert not world.drops, "original verifier requires collecting every loose item"
    state = world.state()
    target = {"state": state, "allowed": [[a, list(p)] for a, p in world.edits]}
    if family == "beacon-build":
        assert state["items"] == []
        target = {k: state[k] for k in ("pos", "facing", "blocks")}
        target["inventory"] = []
    return target, footprint


def distinct(f, goals, used):
    """For a collision only, introduce the smallest peripheral stone patch clear of all witness routes."""
    if bits(f) not in used:
        return f, 0
    blocked = {tuple(b[:3]) for b in [*f["blocks"], *f["drops"]]}
    for family, _, plan in goals:
        target, footprint = solution(f, plan, family)
        blocked.update(footprint)
        blocked.update(tuple(p) for _, p in target.get("allowed", []))
    rays = [(-1, -1), (-1, 1), (0, -1), (0, 1), (-1, 0), (1, -1), (1, 1), (1, 0)]
    i = HEADINGS.index(f["facing"])
    forward, right = DIRECTIONS[i], DIRECTIONS[(i + 1) % 4]
    candidates = []
    for a, r in rays:
        x, z = (a * forward[j] + r * right[j] for j in (0, 2))
        if (x, -1, z) not in blocked and (x, 0, z) not in blocked:
            candidates.append([x, -1, z, "stone"])
    for n in range(1, 5):
        for gaps in itertools.combinations(candidates, n):
            candidate = dict(f, blocks=f["blocks"] + list(gaps))
            if bits(candidate) not in used:
                return candidate, n
    raise ValueError(("no distinct start", goals[0][1]))


def make():
    verify_weights()
    prompts, old = prior()
    used = set(old)
    cases = []
    sites = set()
    counts = Counter()
    raw = set()
    for module in GROUPS:
        group = module.__name__.split(".")[-1]
        entries = list(module.sites())
        assert len(entries) == 30, (group, len(entries))
        for name, layout, goals in entries:
            site = group + "-" + name
            assert re.fullmatch("[a-z0-9-]+", site) and site not in sites, site
            sites.add(site)
            assert len(goals) == 4 and len({p[0] for _, _, p in goals}) >= 2, site
            f = dict(layout, budget=40 if name.startswith("beacon-") else 24)
            raw.add(bits(f))
            f, edits = distinct(f, goals, used)
            counts[edits] += 1
            used.add(bits(f))
            results = set()
            for i, (family, goal, plan) in enumerate(goals):
                assert norm(goal) not in prompts and goal.strip() == goal, (site, goal)
                prompts.add(norm(goal))
                target, _ = solution(f, plan, family)
                # Match the actual grading projection, which aggregates inventory across slots.
                end = dict(target.get("state", target))
                end.pop("fuel", None)
                if "items" in end:
                    stocks = Counter()
                    for _, item, count in end["items"]:
                        stocks[item] += count
                    end["items"] = dict(stocks)
                results.add(compact(end))
                cases.append(
                    dict(
                        id=f"{site}-{i + 1}",
                        site=site,
                        group=group,
                        family=family,
                        fixture=dict(f, goal=goal),
                        target=target,
                        plan=plan,
                    )
                )
            assert len(results) == 4, (site, "indistinguishable targets")
    assert len(sites) == 120 and len(cases) == 480 and len(used - old) == 120
    return dict(
        profiles=PROFILES,
        cases=cases,
        design=dict(
            sites=len(sites),
            instructions=len(cases),
            raw_start_vectors=len(raw),
            raw_unseen_start_vectors=len(raw - old),
            final_unseen_start_vectors=len(used - old),
            stone_floor_tiles_added={str(k): v for k, v in counts.items()},
            families=dict(Counter(r["family"] for r in cases)),
            reference_decisions=sum(len(r["plan"]) for r in cases),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = make()
    out = HERE / "benchmark.json"
    payload = json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        assert out.read_text() == payload
    else:
        out.write_text(payload)
    print(data["design"], digest(out))
