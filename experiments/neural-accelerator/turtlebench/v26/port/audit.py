"""Verify the four V26 or challenger GameTests. Keep valid failures alongside passes."""
import argparse
import json
import math
from pathlib import Path
from statistics import median
import re
import shutil
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from ...world import ACTIONS
from ...unified_port.check import bare
from ...v8.port import pair
from ...v8.port.audit import coords, lines, save
from ...lab.port.audit import check_commands, snapshot
from ...v8.spatial import JOBS
from ..policy import Policy
from .export import (
    CAPACITY, CASES, FREEZE, HERE, ROOT, WEIGHTS, CHALLENGER_WEIGHTS, evidence, digest, files, manifest, read, specification,
)


def check_install(folder, count, fixture, challenger):
    reference = pair.HERE / "paired" / str(count)
    build = read(folder/"build.json")
    assert build == read(reference/"build.json") | {"trial.jar":digest(HERE/"trial.jar")}
    assert build["startup.lua"] == digest(pair.HERE/"startup.lua")
    assert build["neural.jar"] == digest(ROOT/"turtlebench/speed/mods/neural.jar")
    assert read(folder/"fixture.json") == fixture
    original = snapshot(reference/"before.json")
    extra = [dict(x=x,y=y,z=z,name="minecraft:"+n,state="Block{minecraft:"+n+"}")
             for x,y,z,n in fixture["blocks"] if z==-5]
    assert len(extra) == 5
    original["blocks"] = extra + original["blocks"]
    assert snapshot(folder/"before.json") == original
    payload = dict(files(challenger=challenger))
    payload["goal.txt"] = fixture["goal"].encode()
    contents = manifest(payload.items())
    assert read(folder/"payload.json") == contents == read(folder/"disk_after.json")
    dirs = {p for row in contents for p in Path(row["path"]).parents if p != Path(".")}
    charged = sum(max(500, row["bytes"]) for row in contents) + 500*len(dirs)
    assert "level-seed=20260101" in (folder/"server.properties").read_text().splitlines()
    return charged


def replay(model, goal, steps):
    model.reset()
    errors, matches, slots = [], 0, []
    for s in steps:
        logits = model.logits([(goal,bare(s["obs"]))])[0].tolist()
        commit = s["commit"]
        assert commit["route"] == model.details["route"]
        assert commit.get("job") == (None if model.job == -1 else model.job)
        assert commit.get("branch") == model.details["branch"]
        assert commit.get("reason") == model.details.get("reason")
        assert commit.get("method", "v8") == model.details["method"]
        if model.details["method"] in ("slots", "spatial", "bound", "framed", "math"):
            assert commit["values"] == list(model.details["values"])
            program = model.details["program"]
            assert all(commit[k] == program[k] for k in ("true_job", "false_job"))
            if model.details["method"] in ("spatial", "bound", "framed", "math"):
                assert commit["relation"] == program["relation"]
                assert commit["operands"] == program["operands"]
                assert commit["counts"] == model.details["counts"]
            if model.details["method"] == "math":
                assert commit["operators"] == program["operators"]
            if model.details["method"] in ("framed", "math"):
                for key in ("span","regions","goals"):
                    assert commit[key] == program[key]
                assert commit["objective"] == model.details["objective"]
            for a, b in zip(commit["slot_logits"], program["slot_logits"], strict=True):
                slots.extend(abs(x-y) for x,y in zip(a,b,strict=True))
        matches += ACTIONS[logits.index(max(logits))] == s["action"]
        errors.append(max(abs(a-b) for a,b in zip(logits,s["logits"],strict=True)))
    # The general route binds the in-game TACT embedding, not Python's embedding.
    if model.job is not None:
        assert max(errors) < .001 and matches == len(steps)
    assert max(slots, default=0) < .001
    return dict(argmax_matches=matches, max_logit_error=max(errors), max_slot_error=max(slots, default=None))


