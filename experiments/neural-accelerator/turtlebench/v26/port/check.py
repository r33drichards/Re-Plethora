"""Compare standalone Cobalt with the frozen V26 policy on identical readings."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ...adapter import normalize
from ...v17.port.check import cases as historical
from ...world import World
from ...v9.port.check import response
from ..policy import Policy
from ..jobs import MATH, MATH_HASH
from .export import CASES, HERE, ROOT, WEIGHTS, CHALLENGER_WEIGHTS, digest, files, lua, read, specification, write


def cases(model):
    yield from historical(model)
    for name in CASES:
        f = specification(name)
        yield "onboard_opening", f["goal"], [World(dict(f, drops=[], items=[])).observe()]
    assert digest(MATH) == MATH_HASH
    rows = read(MATH)["cases"]
    assert len(rows) == 256
    for row in rows:
        f = row["fixture"]
        yield "math_opening", f["goal"], [World(f).observe()]


def cobalt(payload, fixture):
    with TemporaryDirectory(dir=ROOT/"deps") as temp:
        disk = Path(temp)
        write(payload, disk)
        inputs = disk / "observations.lua"
        inputs.write_text("return " + lua(fixture))
        runner = ROOT / "upstream/wasmcraft"
        command = [str(ROOT / "deps/jdk/bin/java"), "-XX:ActiveProcessorCount=1",
                   "-Xmx768m", "-cp", str(runner / "vendor/Cobalt-0.7.3.jar"),
                   str(runner / "tools/CobaltRunner.java"), str(HERE / "check.lua"), temp, str(inputs)]
        return subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE).stdout.splitlines()


def expression(details):
    if details["method"] not in ("spatial", "bound", "framed", "math"):
        return "", ""
    program = details["program"]
    terms = []
    for i, (side, counts) in enumerate(zip(program["operands"], details["counts"], strict=True), 1):
        for item, value in zip(side, counts, strict=True):
            key, sign = (item, 1) if details["method"] == "math" else item
            terms.append(f"{i}:{key}:{sign}:{value}")
    return program["relation"], ",".join(terms)


def frame(details):
    if details["method"] not in ("framed", "math"):
        return ""
    def goal(g):
        return ":".join([g["verb"],g["direction"],g["material"],str(g["start"]),str(g["end"]),
                         g["effect"],",".join(map(str,g["offset"])),",".join(map(str,g["finish"]))])
    p = details["program"]
    return ";".join([",".join(map(str,p["span"])), "".join(map(str,p["regions"])),
                     *(goal(g) for g in p["goals"]), goal(details["objective"])])


def compare(line, expected):
    i, j, target, (prob, conf, logits, slots), expr, record, ops, refusal = expected
    a, b, route, job, branch, method, yes, no, facts, action, q, p, values, scores, rel, terms, actual_frame, actual_ops, reason = line.split("|")
    assert (ops, refusal) == (actual_ops, reason), (i, j, ops, actual_ops, refusal, reason)
    assert record == actual_frame, (i, j, record, actual_frame)
    assert expr == (rel, terms), (i, j, expr, rel, terms)
    actual = (route, int(job), int(branch), method, int(yes), int(no),
              tuple(map(float, facts.split(","))) if facts else (), action)
    assert (int(a), int(b), actual) == (i, j, target), (i, j, target, actual)
    actions = np.fromstring(values, sep=",")
    roles = np.fromstring(scores, sep=",") if scores else np.empty(0)
    assert logits.shape == actions.shape == (20,)
    assert slots.shape == roles.shape == ((4,) if method in ("spatial", "slots", "bound", "framed", "math") else (0,))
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
    spatial, comparisons, framed = Counter(), Counter(), Counter()
    compound = arithmetic = 0
    operators, refusals = Counter(), Counter()
    for i, (source, goal, frames) in enumerate(items, 1):
        counts[source] += 1
        model.reset()
        fixture.append(dict(goal=goal, snapshots=frames, vector=vectors[goal]))
        for j, obs in enumerate(frames, 1):
            target, numerical = response(model, goal, obs)
            routes[model.details["route"]] += 1
            methods[model.details["method"]] += 1
            expr = expression(model.details)
            ops = model.details.get("program", {}).get("operators", [])
            reason = model.details.get("reason", "")
            if reason:
                refusals[reason] += 1
            operators.update(ops)
            if model.details["method"] in ("framed", "math"):
                framed[source] += 1
            if expr[0]:
                spatial[source] += 1
                comparisons[expr[0]] += 1
                sides = model.details["program"]["operands"]
                keys = [item if ops else item[0] for side in sides for item in side]
                compound += any(key.count(".") == 2 for key in keys)
                arithmetic += any(len(side) > 1 for side in sides)
            expected.append((i, j, target, numerical, expr, frame(model.details), ",".join(ops), reason))
    assert set(routes) == {"general", "conditional", "direct", "abstain"}
    assert {"v8", "framed", "math", "abstain"} <= set(methods) <= {
        "spatial", "slots", "v8", "bound", "framed", "math", "abstain"}
    assert spatial["spatial_opening"] and spatial["grammar_opening"]
    lines = cobalt(payload, fixture)
    errors = [compare(line, row) for line, row in zip(lines, expected, strict=True)]
    peak = np.max(errors, axis=0)
    assert np.all(peak < .001), peak
    return dict(checkpoint_sha256=digest(weights), episodes=dict(counts), decisions=dict(routes),
                framed_decisions=dict(framed), spatial_decisions=dict(spatial), comparisons=dict(comparisons),
                compound=compound, arithmetic=arithmetic, methods=dict(methods),
                operators=dict(operators), refusals=dict(refusals),
                actions_matched=len(lines), max_branch_error=peak[0],
                max_confidence_error=peak[1], max_logit_error=peak[2], max_slot_error=peak[3],
                method="Cobalt and PyTorch use identical observations and pooled Python TACT vectors. "
                       "Routes, methods, both slots, predicate arguments, jobs, branches, spatial "
                       "and arithmetic operators, terms, counts, frame regions, spans, explicit goals, "
                       "abstention reasons and actions "
                       "must agree. Probabilities, action and slot logits use absolute tolerance 0.001. "
                       "Openings include all of Math and the first layout pair in every Boundary, "
                       "Grammar, Spatial and Order group. "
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
