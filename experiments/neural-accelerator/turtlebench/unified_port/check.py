"""Compare the single V4 checkpoint and Cobalt, then pin the onboard test in advance."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from ..unified import Policy, WEIGHTS, features
from ..world import ACTIONS
from .export import export
from .prepare import HERE, ROOT, files, manifest

TEST = HERE / "tasks/return-for-coal/tests"


def lua(obj):
    if isinstance(obj, dict):
        return "{" + ",".join(f"[{lua(k)}]={lua(v)}" for k,v in obj.items() if v is not None) + "}"
    if isinstance(obj, list):
        return "{" + ",".join(map(lua, obj)) + "}"
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


def bare(obs):
    obs = deepcopy(obs)
    obs["floor"] = obs["floor"].removeprefix("minecraft:")
    for name, index in (("blocks",3), ("items",1), ("entities",3)):
        for row in obs[name]:
            row[index] = row[index].removeprefix("minecraft:")
    return obs


def samples():
    root = HERE.parent / "speed/results/baseline"
    stock = {k: json.loads((root / k).read_text()) for k in
             ("fixture.json", "before.json", "after.json")}
    for name in ("onboard.jsonl", "sensors.jsonl"):
        stock[name] = [json.loads(line) for line in (root / name).read_text().splitlines()]
    stock["payload.json"] = manifest(files())
    stock["onboard.jsonl"][1]["head"] = "TBHEAD04"
    decisions = [r for r in stock["onboard.jsonl"] if r["event"] == "prediction"]
    fuel = [r["obs"] for r in decisions]
    for r in decisions:
        r["features"] = [int(x) for x in features(bare(r["obs"]))]
    jobs = json.loads((HERE.parent / "mc_harbor/results/fresh/summary.json").read_text())
    beacon = jobs["construction"]["reference"][0]
    episodes = [dict(id="onboard-fuel", goal=stock["fixture.json"]["goal"], snapshots=fuel)]
    for row in [beacon, *jobs["selected"]["v3"]]:
        episodes.append(dict(id=row["id"], goal=row["fixture"]["goal"],
                             snapshots=[e["obs"] for e in row["trace"]]))
    return stock, episodes


def main():
    if not __debug__:
        raise RuntimeError("Run the parity checks with assertions enabled")
    export()
    policy = Policy()
    stock, episodes = samples()
    # Cobalt receives real sensor frames without prescribed actions.
    goals = sorted({ep["goal"] for ep in episodes})
    vectors = policy.engine.goals(goals)
    fixture = dict(actions=ACTIONS, goals=dict(zip(goals,vectors.tolist())), episodes=episodes)
    pairs = [(ep["goal"], bare(obs)) for ep in episodes for obs in ep["snapshots"]]
    expected = policy.logits(pairs)
    probabilities = expected.softmax(-1).numpy()
    logits = expected.numpy()
    assert logits.shape == (len(pairs),20) and np.isfinite(logits).all()
    with TemporaryDirectory(dir=HERE) as tmp:
        file = Path(tmp) / "observations.lua"
        file.write_text("return " + lua(fixture))
        cobalt = ROOT / "upstream/wasmcraft"
        java = Path(os.environ.get("JAVA_HOME", ROOT / "deps/jdk")) / "bin/java"
        cmd = [str(java), "-XX:ActiveProcessorCount=1", "-XX:TieredStopAtLevel=1", "-Xmx512m",
               "-cp", str(cobalt / "vendor/Cobalt-0.7.3.jar"), str(cobalt / "tools/CobaltRunner.java"),
               str(HERE / "check.lua"), str(file), str(HERE), "adapter.f32"]
        lines = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, check=True).stdout.splitlines()
    assert len(lines) == len(pairs), (len(lines),len(pairs))
    actions, errors = {}, []
    i = 0
    for ep in episodes:
        output = actions[ep["id"]] = []
        for step in range(1,len(ep["snapshots"])+1):
            ident, n, command, probability, bits, raw = lines[i].split("|")
            assert (ident,int(n)) == (ep["id"],step)
            assert len(bits)==197 and bits == "".join(str(int(x)) for x in features(pairs[i][1])), (ident,n)
            out = np.array([float(x) for x in raw.split(",")])
            errors.append((abs(float(probability)-probabilities[i].max()),
                           np.max(np.abs(logits[i]-out))))
            assert ACTIONS[int(logits[i].argmax())] == command, (ident,n,command)
            output.append(command)
            i+=1
    p_error,z_error=np.max(errors,axis=0)
    assert p_error<1e-4 and z_error<1e-3
    report=dict(checkpoint_sha256=sha256(WEIGHTS.read_bytes()).hexdigest(),
                head_sha256=sha256((HERE / "adapter.f32").read_bytes()).hexdigest(),
                exact_decisions=i,exact_sensor_bits=197*i,episodes=len(episodes),goals=len(goals),
                max_logit_error=float(z_error),max_probability_error=float(p_error),actions=actions)
    (HERE/"parity.json").write_text(json.dumps(report,indent=2)+"\n")
    # Only the Docker grader sees these values. They never enter the test disk.
    grader=runpy.run_path(str(TEST / "check.py"))
    pin=grader["signatures"](stock)
    pin.update(logits=logits[:len(episodes[0]["snapshots"])].tolist(),
               checkpoint_sha256=report["checkpoint_sha256"],
               startup_sha256=sha256((HERE / "startup.lua").read_bytes()).hexdigest())
    (HERE/"cpu-pin.json").write_text(json.dumps(pin,separators=(",",":"),sort_keys=True)+"\n")
    print(i, "matched V4 decisions across", len(episodes), "recorded trajectories")
    for key in ("onboard-fuel","beacon-build-00"):
        print(key,actions[key])
    from . import native
    native.main()


if __name__ == "__main__":
    main()
