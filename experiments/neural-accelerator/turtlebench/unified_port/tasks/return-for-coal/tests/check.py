"""Grade the game, on-disk policy decisions and world snapshots inside Harbor."""
import hashlib
import itertools
import math
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET


def digest(obj):
    return hashlib.sha256(json.dumps(obj, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def signatures(data):
    # Compare all input and output values, independent of timing and JSON key order.
    trace = data["onboard.jsonl"]
    choices = [r for r in trace if r["event"] == "prediction"]
    return dict(
        fixture=digest(data["fixture.json"]),
        payload=digest(data["payload.json"]),
        prompt=digest([trace[1][k] for k in ("goal", "actions", "input_ids", "head")]),
        sensors=digest([[r[k] for k in ("type", "direction", "origin", "rows")] for r in data["sensors.jsonl"]]),
        observations=digest([[r[k] for k in ("obs", "features")] for r in choices]),
        world=digest([{k:v for k,v in data[f].items() if k not in ("utc_ms","nbt")}
                      for f in ("before.json","after.json")]))


def positions(text):
    samples = []
    for line in text.splitlines():
        tick, timestamp, state = line.split("\t")
        x,y,z = map(int, re.match(r"(-?\d+), (-?\d+), (-?\d+) ", state).groups())
        fuel = int(re.search(r"Fuel:(\d+)", state)[1])
        slot = int(re.search(r"\},Slot:(\d+)\}$", state)[1]) + 1
        items = [[int(i)+1,name,int(n)] for i,n,name in re.findall(
            r'\{Slot:(\d+)b,count:(\d+),id:"([^"]+)"\}', state)]
        samples.append(([x,y-66,z], fuel, slot, items))
    return [key for key,_ in itertools.groupby(samples)]


def grade(data):
    expected = json.loads(Path(__file__).with_name("expected.json").read_text())
    signatures_now = signatures(data)
    checks = {key: value == expected[key] for key,value in signatures_now.items()}
    xml = ET.fromstring(data["gametest.xml"])
    tests = xml.findall(".//testcase")
    checks["real_gametest"] = (len(tests)==1 and tests[0].get("name")=="onboard.trial" and
                               not list(tests[0]) and data["exit_status"]==0)
    checks["config"] = ("level-seed=20260101" in data["server.properties"].splitlines()
                        and data["mode"].strip()=="v4")
    raw = data["onboard.jsonl"]
    decisions = [r for r in raw if r["event"]=="prediction"]
    actions = [r for r in raw if r["event"]=="result"]
    stop = raw[-1]
    checks["mount"] = (raw[0]["capacity"] == 8388608 and raw[0]["drive"] == "left" and
        set(raw[0]["peripherals"]["right"]["types"]) == {"neural_accelerator", "tree_sensor"})
    checks["v4_disk"] = (data["startup_sha256"] == expected["startup_sha256"]
        and data["payload.json"] == data["disk_after"] and raw[1]["head"] == "TBHEAD04")
    checks["shape"] = (len(decisions) == len(expected["logits"]) and
        all(len(p["features"]) == 197 and len(p["logits"]) == 20 for p in decisions))
    # Independent V4 CPU prediction on matched, frozen input frames.
    error = max((abs(z-v) for p,v4 in zip(decisions,expected["logits"])
                 for z,v in zip(p["logits"],v4)),default=None)
    checks["v4_logits"] = (error is not None and error < 0.01 and checks["shape"] and
        all(all(math.isfinite(x) for x in p["logits"]) and p["action"] == raw[1]["actions"][v.index(max(v))]
            for p,v in zip(decisions, expected["logits"])))
    checks["actions"] = (len(actions)==46 and len(decisions)==47 and
        all(r["ok"] and (r["step"],r["action"])==(p["step"],p["action"])
            for p,r in zip(decisions,actions)) and
        all(raw[1]["actions"][p["logits"].index(max(p["logits"]))]==p["action"] for p in decisions)
        and decisions[-1]["action"]=="stop" and stop["status"]=="stop")
    checks["server_transitions"] = positions(data["state.tsv"])==[([0,0,0],11,1,[])]+[
        (r["pos"],r["fuel"],r["slot"],r["inventory"]) for r in actions]
    checks["coal"] = [(r["pos"],r["fuel"]) for r in actions if r["action"] in ("suckDown","refuel")]==[
        ([0,0,8],1),([0,0,8],81)]
    final = data["after.json"]
    checks["finish"] = (final["pos"]==[0,0,-12] and final["fuel"]==61 and not final["entities"] and
        final["inventory"]==[dict(slot=1,name="minecraft:raw_iron",count=12)] and
        [b.get("inventory") for b in final["blocks"] if b["name"]=="minecraft:chest"]==[[]])
    return dict(run=data["run"],checks=checks,passed=all(checks.values()),elapsed_ms=stop["ms"],
                checkpoint_sha256=expected["checkpoint_sha256"],max_cpu_logit_error=error,
                decisions=len(decisions),detached=sum(not d["mounted"] for d in decisions),
                bind_ms=raw[2]["bind_ms"],inference_ms=sum(d["inference_ms"] for d in decisions),
                sensing_ms=sum(p["sensing_ms"] for p in decisions),actions=len(actions))


if __name__=="__main__":
    out = Path(sys.argv[2])
    result = grade(json.loads(Path(sys.argv[1]).read_text()))
    (out/"checks.json").write_text(json.dumps(result,indent=2)+"\n")
    (out/"reward.json").write_text(json.dumps({"reward":float(result["passed"])}))
    print(json.dumps(result))