def audit(folder, case, model, challenger):
    assert (folder/"case.txt").read_text().strip() == case
    count = int(case[-1])
    fixture = specification(case)
    charged = check_install(folder,count,fixture,challenger)
    trace = lines(folder/"onboard.jsonl")
    mount, loaded, bound = trace[:3]
    assert [r["event"] for r in trace[:3]] == ["mount","loaded","bound"]
    assert mount["capacity"] == CAPACITY and mount["free"] == CAPACITY-charged > 0
    assert mount["drive"] == "left"
    assert set(mount["peripherals"]["right"]["types"]) == {"tree_sensor","neural_accelerator"}
    assert loaded["head"] == "V8" and loaded["goal"] == fixture["goal"] and loaded["actions"] == ACTIONS
    assert len(loaded["input_ids"]) == bound["tokens"]
    assert loaded["input_ids"] == list(model.parent.engine.tokenizer.request(loaded["goal"]))[:256]
    steps, calls, finish = trace[3:-1:2], trace[4:-1:2], trace[-1]
    start, end = (snapshot(folder/f"{tag}.json") for tag in ("before","after"))
    stopped = check_commands(folder,steps,calls,finish,start,end)
    parity = replay(model,loaded["goal"],steps)
    panel = [(x,z) for x,y,z,name in steps[0]["obs"]["blocks"]
             if name=="minecraft:gold_block" and y==0]
    assert len(panel) == 3 and sum(z==-4 for x,z in panel) == count
    if case.startswith("product"):
        target = "dig front" if count>2 else "dig above"
        remove = [0,0,-1] if count>2 else [0,1,0]
        expected = start | dict(inventory=[dict(slot=1,name="minecraft:raw_iron",count=1)],
                                blocks=[b for b in start["blocks"] if coords(b)!=remove])
    else:
        target = "stop"
        expected = start
    passed = stopped and end == expected
    if target == "stop" and passed:
        assert not calls and steps[0]["action"] == "stop"
    test, = ElementTree.parse(folder/"gametest.xml").findall(".//testcase")
    assert test.get("name") == "onboard.trial" and (not list(test)) == passed
    assert f"ONBOARD VERIFIED={str(passed).lower()}" in (folder/"server.log").read_text()
    assert (int((folder/"exit.txt").read_text()) == 0) == passed
    for step in steps:
        stats=step["sensor_stats"]
        assert sum(stats[k+"_ns"] for k in ("blocks","entities","floor","trace")) == stats["java_total_ns"]
        assert 0 <= stats["roundtrip_ms"] <= step["sensing_ms"]
    return dict(case=case, goal=loaded["goal"], passed=passed, reason=finish.get("reason"),
                target=target, selected=("stop" if model.job == -1 else
                                         JOBS[model.job] if model.job is not None else None),
                commit=steps[0]["commit"], decisions=len(steps), commands=len(calls),
                actions=[s["action"] for s in steps], replay=parity,
                off_dock_decisions=sum(not s["mounted"] for s in steps),
                final={k:end[k] for k in ("pos","fuel","facing","inventory")},
                capacity=mount["capacity"], free=mount["free"], charged=charged,
                internal_capacity=mount["internal_capacity"], tokens=bound["tokens"],
                timing=dict(elapsed_ms=finish["ms"], active_ms=finish.get("active_ms"),
                            bind_ms=bound["bind_ms"], startup_through_bind_ms=bound["ms"],
                            sensing_ms=sum(s["sensing_ms"] for s in steps),
                            median_sensing_ms=median(s["sensing_ms"] for s in steps),
                            peak_sensing_ms=max(s["sensing_ms"] for s in steps),
                            roundtrip_ms=sum(s["sensor_stats"]["roundtrip_ms"] for s in steps),
                            java_sensor_ns=sum(s["sensor_stats"]["java_total_ns"] for s in steps),
                            inference_ms=sum(s["inference_ms"] for s in steps),
                            first_inference_ms=steps[0]["inference_ms"],
                            median_next_inference_ms=(median(s["inference_ms"] for s in steps[1:])
                                                      if len(steps)>1 else None),
                            command_ms=sum(c["duration_ms"] for c in calls)))


