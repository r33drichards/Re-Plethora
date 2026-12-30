"""Archive the disposable run and audit logged actions against independent server data."""
from collections import Counter
from pathlib import Path
from itertools import groupby
import hashlib
import json
import os
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = ROOT/"deps/tb-onboard"
OUT = HERE/"evidence"
run = os.environ.get("TB_RUN", "")
if run:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}",run):
        raise ValueError("Invalid TB_RUN")
    BASE = BASE/"runs"/run
    OUT = HERE/("evidence-"+run)

def collect():
    OUT.mkdir(exist_ok=True)
    (OUT/"mods").mkdir(exist_ok=True)
    for name in ["neural.jar","trial.jar"]:
        shutil.copyfile(BASE/"mods"/name,OUT/"mods"/name)
    for name in ["TreeSensorUpgrade.java", "fixture.json", "expected.json", "payload.json", "before.json", "after.json",
                 "sensors.jsonl", "state.tsv", "server.log", "gametest.xml", "server.properties"]:
        shutil.copyfile(BASE/name,OUT/name)
    shutil.copyfile(BASE/"world/computercraft/computer/42/onboard.jsonl",OUT/"onboard.jsonl")
    files=[BASE/"mods"/name for name in ["neural.jar","trial.jar","api.jar","cc.jar","gametest.jar"]]
    files.extend([BASE/"startup.lua",HERE/"Onboard.java",BASE/"TreeSensorUpgrade.java"])
    (OUT/"build-hashes.txt").write_text("".join(hashlib.sha256(f.read_bytes()).hexdigest()+"  "+f.name+"\n" for f in files))

def read(name):
    return json.loads((OUT/name).read_text())

def records(name):
    return [json.loads(s) for s in (OUT/name).read_text().splitlines()]

def coords(s):
    return [s['x'],s['y'],s['z']]

def server_states():
    rows=[]
    for line in (OUT/"state.tsv").read_text().splitlines():
        _,_,state=line.split("\t")
        x,y,z=map(int,re.match(r'(-?\d+), (-?\d+), (-?\d+) ',state).groups())
        fuel=int(re.search(r'Fuel:(\d+)',state)[1])
        slot=int(re.search(r'\},Slot:(\d+)\}$',state)[1])+1
        items=[[int(n)+1,kind,int(count)] for n,count,kind in re.findall(r'\{Slot:(\d+)b,count:(\d+),id:"([^"]+)"\}',state)]
        rows.append(([x,y-66,z],fuel,slot,items))
    return [k for k,_ in groupby(rows)]

def verify():
    rows=records("onboard.jsonl")
    stop=rows[-1]
    if stop.get("status") != "stop":
        report=dict(passed=False,last_event=stop,final=read("after.json"))
        (OUT/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
        raise SystemExit("Incomplete episode: "+str(stop))
    mount,loaded,bound=rows[:3]
    predictions=[r for r in rows if r['event']=='prediction']
    results=[r for r in rows if r['event']=='result']
    frames=records("sensors.jsonl")
    fixture,target=read("fixture.json"),read("expected.json")
    before,after=read("before.json"),read("after.json")
    def grid(world):
        return {tuple(coords(b)):b for b in world['blocks']}
    g0,g1=grid(before),grid(after)
    disk=(-1,0,0)
    chest=tuple(fixture['fuelChest'][:3])
    def verify_grid(world,blocks):
        return {p:b['name'].removeprefix('minecraft:') for p,b in world.items() if p!=disk}=={
            (x,y,z):name for x,y,z,name in blocks}
    checks={
        "game_test_reported_success":"ONBOARD VERIFIED=true" in (OUT/"server.log").read_text(),
        "exact_instruction":loaded['goal']==fixture['goal'] and len(loaded['input_ids'])==bound['tokens'],
        "floppy_mounted":mount['capacity']==8388608 and mount['drive']=='left' and
            g0[disk]['inventory']==g1[disk]['inventory']==[dict(name='computercraft:disk',count=1,slot=1)],
        "real_peripherals":set(mount['peripherals']['right']['types'])=={'tree_sensor','neural_accelerator'},
        "initial_terrain":verify_grid(g0,fixture['blocks']),
        "initial_turtle":before['pos']==[0,0,0] and before['inventory']==[] and before['fuel']==fixture['fuel']
            and before['facing']==fixture['facing'],
        "exact_final_terrain":verify_grid(g1,target['blocks']),
        "exact_final_turtle":all(after[k]==target[k] for k in ['fuel','pos','facing','slot'])
            and [[r['slot'],r['name'].removeprefix('minecraft:'),r['count']] for r in after['inventory']]==target['items'],
        "coal_taken":g0[chest]['inventory']==[dict(slot=1,name='minecraft:coal',count=1)] and g1[chest]['inventory']==[],
        "no_loose_items":before['entities']==after['entities']==[],
        "policy_stopped":stop['event']=='finish' and stop['status']=='stop' and predictions[-1]['action']=='stop',
        "all_actions_dispatched_unchanged":len(results)+1==len(predictions) and
            all(r['ok'] and p['action']==r['action'] and p['step']==r['step'] for p,r in zip(predictions,results)),
        "argmax":all(loaded['actions'][p['logits'].index(max(p['logits']))]==p['action'] for p in predictions),
        "fresh_sensors":len(frames)==2*len(predictions),
        "independent_state_match":server_states()==[([0,0,0],fixture['fuel'],1,[])] +
            [(r['pos'],r['fuel'],r['slot'],r['inventory']) for r in results],
    }
    for i,p in enumerate(predictions):
        scan,sense=frames[2*i:2*i+2]
        obs=p['obs']
        x,y,z=obs['pos']
        checks["fresh_sensors"] &= (scan['type']=='scan' and sense['type']=='sense' and
            scan['origin']==sense['origin']==[x,66+y,z] and
            scan['direction']==sense['direction']==obs['facing'] and
            [coords(r)+[r['name']] for r in scan['rows']]==obs['blocks'] and
            [coords(r)+[r['item'],r['count']] for r in sense['rows'] if 'item' in r]==obs['entities'] and
            [coords(r) for r in scan['rows'] if r['name']=='minecraft:chest']==([obs['fuel_chest']] if obs.get('fuel_chest') else []) and
            len(p['features'])==146 and len(p['logits'])==20)
    timing={
        "encoder_bind_ms":bound['bind_ms'],"startup_through_bind_ms":bound['ms'],
        "active_through_stop_ms":stop['active_ms'],"total_through_stop_ms":stop['ms'],
        "last_command_ms_from_start":results[-1]['ms'] if results else None,"world_observation_interval_ms":after['utc_ms']-before['utc_ms'],
        "sensing_ms":sum(p['sensing_ms'] for p in predictions),
        "prediction_ms":sum(p['inference_ms'] for p in predictions),
        "direct_command_ms":sum(r['duration_ms'] for r in results),
    }
    summary=dict(passed=all(checks.values()),goal=loaded["goal"],reserve_aware=loaded["reserve_aware"],checks=checks,timing=timing,capacity=mount['capacity'],tokens=bound['tokens'],
                 decisions=len(predictions),executed=len(results),counts=Counter(p['action'] for p in predictions),
                 off_dock_decisions=sum(not p['mounted'] for p in predictions),final=after,
                 refueling=[r for r in results if r['action'] in ['suckDown','refuel']])
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
    assert summary['passed']

if __name__=='__main__':
    if '--collect' in sys.argv:
        collect()
    verify()
