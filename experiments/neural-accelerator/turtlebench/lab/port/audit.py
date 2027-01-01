"""Verify all three standalone GameTests. Keep valid failures alongside passes."""
import argparse
from itertools import groupby
import json
import math
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from ...world import ACTIONS
from ...unified_port.check import bare
from ...v8.port import pair
from ...v8.port.audit import HISTORICAL, coords, lines, save, server_states, verify_trace
from ...v8.spatial import JOBS
from ..policy import Policy
from .export import CAPACITY, FIXTURE, HERE, LAB, ROOT, WEIGHTS, digest, files, manifest, read

CASES = ("fuel", "pair2", "pair3")
EVIDENCE = HERE / "evidence"


def snapshot(path):
    return {k:v for k,v in read(path).items() if k not in ("utc_ms", "nbt")}


def check_install(folder, count, fixture):
    reference = pair.HERE / ("paired/" + str(count) if count else "evidence")
    if count:
        assert (reference/"Onboard.java").read_text() == pair.source()
    build = read(folder/"build.json")
    assert build == read(reference/"build.json")
    assert build["startup.lua"] == digest(pair.HERE/"startup.lua")
    assert build["trial.jar"] == digest(reference/"trial.jar")
    assert build["neural.jar"] == digest(ROOT/"turtlebench/speed/mods/neural.jar")
    assert read(folder/"fixture.json") == fixture
    assert snapshot(folder/"before.json") == snapshot(reference/"before.json")
    payload = dict(files())
    payload["goal.txt"] = fixture["goal"].encode()
    contents = manifest(payload.items())
    assert read(folder/"payload.json") == contents == read(folder/"disk_after.json")
    dirs = {p for row in contents for p in Path(row["path"]).parents if p != Path(".")}
    charged = sum(max(500, row["bytes"]) for row in contents) + 500*len(dirs)
    assert "level-seed=20260101" in (folder/"server.properties").read_text().splitlines()
    return charged


def state(row, inventory):
    items = [[r["slot"],r["name"],r["count"]] if isinstance(r,dict) else r for r in row[inventory]]
    return row["pos"], row["facing"], row["fuel"], row["slot"], items


def check_commands(folder, steps, calls, finish, start, end):
    stopped = finish["status"] == "stop"
    assert finish["event"] == "finish" and steps and len(steps) == len(calls)+int(stopped)
    assert steps[0]["mounted"] and all(s["event"]=="prediction" for s in steps)
    assert all(c["event"]=="result" for c in calls)
    if stopped:
        assert finish["commands"] == len(calls) and steps[-1]["action"] == "stop"
        assert state(finish | dict(slot=end["slot"]),"inventory") == state(end,"inventory")
        assert all(c["ok"] for c in calls)
    else:
        assert finish["status"] == "failure" and all(c["ok"] for c in calls[:-1])
        assert not calls[-1]["ok"] and calls[-1]["detail"] in finish["reason"]
    frames = lines(folder/"sensors.jsonl")
    assert len(frames) == 2*len(steps)
    history = [state(start,"inventory")]
    for i, s in enumerate(steps):
        obs, scores = s["obs"], s["logits"]
        assert s["step"] == i+1 and s["commit"] == steps[0]["commit"]
        assert state(obs,"items") == history[-1]
        assert obs["previous"] == (calls[i-1]["action"] if i else "start")
        assert len(scores) == len(ACTIONS) and all(map(math.isfinite,scores))
        peak = max(scores)
        assert ACTIONS[scores.index(peak)] == s["action"]
        assert abs(s["confidence"] - 1/sum(math.exp(x-peak) for x in scores)) < 1e-5
        scan, sense = frames[2*i:2*i+2]
        x,y,z = obs["pos"]
        assert scan["type"] == "scan" and sense["type"] == "sense"
        assert scan["origin"] == sense["origin"] == [x,66+y,z]
        assert scan["direction"] == sense["direction"] == obs["facing"]
        assert [coords(r)+[r["name"]] for r in scan["rows"]] == obs["blocks"]
        assert [coords(r)+[r["item"],r["count"]] for r in sense["rows"] if "item" in r] == obs["entities"]
        if i < len(calls):
            c = calls[i]
            assert c["step"] == i+1 and c["action"] == s["action"] != "stop"
            assert c["end_ms"]-c["start_ms"] == c["duration_ms"]
            history.append(state(c,"inventory"))
    assert [k for k,_ in groupby(history)] == server_states(folder/"state.tsv")
    assert state(end,"inventory") == history[-1]
    return stopped


def replay(model, goal, steps):
    model.reset()
    errors, matches = [], 0
    for s in steps:
        logits = model.logits([(goal,bare(s["obs"]))])[0].tolist()
        commit = s["commit"]
        assert commit["route"] == model.details["route"]
        assert commit.get("job") == model.job and commit.get("branch") == model.details["branch"]
        if model.details["method"] == "program":
            assert commit["method"] == "program" and commit["values"] == list(model.details["values"])
        matches += ACTIONS[logits.index(max(logits))] == s["action"]
        errors.append(max(abs(a-b) for a,b in zip(logits,s["logits"],strict=True)))
    # The general route binds the in-game TACT embedding, not Python's embedding.
    if model.job is not None:
        assert max(errors) < .001 and matches == len(steps)
    return dict(argmax_matches=matches, max_logit_error=max(errors))