def collect(name, folder, *, preflight=False):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}",name):
        raise ValueError("Invalid GameTest run name")
    base = ROOT/"deps"/("v26-onboard-"+name)
    assert (base/"case.txt").read_text().strip() == folder.name
    cc = base/"world/computercraft"
    turtle, disk = cc/"computer/42", cc/"disk/42"
    assert digest(turtle/"startup.lua") == digest(base/"startup.lua")
    assert (turtle/"done").exists() != (turtle/"failed").exists()
    folder.mkdir()
    if preflight:
        assert not (base/"sensors.jsonl").exists()
        shutil.copyfile(turtle/"failed", folder/"failed")
    else:
        shutil.copyfile(base/"sensors.jsonl", folder/"sensors.jsonl")
    for path in ("case.txt","fixture.json","payload.json","before.json","after.json",
                 "state.tsv","server.log","gametest.xml","server.properties","exit.txt"):
        shutil.copyfile(base/path,folder/path)
    shutil.copyfile(turtle/"onboard.jsonl",folder/"onboard.jsonl")
    mods = list((base/"mods").glob("*.jar"))
    save(folder/"build.json",{f.name:digest(f) for f in [*mods,base/"startup.lua"]})
    save(folder/"disk_after.json",manifest((p.relative_to(disk).as_posix(),p.read_bytes())
                                           for p in disk.rglob("*") if p.is_file()))


def report(folder, challenger):
    weights = CHALLENGER_WEIGHTS if challenger else WEIGHTS
    model = Policy(weights=weights)
    cases = [audit(folder / case, case, model, challenger) for case in CASES]
    for a, b in [(0, 2), (1, 3)]:
        assert snapshot(folder / CASES[a] / "before.json") == snapshot(folder / CASES[b] / "before.json")
    pairs = [(0, 1), (2, 3)]
    for a, b in pairs:
        assert cases[a]["goal"] == cases[b]["goal"]
        for key in ("span","regions","goals","operands","operators","relation","true_job","false_job","reason"):
            assert cases[a]["commit"].get(key) == cases[b]["commit"].get(key)
        assert cases[a]["commit"].get("slot_logits") == cases[b]["commit"].get("slot_logits")
    return dict(checkpoint_sha256=digest(weights), freeze_sha256=digest(FREEZE),
                fixture_source_sha256=digest(HERE/"Onboard.java"), fixture_jar_sha256=digest(HERE/"trial.jar"),
                note="Standalone CC GameTests, excluded from Harbor. The V8 head label is a "
                     "constant in the reused startup.lua. Disk hashes identify the policy.",
                cases=cases)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collect", nargs="+", metavar="RUN")
    p.add_argument("--challenger", action="store_true")
    p.add_argument("--folder",type=Path)
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    if not args.folder:
        args.folder = evidence(args.challenger)
    if args.collect:
        if len(args.collect) != len(CASES):
            p.error("Provide one run name per case in this order: " + ", ".join(CASES))
        if args.folder.exists():
            raise FileExistsError(args.folder)
        with TemporaryDirectory(dir=args.folder.parent) as tmp:
            stage = Path(tmp)/"evidence"
            stage.mkdir()
            for name, case in zip(args.collect,CASES,strict=True):
                collect(name,stage/case)
            data = report(stage, args.challenger)
            save(stage/"summary.json",data)
            stage.rename(args.folder)
    else:
        data = report(args.folder, args.challenger)
        expected = read(args.folder/"summary.json")
        # CPU kernels can change replay scores in the last few digits.
        for actual, saved in zip(data["cases"],expected["cases"],strict=True):
            for key in ("max_logit_error", "max_slot_error"):
                measured, archived = actual["replay"][key], saved["replay"][key]
                if measured is not None:
                    assert math.isclose(measured, archived, abs_tol=.001)
                    saved["replay"][key] = measured
        assert expected == data
    print(json.dumps(data,indent=2))
