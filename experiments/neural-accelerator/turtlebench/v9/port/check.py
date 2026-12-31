"""Compare standalone Cobalt with the frozen V9 policy on identical readings."""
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
from ..policy import Policy
from ..language import DEV, load
from ..jobs import ORDER, ORDER_HASH
from .export import HERE, ROOT, WEIGHTS, digest, files, lua, read, write


def cases(model):
    yield from historical(model)
    # Include all four combinations of order and truth in sampled V9 groups.
    groups = load(DEV)
    seen = Counter()
    for group in groups:
        form = group["form"]
        if seen[form] >= 6:
            continue
        seen[form] += 1
        assert len(group["worlds"]) == len(group["goals"]) == 2
        for goal in group["goals"]:
            for f, plan in zip(group["worlds"], group["plans"], strict=True):
                world = World(f)
                frames = []
                for command in plan:
                    frames.append(world.observe())
                    assert world.step(command)
                yield "v9_development", goal, frames
    assert seen == {i: 6 for i in range(4)}
    # Post-freeze only. Reconstruct the opening from the fixture and ignore
    # targets, reference commands and outcomes. This measures parity, not success.
    assert digest(ORDER) == ORDER_HASH
    cases = read(ORDER)["cases"]
    assert len(cases) == 256
    for case in cases:
        f = case["fixture"]
        yield "order_opening", f["goal"], [World(f).observe()]


def cobalt(payload, fixture):
    with TemporaryDirectory() as temp:
        disk = Path(temp)
        write(payload, disk)
        inputs = disk / "observations.lua"
        inputs.write_text("return " + lua(fixture))
        runner = ROOT / "upstream/wasmcraft"
        command = [str(ROOT / "deps/jdk/bin/java"), "-XX:ActiveProcessorCount=1",
                   "-Xmx512m", "-cp", str(runner / "vendor/Cobalt-0.7.3.jar"),
                   str(runner / "tools/CobaltRunner.java"), str(HERE / "check.lua"), temp, str(inputs)]
        return subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE).stdout.splitlines()


def response(model, goal, obs):
    scores = model.logits([(goal, obs)])[0]
    c = model.details
    program = c.get("program", {})
    key = (c["route"], model.job if model.job is not None else -1,
           c["branch"] if c["branch"] is not None else -1, c["method"],
           program.get("true_job", -1), program.get("false_job", -1),
           tuple(c.get("values", ())), ACTIONS[scores.argmax().item()])
    prob = c.get("probability")
    return key, (prob if prob is not None else -1, scores.softmax(0).max().item(),
                 scores.numpy(), np.asarray(program.get("slot_logits", [])).ravel())


def compare(line, expected):
    i, j, target, (prob, conf, logits, slots) = expected
    a, b, route, job, branch, method, yes, no, facts, action, q, p, values, scores = line.split("|")
    actual = (route, int(job), int(branch), method, int(yes), int(no),
              tuple(map(float, facts.split(","))) if facts else (), action)
    assert (int(a), int(b), actual) == (i, j, target), (i, j, target, actual)
    actions = np.fromstring(values, sep=",")
    roles = np.fromstring(scores, sep=",") if scores else np.empty(0)
    assert logits.shape == actions.shape == (20,)
    assert slots.shape == roles.shape == ((4,) if method == "slots" else (0,))
    return [abs(float(q)-prob), abs(float(p)-conf), np.max(np.abs(actions-logits)),
            np.max(np.abs(roles-slots), initial=0.)]


def check():
    payload = dict(files())  # Require freeze before opening any historical replay.
    model = Policy()
    items = list(cases(model))
    goals = sorted({goal for _, goal, _ in items})
    pooled = model.parent.engine.goals(goals)
    vectors = dict(zip(goals, pooled.tolist(), strict=True))
    model.parent.cache.update(zip(goals, normalize(pooled, model.parent.mean), strict=True))
    fixture, expected = [], []
    counts, routes, methods = Counter(), Counter(), Counter()
    for i, (source, goal, frames) in enumerate(items, 1):
        counts[source] += 1
        model.reset()
        fixture.append(dict(goal=goal, snapshots=frames, vector=vectors[goal]))
        for j, obs in enumerate(frames, 1):
            target, numerical = response(model, goal, obs)
            routes[model.details["route"]] += 1
            methods[model.details["method"]] += 1
            expected.append((i, j, target, numerical))
    assert set(routes) == {"general", "conditional", "direct"} and set(methods) == {"slots", "v8"}
    lines = cobalt(payload, fixture)
    errors = [compare(line, row) for line, row in zip(lines, expected, strict=True)]
    peak = np.max(errors, axis=0)
    assert np.all(peak < .001), peak
    return dict(checkpoint_sha256=digest(WEIGHTS), episodes=dict(counts), decisions=dict(routes),
                methods=dict(methods), actions_matched=len(lines), max_branch_error=peak[0],
                max_confidence_error=peak[1], max_logit_error=peak[2], max_slot_error=peak[3],
                method="Cobalt and PyTorch use identical observations and pooled Python TACT vectors. "
                       "Routes, methods, both slots, predicate arguments, jobs, branches and actions "
                       "must agree. Probabilities, action and slot logits use absolute tolerance 0.001. "
                       "Separate GameTests exercise the onboard encoder.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    path = HERE / "parity.json"
    data = check()
    print(data)
    if args.check:
        saved = read(path)
        for key in ("max_branch_error", "max_confidence_error", "max_logit_error", "max_slot_error"):
            assert abs(saved[key]-data[key]) < .001 and 0 <= saved[key] < .001
            saved[key] = data[key]
        assert saved == data
    else:
        path.write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")
