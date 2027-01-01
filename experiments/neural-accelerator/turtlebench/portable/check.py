"""Compare Cobalt sidecar predictions to PyTorch using stored instruction means."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import subprocess

import numpy as np
import torch
from turtlebench import adapter
from turtlebench.portable.cache_goals import CASES
from turtlebench.scenes import make
from turtlebench.world import ACTIONS, World

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHED = HERE/"verification-goals.npz"


def lua(obj):
    if isinstance(obj, dict):
        return "{" + ",".join(f"[{lua(k)}]={lua(v)}" for k, v in obj.items() if v is not None) + "}"
    if isinstance(obj, (list, tuple)):
        return "{" + ",".join(map(lua, obj)) + "}"
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


def compare(name_of_head):
    filename=name_of_head+".f32"
    torch.set_num_threads(1)
    with np.load(CACHED, allow_pickle=False) as packed:
        vectors = dict(zip(packed["goals"].tolist(), packed["pooled"]))
    class Cached:
        def goals(self, goals):
            return np.stack([vectors[g] for g in goals])
    policy = adapter.Policy(engine=Cached(),weights=adapter.WEIGHTS.with_name(name_of_head+".npz"))
    samples = {"actions": ACTIONS, "goals": {k:v.tolist() for k,v in vectors.items()}, "episodes": []}
    pairs = []
    keys = []
    for family, idx in CASES:
        fixture, trace, _ = make(family, "train", idx)
        w = World(fixture)
        ident = f"train-{family}-{idx:02d}"
        episode = {"id": ident, "goal": fixture["goal"], "snapshots": []}
        for i, action in enumerate(trace, 1):
            obs = w.observe()
            episode["snapshots"].append(obs)
            pairs.append((fixture["goal"], obs))
            keys.append((ident, i))
            if not w.step(action):
                raise ValueError(w.errors)
        samples["episodes"].append(episode)
    # Hold the geometry at one known decision point and perturb only the
    # initial fuel. This includes both sides of the 5- and 40-unit boundaries.
    example = json.loads((HERE/"fuel-return.json").read_text())
    readings = [dict(example["obs"], fuel=f) for f in (0, 3, 4, 5, 6, 12, 39, 40)]
    samples["episodes"].append(dict(id="fuel-boundaries", goal=example["goal"], snapshots=readings))
    for idx, obs in enumerate(readings, 1):
        keys.append(("fuel-boundaries", idx))
        pairs.append((example["goal"], obs))
    with TemporaryDirectory(dir=HERE) as tmp:
        fixture = Path(tmp)/"observations.lua"
        fixture.write_text("return " + lua(samples))
        java = Path(os.environ.get("JAVA_HOME",ROOT/"deps/jdk"))/"bin/java"
        command = [str(java), "-XX:ActiveProcessorCount=1", "-Xmx256m", "-cp",
                   str(ROOT/"upstream/wasmcraft/vendor/Cobalt-0.7.3.jar"),
                   str(ROOT/"upstream/wasmcraft/tools/CobaltRunner.java"),
                   str(HERE/"check.lua"), str(fixture), str(HERE), filename]
        run = subprocess.run(command, text=True, stdout=subprocess.PIPE, check=True)
    rows = run.stdout.splitlines()
    assert len(rows) == 2*len(pairs)
    reports = {}
    for j, name in enumerate(["fixed", "reserve"]):
        commands = policy.decide(pairs, range_aware=bool(j))
        features = np.asarray([adapter.features(obs, range_aware=bool(j)) for goal,obs in pairs], dtype=np.float32)
        inputs = np.concatenate([policy.encode([goal for goal,obs in pairs]), features], axis=1)
        with torch.inference_mode():
            expected = policy.head(torch.from_numpy(inputs)).numpy()
        errors = []
        traces = {}
        for i,line in enumerate(rows[j*len(pairs):(j+1)*len(pairs)]):
            variant, ident, step, command, p, bits, raw = line.split("|")
            assert variant == name and (ident, int(step)) == keys[i]
            ref, prob = commands[i]
            assert bits == "".join(str(int(v)) for v in features[i]), keys[i]
            out = np.array([float(v) for v in raw.split(",")])
            errors.append((abs(float(p)-prob),float(np.max(np.abs(expected[i]-out)))))
            assert ref == command, (keys[i],ref,command)
            traces.setdefault(ident,[]).append(command)
        max_prob,max_logit = np.max(errors,axis=0)
        assert max_prob<0.0001 and max_logit<0.001
        reports[name] = dict(exact_commands=len(pairs), matching_sensor_values=int(features.size),
                             max_probability_error=max_prob, max_logit_error=max_logit, outputs=traces)
        print(name,"Cobalt parity", len(pairs), "commands", "maximum probability error", max_prob, "maximum logit error", max_logit)
    report = dict(runtime="Standalone Cobalt 0.7.3 vs adapter.Policy (PyTorch CPU)",
                  method="Same cached TACT instruction means, teacher-forced train observations and eight fuel variations. Checks numerical portability only. No in-game inference or independent task evaluation.",
                  cached_goal_vectors=len(vectors), observations_per_variant=len(pairs), exact_commands=len(rows),
                  boundary_fuel=[obs["fuel"] for obs in readings],
                  adapter_sha256=hashlib.sha256((HERE/filename).read_bytes()).hexdigest(),
                  goal_cache_sha256=hashlib.sha256(CACHED.read_bytes()).hexdigest(), variants=reports)
    (HERE/("parity.json" if name_of_head=="adapter" else "parity-v2.json" if name_of_head=="robust" else "parity-v3.json")).write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    compare("adapter")
    compare("robust")
    compare("calibrated")
