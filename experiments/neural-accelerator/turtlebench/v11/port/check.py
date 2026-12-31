"""Compare standalone Cobalt with the frozen V11 policy on identical readings."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ...adapter import normalize
from ...v8.port.check import cases as historical
from ...world import ACTIONS, World
from ...v9.port.check import response
from ...v9.jobs import ORDER, ORDER_HASH
from ..policy import Policy
from ..jobs import GRAMMAR, GRAMMAR_HASH
from ...v10.jobs import SPATIAL, SPATIAL_HASH
from ...v10.language import DEV, load
from .export import HERE, ROOT, WEIGHTS, CHALLENGER_WEIGHTS, digest, files, lua, read, specification, write


def cases(model):
    # Deterministic opening samples cover all three routing paths. No
    # successes, failures or reference outcomes enter sample selection.
    seen = Counter()
    for source, goal, frames in historical(model):
        if seen[source] < 4:
            yield source, goal, frames[:1]
            seen[source] += 1
        if seen == {"archived":4, "v8live":4, "development":4}:
            break
    for name in ("pair2", "pair3", "spatial2", "spatial3"):
        f = specification(name)
        yield "onboard_opening", f["goal"], [World(dict(f, drops=[], items=[])).observe()]
    # Four complete development quartets, including both orders and both scans.
    for group in load(DEV)[:4]:
        for goal in group["goals"]:
            for f, plan in zip(group["worlds"], group["plans"], strict=True):
                world = World(f)
                frames = []
                for command in plan:
                    frames.append(world.observe())
                    assert world.step(command)
                yield "v10_development", goal, frames
    # Post-freeze fixture openings only. Ignore all labels, plans and outcomes.
    for name, file, sha in (("grammar", GRAMMAR, GRAMMAR_HASH),
                            ("spatial", SPATIAL, SPATIAL_HASH),
                            ("order", ORDER, ORDER_HASH)):
        assert digest(file) == sha
        rows = read(file)["cases"]
        assert len(rows) == 256
        # First complete layout pair in each of the four strata. This
        # preserves both worlds, both assignments, and both clause orders.
        first = {}
        selected = Counter()
        for row in rows:
            category = row["group"]
            if row["pair"] != first.setdefault(category, row["pair"]):
                continue
            selected[category] += 1
            f = row["fixture"]
            yield name + "_opening", f["goal"], [World(f).observe()]
        assert len(selected) == 4 and set(selected.values()) == {8}


def cobalt(payload, fixture):
    with TemporaryDirectory(dir=ROOT/"deps") as temp:
        disk = Path(temp)
        write(payload, disk)
        inputs = disk / "observations.lua"
        inputs.write_text("return " + lua(fixture))
        runner = ROOT / "upstream/wasmcraft"
        command = [str(ROOT / "deps/jdk/bin/java"), "-XX:ActiveProcessorCount=1",
                   "-Xmx512m", "-cp", str(runner / "vendor/Cobalt-0.7.3.jar"),
                   str(runner / "tools/CobaltRunner.java"), str(HERE / "check.lua"), temp, str(inputs)]
        return subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE).stdout.splitlines()


def expression(details):
    if details["method"] not in ("spatial", "bound"):
        return "", ""
    program = details["program"]
    terms = []
    for i, (side, counts) in enumerate(zip(program["operands"], details["counts"], strict=True), 1):
        for (key, sign), value in zip(side, counts, strict=True):
            terms.append(f"{i}:{key}:{sign}:{value}")
    return program["relation"], ",".join(terms)


def compare(line, expected):
    i, j, target, (prob, conf, logits, slots), expr = expected
    a, b, route, job, branch, method, yes, no, facts, action, q, p, values, scores, rel, terms = line.split("|")
    assert expr == (rel, terms), (i, j, expr, rel, terms)
    actual = (route, int(job), int(branch), method, int(yes), int(no),
              tuple(map(float, facts.split(","))) if facts else (), action)
    assert (int(a), int(b), actual) == (i, j, target), (i, j, target, actual)
    actions = np.fromstring(values, sep=",")
    roles = np.fromstring(scores, sep=",") if scores else np.empty(0)
    assert logits.shape == actions.shape == (20,)
    assert slots.shape == roles.shape == ((4,) if method in ("spatial", "slots", "bound") else (0,))
    return [abs(float(q)-prob), abs(float(p)-conf), np.max(np.abs(actions-logits)),
            np.max(np.abs(roles-slots), initial=0.)]


def check(challenger=False):
    payload = dict(files(challenger=challenger))  # Require freeze before opening any historical replay.
    weights = CHALLENGER_WEIGHTS if challenger else WEIGHTS
    model = Policy(weights=weights)
    items = list(cases(model))
    goals = sorted({goal for _, goal, _ in items})
    pooled = model.parent.engine.goals(goals)
    vectors = dict(zip(goals, pooled.tolist(), strict=True))
    model.parent.cache.update(zip(goals, normalize(pooled, model.parent.mean), strict=True))
    fixture, expected = [], []
    counts, routes, methods = Counter(), Counter(), Counter()
    spatial, comparisons, bound = Counter(), Counter(), Counter()
    compound = arithmetic = 0
    for i, (source, goal, frames) in enumerate(items, 1):
        counts[source] += 1
        model.reset()
        fixture.append(dict(goal=goal, snapshots=frames, vector=vectors[goal]))
        for j, obs in enumerate(frames, 1):
            target, numerical = response(model, goal, obs)
            routes[model.details["route"]] += 1
            methods[model.details["method"]] += 1
            expr = expression(model.details)
            if model.details["method"] == "bound":
                bound[source] += 1
            if expr[0]:
                spatial[source] += 1
                comparisons[expr[0]] += 1
                sides = model.details["program"]["operands"]
                compound += any(key.count(".") == 2 for side in sides for key, _ in side)
                arithmetic += any(len(side) > 1 for side in sides)
            expected.append((i, j, target, numerical, expr))
    assert set(routes) == {"general", "conditional", "direct"}
    assert {"v8", "bound"} <= set(methods) <= {"spatial", "slots", "v8", "bound"}
    assert spatial["spatial_opening"] and spatial["grammar_opening"]
    lines = cobalt(payload, fixture)
    errors = [compare(line, row) for line, row in zip(lines, expected, strict=True)]
    peak = np.max(errors, axis=0)
    assert np.all(peak < .001), peak
    return dict(checkpoint_sha256=digest(weights), episodes=dict(counts), decisions=dict(routes),
                bound_decisions=dict(bound), spatial_decisions=dict(spatial), comparisons=dict(comparisons),
                compound=compound, arithmetic=arithmetic, methods=dict(methods),
                actions_matched=len(lines), max_branch_error=peak[0],
                max_confidence_error=peak[1], max_logit_error=peak[2], max_slot_error=peak[3],
                method="Cobalt and PyTorch use identical observations and pooled Python TACT vectors. "
                       "Routes, methods, both slots, predicate arguments, jobs, branches, spatial "
                       "operators, signed terms, counts and actions "
                       "must agree. Probabilities, action and slot logits use absolute tolerance 0.001. "
                       "Openings include the first layout pair in every Grammar, Spatial and Order group. "
                       "Offline reader layers reuse a matrix product only for a bit-identical input. "
                       "First hits are checked against fresh computations. GameTests run uncached.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--challenger", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    path = HERE / ("challenger-parity.json" if args.challenger else "parity.json")
    data = check(args.challenger)
    print(data)
    if args.check:
        saved = read(path)
        for key in ("max_branch_error", "max_confidence_error", "max_logit_error", "max_slot_error"):
            assert abs(saved[key]-data[key]) < .001 and 0 <= saved[key] < .001
            saved[key] = data[key]
        assert saved == data
    else:
        path.write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")