def audit(folder, case, model):
    count = int(case[-1]) if case != "fuel" else None
    fixture = pair.fixture(count) if count else read(FIXTURE)
    charged = check_install(folder,count,fixture)
    trace = lines(folder/"onboard.jsonl")
    mount, loaded, bound = trace[:3]
    assert [r["event"] for r in trace[:3]] == ["mount","loaded","bound"]
    assert mount["capacity"] == CAPACITY and mount["free"] == CAPACITY-charged > 0
    assert mount["drive"] == "left"
    assert set(mount["peripherals"]["right"]["types"]) == {"tree_sensor","neural_accelerator"}
    assert loaded["head"] == "V8" and loaded["goal"] == fixture["goal"] and loaded["actions"] == ACTIONS
    assert len(loaded["input_ids"]) == bound["tokens"]
    steps, calls, finish = trace[3:-1:2], trace[4:-1:2], trace[-1]
    start, end = (snapshot(folder/f"{tag}.json") for tag in ("before","after"))
    stopped = check_commands(folder,steps,calls,finish,start,end)
    parity = replay(model,loaded["goal"],steps)
    if count:
        assert loaded["input_ids"] == lines(pair.HERE/f"paired/{count}/onboard.jsonl")[1]["input_ids"]
        assert sum(b[3]=="minecraft:gold_block" for b in steps[0]["obs"]["blocks"]) == count
        target = "dig front" if count>2 else "dig above"
        remove = [0,0,-1] if count>2 else [0,1,0]
        expected = start | dict(inventory=[dict(slot=1,name="minecraft:raw_iron",count=1)],
                                blocks=[b for b in start["blocks"] if coords(b)!=remove])
    else:
        target = "fuel return"
        expected = snapshot(HISTORICAL/"after.json")
        assert loaded["input_ids"] == lines(HISTORICAL/"onboard.jsonl")[1]["input_ids"]
    passed = stopped and end == expected
    if passed and not count:
        verify_trace(folder,fixture,steps,calls)
    test, = ElementTree.parse(folder/"gametest.xml").findall(".//testcase")
    assert test.get("name") == "onboard.trial" and (not list(test)) == passed
    assert f"ONBOARD VERIFIED={str(passed).lower()}" in (folder/"server.log").read_text()
    assert (int((folder/"exit.txt").read_text()) == 0) == passed
    return dict(case=case, goal=loaded["goal"], passed=passed, reason=finish.get("reason"),
                target=target, selected=JOBS[model.job] if model.job is not None else None,
                commit=steps[0]["commit"], decisions=len(steps), commands=len(calls),
                actions=[s["action"] for s in steps], replay=parity,
                off_dock_decisions=sum(not s["mounted"] for s in steps),
                final={k:end[k] for k in ("pos","fuel","facing","inventory")},
                capacity=mount["capacity"], free=mount["free"], charged=charged,
                internal_capacity=mount["internal_capacity"], tokens=bound["tokens"],
                timing=dict(elapsed_ms=finish["ms"], active_ms=finish.get("active_ms"),
                            bind_ms=bound["bind_ms"], startup_through_bind_ms=bound["ms"],
                            sensing_ms=sum(s["sensing_ms"] for s in steps),
                            inference_ms=sum(s["inference_ms"] for s in steps),
                            command_ms=sum(c["duration_ms"] for c in calls)))


def collect(name, folder):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}",name):
        raise ValueError("Invalid GameTest run name")
    base = ROOT/"deps"/("lab-onboard-"+name)
    assert (base/"case.txt").read_text().strip() == folder.name
    cc = base/"world/computercraft"
    turtle, disk = cc/"computer/42", cc/"disk/42"
    assert digest(turtle/"startup.lua") == digest(base/"startup.lua")
    assert (turtle/"done").exists() != (turtle/"failed").exists()
    folder.mkdir()
    for path in ("fixture.json","payload.json","before.json","after.json","sensors.jsonl",
                 "state.tsv","server.log","gametest.xml","server.properties","exit.txt"):
        shutil.copyfile(base/path,folder/path)
    shutil.copyfile(turtle/"onboard.jsonl",folder/"onboard.jsonl")
    mods = list((base/"mods").glob("*.jar"))
    save(folder/"build.json",{f.name:digest(f) for f in [*mods,base/"startup.lua"]})
    save(folder/"disk_after.json",manifest((p.relative_to(disk).as_posix(),p.read_bytes())
                                           for p in disk.rglob("*") if p.is_file()))


def report(folder):
    model = Policy()
    return dict(checkpoint_sha256=digest(WEIGHTS), freeze_sha256=digest(LAB/"freeze.json"),
                note="Standalone CC GameTests, excluded from Harbor. The V8 head label is a "
                     "constant in the reused startup.lua. Disk hashes identify the lab policy.",
                cases=[audit(folder/case,case,model) for case in CASES])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collect",nargs=3,metavar=("FUEL","GOLD2","GOLD3"))
    p.add_argument("--folder",type=Path,default=EVIDENCE)
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    if args.collect:
        if args.folder.exists():
            raise FileExistsError(args.folder)
        with TemporaryDirectory(dir=args.folder.parent) as tmp:
            stage = Path(tmp)/"evidence"
            stage.mkdir()
            for name, case in zip(args.collect,CASES,strict=True):
                collect(name,stage/case)
            data = report(stage)
            save(stage/"summary.json",data)
            stage.rename(args.folder)
    else:
        data = report(args.folder)
        expected = read(args.folder/"summary.json")
        # CPU kernels can change replay scores in the last few digits.
        for actual, saved in zip(data["cases"],expected["cases"],strict=True):
            measured = actual["replay"]["max_logit_error"]
            archived = saved["replay"]["max_logit_error"]
            assert math.isclose(measured,archived,abs_tol=.001)
            saved["replay"]["max_logit_error"] = measured
        assert expected == data
    print(json.dumps(data,indent=2))
