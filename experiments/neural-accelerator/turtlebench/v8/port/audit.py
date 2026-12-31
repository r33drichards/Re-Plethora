"""Audit the standalone CC GameTest using the Java frames, world states and disk hashes."""
import argparse
from collections import Counter
from itertools import groupby
import json
import math
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from ...world import ACTIONS, World
from ..jobs import digest, read
from .export import CAPACITY, FIXTURE, HERE, ROOT, WEIGHTS, files, manifest

BENCH = ROOT / "turtlebench"
EVIDENCE = HERE / "evidence"
HISTORICAL = BENCH / "speed/results/baseline"
CLASS = "dev/crabcraft/onboard/Onboard.class"


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def server_states(path):
    samples = []
    for line in path.read_text().splitlines():
        _, _, state = line.split("\t")
        x,y,z = map(int, re.match(r"(-?\d+), (-?\d+), (-?\d+) ", state).groups())
        fuel = int(re.search(r"Fuel:(\d+)", state)[1])
        facing = re.search(r"facing=(\w+)", state)[1]
        slot = int(re.search(r"\},Slot:(\d+)\}$", state)[1])+1
        items = [[int(i)+1,name,int(n)] for i,n,name in re.findall(
            r'\{Slot:(\d+)b,count:(\d+),id:"([^"]+)"\}', state)]
        samples.append(([x,y-66,z], facing, fuel, slot, items))
    return [k for k, _ in groupby(samples)]


def verify_build(folder):
    hashes = read(folder / "build.json")
    pinned = {file: value for value, file in (line.split() for line in
              (HISTORICAL / "build-hashes.txt").read_text().splitlines())}
    for name in ("cc.jar", "api.jar", "gametest.jar"):
        assert hashes[name] == pinned[name], name
    assert hashes["neural.jar"] == digest(BENCH / "speed/mods/neural.jar")
    assert hashes["trial.jar"] == digest(folder / "trial.jar")
    assert hashes["startup.lua"] == digest(HERE / "startup.lua")
    source = (BENCH / "onboard/Onboard.java").read_bytes()
    assert (folder / "Onboard.java").read_bytes() == source.replace(b"8388608L", b"7000000L")
    with ZipFile(folder / "trial.jar") as new, ZipFile(HISTORICAL / "mods/trial.jar") as old:
        # Even the remapped class must be identical apart from the capacity.
        assert sorted(new.namelist()) == [CLASS, "fabric.mod.json"]
        assert new.read("fabric.mod.json") == old.read("fabric.mod.json")
        assert new.read(CLASS) == old.read(CLASS).replace(b"8388608L", b"7000000L")
    payload = read(folder / "payload.json")
    assert payload == read(folder / "disk_after.json") == manifest(files())
    directories = {p for r in payload for p in Path(r["path"]).parents if p != Path(".")}
    return sum(max(500, r["bytes"]) for r in payload) + 500*len(directories)


def coords(r):
    return [r[k] for k in ("x", "y", "z")]


def verify_trace(folder, fixture, predictions, results):
    frames = lines(folder / "sensors.jsonl")
    assert len(frames) == 2*len(predictions)
    history = [([0,0,0], "north", 11, 1, [])]
    world = World(fixture)
    for i, event in enumerate(predictions):
        obs, scores, action = event["obs"], event["logits"], event["action"]
        assert event["step"] == i+1 and event["commit"] == predictions[0]["commit"]
        assert len(scores) == len(ACTIONS) and all(math.isfinite(x) for x in scores)
        peak = max(scores)
        assert action == ACTIONS[scores.index(peak)]
        assert abs(event["confidence"] - 1/sum(math.exp(x-peak) for x in scores)) < 1e-5
        scan, sense = frames[2*i:2*i+2]
        x,y,z = obs["pos"]
        assert scan["type"] == "scan" and sense["type"] == "sense"
        assert scan["origin"] == sense["origin"] == [x,66+y,z]
        assert scan["direction"] == sense["direction"] == obs["facing"]
        assert [coords(r)+[r["name"]] for r in scan["rows"]] == obs["blocks"]
        assert [coords(r)+[r["item"],r["count"]] for r in sense["rows"] if "item" in r] == obs["entities"]
        visible = [coords(r) for r in scan["rows"] if r["name"] == "minecraft:chest"]
        assert visible == ([obs["fuel_chest"]] if obs.get("fuel_chest") else [])
        assert (obs["pos"], obs["facing"], obs["fuel"], obs["slot"], obs["items"]) == history[-1]
        expected = world.observe()
        assert all(obs[k] == expected[k] for k in ("pos", "facing", "fuel", "slot", "previous"))
        assert obs["floor"] == "minecraft:"+expected["floor"]
        assert obs["items"] == [[s, "minecraft:"+m, n] for s,m,n in expected["items"]]
        assert world.step(action)
        if action == "stop":
            assert i == len(results)
            break
        r = results[i]
        assert r["step"] == i+1 and r["ok"] and action == r["action"]
        history.append((r["pos"], r["facing"], r["fuel"], r["slot"], r["inventory"]))
    assert world.stopped and world.state() == read(HISTORICAL / "expected.json")
    assert history == server_states(folder / "state.tsv")


