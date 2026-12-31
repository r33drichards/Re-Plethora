"""Compare the Lua disk policy in Cobalt with the frozen PyTorch modules."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import numpy as np

from .export import HERE, ROOT, files, write, lua
from ...unified_port.check import samples, bare
from ...adapter import normalize
from ...world import ACTIONS, World
from ..policy import Policy
from ..corpus import rows
from ..jobs import RESULTS, read


def cases(model):
    # Previously archived general trajectories include fuel and beacon construction.
    _, episodes = samples()
    for ep in episodes:
        yield "archived", ep["goal"], list(map(bare, ep["snapshots"]))
    # Every episode that activated the new path in the five fresh suites.
    for suite in ("original", "contrast", "sealed", "rules", "transfer"):
        data = read(RESULTS / "v8live" / suite / "v8" / "combined.json")
        for case in data["cases"]:
            trace = case["trace"]
            if trace[0]["routing"]["route"] != "general":
                yield "v8live", trace[0]["request"], [s["obs"] for s in trace]
    # The live suites did not exercise the direct path. Check it independently.
    n = 0
    for item in rows("dev"):
        if item["stage"]:
            continue
        for task in item["choices"]:
            sim = World(item["worlds"][0])
            model.reset()
            model.commit(task["goal"], sim.observe())
            if model.details["route"] != "direct":
                continue
            frames = []
            for command in task["plans"][0]:
                frames.append(sim.observe())
                assert sim.step(command)
            yield "development", task["goal"], frames
            n += 1
            if n == 24:
                return
    raise ValueError("Missing direct trajectories")


def check():
    model = Policy()
    items = list(cases(model))
    goals = sorted({goal for _, goal, _ in items})
    pooled = model.parent.engine.goals(goals)
    # Compute the pooled vectors exactly once. Independent encoder batches
    # can differ numerically and would confound the controller comparison.
    vectors = dict(zip(goals, pooled.tolist(), strict=True))
    model.parent.cache.update(zip(goals, normalize(pooled, model.parent.mean), strict=True))
    fixture, expected = [], []
    counts, routes = Counter(), Counter()
    for i, (source, goal, frames) in enumerate(items, 1):
        counts[source] += 1
        model.reset()
        fixture.append(dict(goal=goal, snapshots=frames, vector=vectors[goal]))
        for j, obs in enumerate(frames, 1):
            scores = model.logits([(goal, obs)])[0]
            c = model.details
            routes[c["route"]] += 1
            expected.append((i, j, c["route"], -1 if model.job is None else model.job,
                             c["branch"] if c["branch"] is not None else -1,
                             c.get("probability") if c.get("probability") is not None else -1,
                             ACTIONS[scores.argmax().item()], scores.softmax(0).max().item(), scores.numpy()))
    with TemporaryDirectory() as temp:
        disk = Path(temp)
        write(dict(files()), disk)
        inputs = disk / "observations.lua"
        inputs.write_text("return " + lua(fixture))
        cobalt = ROOT / "upstream/wasmcraft"
        command = [str(ROOT / "deps/jdk/bin/java"), "-XX:ActiveProcessorCount=1",
                   "-XX:TieredStopAtLevel=1", "-Xmx512m", "-cp", str(cobalt / "vendor/Cobalt-0.7.3.jar"),
                   str(cobalt / "tools/CobaltRunner.java"), str(HERE / "check.lua"), temp, str(inputs)]
        lines = subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE).stdout.splitlines()
    errors = []
    for line, (i, j, route, job, branch, prob, action, conf, scores) in zip(lines, expected, strict=True):
        a, b, r, m, k, q, result, p, values = line.split("|")
        assert (int(a), int(b), r, int(m), int(k), result) == (i,j,route,job,branch,action), (line,i,j,action)
        actual = np.fromstring(values, sep=",")
        assert actual.shape == scores.shape == (20,) and np.isfinite(actual).all()
        if np.max(np.abs(actual-scores)) >= .001:
            print("Divergence",i,j,route,action,np.max(np.abs(actual-scores)))
        errors.append([abs(float(q)-prob),abs(float(p)-conf),float(np.max(np.abs(actual-scores)))])
    deltas = np.max(errors, axis=0)
    assert np.all(deltas < .001), deltas
    return dict(episodes=dict(counts), decisions=dict(routes), actions_matched=len(lines),
                max_branch_error=deltas[0], max_confidence_error=deltas[1], max_logit_error=deltas[2],
                method="Cobalt and PyTorch use identical observations and pooled Python TACT vectors. "
                       "All routes, jobs, branch indices and argmax actions must agree. Absolute "
                       "tolerance on branch probabilities, action confidences and logits is 0.001. "
                       "Separate live tests exercise the in-game encoder.")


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
        assert read(path) == data
    else:
        path.write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")
