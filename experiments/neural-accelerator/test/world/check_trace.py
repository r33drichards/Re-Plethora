"""Match the raw CC commands and raw peripheral returns to the turtle's higher-level events."""
from pathlib import Path
from collections import Counter
import csv, json, sys
root=Path(sys.argv[1] if len(sys.argv)>1 else 'evidence/traced')
def load(name):
    return [json.loads(x) for x in (root/name).read_text().splitlines()]
events=load('harvest.log')
actions=load('commands.jsonl')
readings=load('sensors.jsonl')
start=events[0]['utc_ms']
finish=events[-1]
assert finish['status']=='PASS'
counts=Counter()
failures=Counter()
movement={'forward','back','up','down'}
turns={'turnLeft','turnRight'}
dig={'dig','digUp','digDown'}
tree=set(finish['initial'])
observed=[r for r in events if r['event'] in ('scan','sense')]
raw=[]
for i,(sensor,event) in enumerate(zip(readings,observed,strict=True),1):
    assert sensor['type']==event['event']
    assert sensor['origin']==[a+b for a,b in zip(event['pos'],[0,66,0])]
    assert sensor['direction']==('south','west','north','east')[event['dir']]
    if sensor['type']=='scan':
        assert Counter(r['name'] for r in sensor['rows'] if r['name'] in tree)==event['blocks']
        assert sum(r['name']=='minecraft:chest' for r in sensor['rows'])==event['chests']
    else:
        assert Counter(r['name'] for r in sensor['rows'])==event['entities']
        assert sum(r.get('count',0) for r in sensor['rows'])==event['items']
    for r in sensor['rows']:
        raw.append([i,sensor['utc_ms']-start,sensor['type'],*sensor['origin'],sensor['direction'],
                    r['name'],r['x'],r['y'],r['z'],r.get('item'),r.get('count')])
with (root/'sensors.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('line elapsed_ms type world_x world_y world_z facing name dx dy dz item count'.split())
    w.writerows(raw)
motion=iter(r for r in events if r['event'] in ('move','turn','dig','suck'))
pos=[0,0,0]
heading=0
with (root/'commands.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('seq start_ms end_ms method args ok result fuel slot x_after y_after z_after facing_after'.split())
    for seq,call in enumerate(actions,1):
        name=call['command']
        assert seq==call['seq']
        if call['ok']:
            counts[name]+=1
        else:
            failures[name]+=1
        if call['ok'] and name in movement|turns|dig|{'suckDown'}:
            event=next(motion)
            if name in turns:
                heading=(heading+(1 if name=='turnRight' else -1))%4
                assert event['event']=='turn'
            elif name in movement:
                d=(1 if name=='forward' else -1) if name in ('forward','back') else 0
                pos[0]+=(0,-1,0,1)[heading]*d
                pos[1]+={'up':1,'down':-1}.get(name,0)
                pos[2]+=(1,0,-1,0)[heading]*d
                assert event['event']=='move'
            elif name in dig:
                assert event['event']=='dig'
                assert event['target'][1]-pos[1]=={'digUp':1,'digDown':-1}.get(name,0)
            else:
                assert event['event']=='suck'
            assert pos==event['pos'] and heading==event['dir']
        w.writerow([seq,call['start_ms']-start,call['end_ms']-start,name,json.dumps(call['args']),call['ok'],
                    json.dumps(call.get('detail'),separators=(',',':')),call['fuel'],call['slot'],*pos,
                    ('south','west','north','east')[heading]])
assert next(motion,None) is None and pos==[0,0,0] and heading==0
assert counts['dropDown']==len(finish['items']) and counts['suckDown']>=1
summary=dict(pass_trace=True,commands=len(actions),successes=counts,unsuccessful=failures,
    sensor_calls=Counter(r['type'] for r in readings),sensor_rows=len(raw),
    elapsed_ms=finish['delivery_ms'],items=finish['items'])
(root/'audit'/'raw-check.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
