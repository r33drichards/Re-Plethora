"""Verify the two independent on-device condition checks against their physical outcomes."""
import argparse
from pathlib import Path
import json
import math
import shutil
from tempfile import TemporaryDirectory

from ...world import ACTIONS
from ...unified_port.check import bare
from ..policy import Policy
from ..spatial import JOBS
from xml.etree import ElementTree
from .pair import ROOT, HERE, CAPACITY, GOAL, source, fixture, payload, manifest, read, digest


def lines(file):
    return [json.loads(s) for s in file.read_text().splitlines()]


def audit(folder, count):
    assert (folder / "Onboard.java").read_text() == source()
    assert read(folder / "fixture.json") == fixture(count)
    assert read(folder / "payload.json") == manifest(payload().items()) == read(folder / "disk_after.json")
    assert read(folder / "build.json") == read(HERE / "evidence/build.json") | {
        "trial.jar": digest(folder / "trial.jar")}
    trace = lines(folder / "onboard.jsonl")
    mount, loaded, bound = trace[:3]
    assert mount["capacity"] == CAPACITY and mount["free"] > 0
    assert loaded["goal"] == GOAL and loaded["actions"] == ACTIONS and bound["event"] == "bound"
    steps = [r for r in trace if r["event"] == "prediction"]
    calls = [r for r in trace if r["event"] == "result"]
    frames = lines(folder / "sensors.jsonl")
    assert len(frames) == 2 * len(steps)
    stopped = trace[-1]["status"] == "stop"
    assert len(steps) == len(calls)+int(stopped)
    assert all(r["action"] == s["action"] for r,s in zip(calls,steps))
    if stopped:
        assert all(r["ok"] for r in calls) and steps[-1]["action"] == "stop"
    else:
        assert trace[-1]["status"] == "failure" and not calls[-1]["ok"]
        assert all(r["ok"] for r in calls[:-1]) and calls[-1]["detail"] in trace[-1]["reason"]
    model = Policy()
    errors = []
    for i, step in enumerate(steps):
        assert step["commit"] == steps[0]["commit"]
        scores = step["logits"]
        assert len(scores)==20 and all(math.isfinite(x) for x in scores)
        assert step["action"] == ACTIONS[scores.index(max(scores))]
        obs = step["obs"]
        logits = model.logits([(GOAL, bare(obs))])[0].tolist()
        assert step["commit"]["route"] == model.details["route"] == "conditional"
        assert step["commit"]["job"] == model.job and step["commit"]["branch"] == model.details["branch"]
        errors.append(max(abs(a-b) for a,b in zip(logits, scores, strict=True)))
        assert errors[-1] < 0.001 and ACTIONS[logits.index(max(logits))] == step["action"]
        scan, sense = frames[2*i:2*i+2]
        assert scan["type"] == "scan" and sense["type"] == "sense"
        assert [[r[k] for k in ("x","y","z","name")] for r in scan["rows"]] == obs["blocks"]
        assert [[r[k] for k in ("x","y","z","item","count")] for r in sense["rows"]
                if "item" in r] == obs["entities"]
    assert sum(b[3]=="minecraft:gold_block" for b in steps[0]["obs"]["blocks"]) == count
    start, end = [read(folder / name) for name in ["before.json","after.json"]]
    def blocks(state):
        return {(b["x"],b["y"],b["z"]): b["name"] for b in state["blocks"]}
    expected = {(x,y,z):"minecraft:"+name for x,y,z,name in fixture(count)["blocks"]}
    expected[-1,0,0] = "computercraft:disk_drive"
    assert blocks(start) == expected and not start["inventory"]
    del expected[(0,0,-1) if count>2 else (0,1,0)]
    passed = (stopped and blocks(end)==expected and end["pos"]==[0,0,0] and end["fuel"]==30
              and end["facing"]=="north" and not end["entities"]
              and end["inventory"]==[dict(slot=1,name="minecraft:raw_iron",count=1)])
    assert ("ONBOARD VERIFIED=true" in (folder / "server.log").read_text()) == passed
    assert (ElementTree.parse(folder/"gametest.xml").find(".//failure") is None) == passed
    target = "dig front" if count>2 else "dig above"
    return dict(gold=count, passed=passed, elapsed_ms=trace[-1]["ms"], target=target,
                selected=JOBS[model.job], max_logit_error=max(errors), reason=trace[-1].get("reason"),
                commit=steps[0]["commit"], actions=[s["action"] for s in steps])


def collect(name, folder):
    base=ROOT / "deps" / ("v8-onboard-"+name)
    folder.mkdir()
    for path in ("Onboard.java", "payload.json", "fixture.json", "server.log", "before.json",
                 "after.json", "gametest.xml", "sensors.jsonl","mods/trial.jar",
                 "world/computercraft/computer/42/onboard.jsonl"):
        shutil.copy2(base / path, folder / Path(path).name)
    disk = base / "world/computercraft/disk/42"
    content = manifest((f.relative_to(disk).as_posix(),f.read_bytes()) for f in disk.rglob("*") if f.is_file())
    (folder / "disk_after.json").write_text(json.dumps(content,indent=2)+"\n")
    build = {f.name:digest(f) for f in [*sorted((base / "mods").glob("*.jar")),base / "startup.lua"]}
    (folder / "build.json").write_text(json.dumps(build,indent=2,sort_keys=True)+"\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collect",nargs=2)
    p.add_argument("--folder",type=Path,default=HERE/"paired")
    args=p.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    with TemporaryDirectory(dir=args.folder.parent) as temp:
        src=args.folder
        if args.collect:
            if src.exists():
                raise FileExistsError(src)
            src=Path(temp)/"paired"
            src.mkdir()
            for n,name in zip((2,3),args.collect,strict=True):
                collect(name,src/str(n))
        report = dict(goal=GOAL, cases=[audit(src/str(n),n) for n in (2,3)])
        if args.collect:
            (src/"summary.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
            src.rename(args.folder)
        else:
            assert read(src/"summary.json")==report
        print(report)
