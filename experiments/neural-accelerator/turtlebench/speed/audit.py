"""Retain the original onboard audit, then compare each decision to stock V3."""
from pathlib import Path
import csv
import gzip
import hashlib
import json
import statistics
import struct
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from turtlebench.onboard import verify as onboard

def load(where, name):
    return json.loads((where/name).read_text())

def lines(where, name):
    return [json.loads(line) for line in (where/name).read_text().splitlines()]

def save(path, value):
    path.write_text(json.dumps(value,indent=2)+"\n")

def world_seed(path):
    # Vanilla TAG_Long "seed" from GameTest LevelData, big endian.
    stream=gzip.decompress((path/'level.dat').read_bytes())
    values=re.findall(rb'\x04\x00\x04seed(.{8})',stream,re.S)
    if len(values)!=1: raise ValueError("Expected exactly one TAG_Long seed")
    return struct.unpack(">q",values[0])[0]

def distribution(xs):
    values=sorted(xs)
    return dict(total=sum(xs),mean=statistics.fmean(xs),median=statistics.median(xs),
        p95=values[(95*len(xs)-1)//100],minimum=min(xs),maximum=max(xs))

def profile(path):
    rows=lines(path,'onboard.jsonl')
    predictions=[row for row in rows if row['event']=='prediction']
    actions={row['step']:row for row in rows if row['event']=='result'}
    frames=lines(path,'sensors.jsonl')
    details=[]
    for i,p in enumerate(predictions):
        step=p['step']
        scan,sense=frames[2*i:2*i+2]
        part=dict(step=step,action=p['action'],sensing_ms=p['sensing_ms'],
            inference_ms=p['inference_ms'],command_ms=actions[step]['duration_ms'] if step in actions else None,
            scan_to_sense_ms=sense['utc_ms']-scan['utc_ms'],blocks=len(scan['rows']),entities=len(sense['rows']))
        ss=p.get('sensor_stats',{})
        for key,value in ss.items():
            if key.endswith('_ns'):
                part[key[:-3]+'_ms']=value/1e6
            else:
                part[key]=value
        if ss:
            part['non_java_roundtrip_ms']=ss['roundtrip_ms']-part['java_total_ms']
            part['other_observation_ms']=part['sensing_ms']-ss['roundtrip_ms']
        details.append(part)
    columns=['step','action']+sorted(set(details[0])-{'step','action'})
    with (path/'steps.csv').open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=columns)
        writer.writeheader()
        writer.writerows(details)
    summary=load(path,'summary.json')
    summary['benchmark']=dict(mode=(path/'mode').read_text().strip(),case="fuel-return/test/0",
        world_seed=world_seed(path),configured_level_seed=20260101,
        fixture_sha256=hashlib.sha256((path/'fixture.json').read_bytes()).hexdigest(),
        payload_sha256=hashlib.sha256((path/'payload.json').read_bytes()).hexdigest())
    save(path/'summary.json',summary)
    stats={k:distribution([r[k] for r in details if r[k] is not None]) for k in columns[2:]}
    save(path/'profile.json',stats)

def compare(path, stock):
    a,b = (load(folder,'summary.json') for folder in (stock,path))
    sa,sb = (lines(folder,'onboard.jsonl') for folder in (stock,path))
    def predictions(rows):
        return [row for row in rows if row["event"]=="prediction"]
    def same(key):
        return [p[key] for p in predictions(sa)]==[p[key] for p in predictions(sb)]
    def frames(folder):
        return [{key:r[key] for key in ['type','origin','direction','rows']} for r in lines(folder,'sensors.jsonl')]
    def world(folder,filename):
        return {k:v for k,v in load(folder,filename).items() if k not in ('utc_ms','nbt')}
    def seed(folder):
        return next(line for line in (folder/'server.properties').read_text().splitlines() if line.startswith('level-seed='))
    parity=dict(
        original_audits_pass=all(x["passed"] and len(x["checks"])==15 and all(x["checks"].values()) for x in [a,b]),
        same_goal=a["goal"]==b["goal"]==sa[1]["goal"]==sb[1]["goal"],same_ids=sa[1]["input_ids"]==sb[1]["input_ids"],
        same_fixture=load(stock,'fixture.json')==load(path,'fixture.json'),
        same_seed=seed(stock)==seed(path)=='level-seed=20260101' and world_seed(stock)==world_seed(path)==0,
        same_payload=load(stock,'payload.json')==load(path,'payload.json'),
        same_initial=world(stock,'before.json')==world(path,'before.json'),
        same_decisions=same("action"),same_observations=same("obs"),same_features=same("features"),
        same_logits=same("logits"),same_confidences=same("confidence"),same_sensor_rows=frames(stock)==frames(path),
        same_final=world(stock,'after.json')==world(path,'after.json'))
    base,fast=a['timing'],b['timing']
    ratios={k:base[k]/v for k,v in fast.items() if v}
    report=dict(passed=all(parity.values()),**parity,decisions=b["decisions"],speedup=ratios['total_through_stop_ms'],
        sensing_speedup=ratios['sensing_ms'],active_speedup=ratios['active_through_stop_ms'],
        baseline=base,fast=fast)
    save(path/'comparison.json',report)
    print(json.dumps(report,indent=2))
    if not report['passed']:
        raise SystemExit('Trace parity check failed')

def run(name, collect):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,62}',name):
        raise SystemExit('Invalid run ID')
    onboard.BASE=base=ROOT/'deps/tb-speed'/name
    onboard.OUT=out=HERE/'results'/name
    if collect:
        out.parent.mkdir(exist_ok=True)
        if out.exists():
            raise SystemExit('Evidence already archived. Omit --collect to audit it offline.')
        onboard.collect()
        if (base/'stock-id').exists(): shutil.copyfile(base/'stock-id',out/'stock-id')
        shutil.copyfile(base/'world/level.dat',out/'level.dat')
        for filename in ['mode','startup.lua']:
            shutil.copyfile(base/filename,out/filename)
    onboard.verify()
    profile(out)
    if (out/'mode').read_text().strip()=='fast':
        stock=(out/'stock-id').read_text().strip() if (out/'stock-id').exists() else 'baseline'
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,62}',stock):
            raise SystemExit('Invalid stock run ID')
        if (HERE/'results'/stock/'mode').read_text().strip()!='stock':
            raise SystemExit('Reference must be a stock run')
        compare(out,HERE/'results'/stock)

if __name__=='__main__':
    run(sys.argv[1], '--collect' in sys.argv)