def audit(folder):
    charged = verify_build(folder)
    assert "ONBOARD VERIFIED=true" in (folder / "server.log").read_text()
    test, = ET.parse(folder / "gametest.xml").findall(".//testcase")
    assert test.get("name") == "onboard.trial" and not list(test)
    assert "level-seed=20260101" in (folder / "server.properties").read_text().splitlines()
    fixture = read(folder / "fixture.json")
    assert fixture == read(FIXTURE)
    for name in ("before.json", "after.json"):
        def normalized(base):
            return {k:v for k,v in read(base / name).items() if k not in ("utc_ms", "nbt")}
        assert normalized(folder) == normalized(HISTORICAL), name
    trace = lines(folder / "onboard.jsonl")
    mount, loaded, bound = trace[:3]
    assert [r["event"] for r in trace[:3]] == ["mount", "loaded", "bound"]
    assert mount["capacity"] == CAPACITY == 7_000_000 and mount["free"] == CAPACITY-charged
    assert mount["drive"] == "left"
    assert set(mount["peripherals"]["right"]["types"]) == {"tree_sensor", "neural_accelerator"}
    assert loaded["goal"] == fixture["goal"] and loaded["head"] == "V8" and loaded["actions"] == ACTIONS
    assert loaded["input_ids"] == lines(HISTORICAL / "onboard.jsonl")[1]["input_ids"]
    assert len(loaded["input_ids"]) == bound["tokens"]
    predictions, results, stop = trace[3:-1:2], trace[4:-1:2], trace[-1]
    assert stop["event"] == "finish" and stop["status"] == "stop"
    assert len(predictions) == len(results)+1 == stop["commands"]+1 <= fixture["budget"]
    assert all(r["event"] == "prediction" for r in predictions)
    assert all(r["event"] == "result" for r in results)
    assert predictions[-1]["action"] == "stop"
    assert predictions[0]["mounted"] and any(not p["mounted"] for p in predictions)
    assert all(stop[k] == results[-1][k] for k in ("fuel", "pos", "facing", "inventory"))
    verify_trace(folder, fixture, predictions, results)
    return dict(
        passed=True, test="onboard.trial", checkpoint_sha256=digest(WEIGHTS), goal=loaded["goal"],
        capacity=mount["capacity"], free=mount["free"], charged=charged, tokens=bound["tokens"],
        internal_capacity=mount["internal_capacity"], route=predictions[0]["commit"]["route"],
        decisions=len(predictions), executed=len(results), counts=dict(Counter(r["action"] for r in results)),
        off_dock_decisions=sum(not r["mounted"] for r in predictions),
        final={k:stop[k] for k in ("fuel", "inventory", "pos", "facing")},
        timing=dict(bind_ms=bound["bind_ms"], startup_through_bind_ms=bound["ms"],
                    active_ms=stop["active_ms"], elapsed_ms=stop["ms"],
                    sensing_ms=sum(p["sensing_ms"] for p in predictions),
                    inference_ms=sum(p["inference_ms"] for p in predictions),
                    command_ms=sum(r["duration_ms"] for r in results)),
    )


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True)+"\n")


def collect(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", name):
        raise ValueError("Invalid GameTest run name")
    base = ROOT / "deps" / f"v8-onboard-{name}"
    # Preserve the accepted smoke test when reproducing a run after checkout.
    destination = base / "evidence" if EVIDENCE.exists() else EVIDENCE
    if destination.exists():
        raise FileExistsError(destination)
    cc = base / "world/computercraft"
    turtle, disk = cc / "computer/42", cc / "disk/42"
    assert (turtle / "done").is_file() and not (turtle / "failed").exists()
    assert digest(turtle / "startup.lua") == digest(base / "startup.lua")
    with TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "accepted"
        stage.mkdir()
        for filename in ("Onboard.java", "fixture.json", "payload.json", "before.json", "after.json",
                         "sensors.jsonl", "state.tsv", "server.log", "gametest.xml", "server.properties"):
            shutil.copyfile(base / filename, stage / filename)
        shutil.copyfile(base / "mods/trial.jar", stage / "trial.jar")
        shutil.copyfile(turtle / "onboard.jsonl", stage / "onboard.jsonl")
        mods = list((base / "mods").glob("*.jar"))
        save(stage / "build.json", {p.name:digest(p) for p in [*mods, base / "startup.lua"]})
        save(stage / "disk_after.json", manifest((p.relative_to(disk).as_posix(), p.read_bytes())
                                                 for p in disk.rglob("*") if p.is_file()))
        save(stage / "summary.json", audit(stage))
        stage.rename(destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--collect", metavar="NAME", help="Archive a completed disposable run")
    group.add_argument("--evidence", type=Path, default=EVIDENCE, help="Offline evidence directory")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run the audit with assertions enabled")
    folder = collect(args.collect) if args.collect else args.evidence
    result = audit(folder)
    assert read(folder / "summary.json") == result
    print("Verified", folder)
    print(json.dumps(result, indent=2))
