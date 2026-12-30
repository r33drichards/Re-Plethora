"""Index successful primitive actions by prior evidence in a traced GameTest run.

All line numbers are 1-based. The feature fields use past data only. These
are demonstration references, not synthesized per-action scans or game states.
"""
import json, csv, collections
from pathlib import Path
base=Path('evidence/traced')
def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]
calls=load(base/'commands.jsonl')
frames=load(base/'sensors.jsonl')
raw=load(Path('evidence/primitive/primitive.log'))
other=load(Path('evidence/primitive/sensors.jsonl'))
log=load(base/'harvest.log')
assert log[-1]['status']=='PASS'
assert json.loads((base/'audit/raw-check.json').read_text())['pass_trace']
def canonical(frame):
    return frame['type'],frame['origin'],frame['direction'],sorted(json.dumps(r,sort_keys=True) for r in frame['rows'])
assert [canonical(f) for f in frames[:2]]==[canonical(f) for f in other[:2]]
assert all(a['utc_ms']<=b['utc_ms'] for a,b in zip(frames,frames[1:]))
with (base/'commands.csv').open() as stream:
    pose=list(csv.DictReader(stream))
names={t.split('(')[0] for t in next(x for x in raw if x['event']=='bound')['schema'].splitlines()[1:]}
last={}
ptr=0
previous=None
examples=[]
history=[]
indices={}
for k,(r,after) in enumerate(zip(calls,pose,strict=True)):
    assert r['seq']==int(after['seq'])==k+1
    t=r['start_ms']
    while ptr<len(frames) and frames[ptr]['utc_ms']<t:
        typ=frames[ptr]['type']
        last[typ]=ptr
        indices[typ]=len(examples)
        ptr+=1
    if k:
        assert calls[k-1]['end_ms']<=t
    if r['command'] in names and r['ok']:
        refs={kind:{'line':i+1,'age_ms':t-frames[i]['utc_ms'],'actions_since':len(examples)-indices[kind]}
              for kind,i in last.items()}
        assert refs.keys()=={'scan','sense'}
        if previous:
            pos=[int(previous[c+'_after']) for c in 'xyz']
            facing=previous['facing_after']
            fuel,slot=int(previous['fuel']),int(previous['slot'])
        else:
            pos,facing,fuel,slot=[0,0,0],'south',log[0]['fuel'],1
        target=[dict(name=r['command'],arguments={'slot':r['args'][0]} if r['command']=='select' else {})]
        x=dict(pose=pos,facing=facing,fuel=fuel,slot=slot,prior_action_lines=history[-2:],sensors=refs)
        examples.append(dict(seed=42,command_line=k+1,features=x,target=target))
        history.append(k+1)
    previous=after
assert examples[0]['target']==[{'name':'forward','arguments':{}}]
out=base/'demonstrations.jsonl'
out.write_text(''.join(json.dumps(e,separators=(',',':'))+'\n' for e in examples))
report={'source':'Lua controller, seed 42, one episode','examples':len(examples),
        'first_pair_same_sensor_rows_as_primitive':True,
        'no_action_between_either_read_and_target':sum(all(v['actions_since']==0 for v in e['features']['sensors'].values()) for e in examples),
        'histogram':collections.Counter(e['target'][0]['name'] for e in examples)}
(base/'audit/demonstrations.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
