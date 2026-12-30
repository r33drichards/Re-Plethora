"""Compare the CLI log to the separately captured Minecraft block entities."""
from pathlib import Path
import json,csv,sys
target=Path(sys.argv[1] if len(sys.argv)>1 else 'evidence')
rows=[json.loads(x) for x in (target/'check.log').read_text().splitlines()]
assert rows[-1]['status']=='PASS'
assert not rows[0]['execute'] and rows[0]['before']==rows[0]['after']
invalid=[r for r in rows if 'rejected' in r]
assert len(invalid)==5 and all(r['before']==r['after'] for r in invalid)
moves=[r for r in rows if r.get('request')=='move forward one block']
blocked,step=moves
assert blocked['success']==False and blocked['before']==blocked['after']
assert step['success'] and step['before']['fuel']==step['after']['fuel']+1
with open(target/'check-server.tsv') as file:
    changes=[(int(r['utc_ms']), r['state_change']) for r in csv.DictReader(file,delimiter='\t',quoting=csv.QUOTE_NONE) if r['state_change']]
def state(ms):
    return [s for t,s in changes if t<=ms][-1]
first=state(invalid[0]['utc_ms'])
assert all(state(r['utc_ms'])==first for r in invalid)
assert '0, 66, 0 ' in first and 'facing=south' in first and 'Fuel:4000' in first and 'minecraft:coal' in first
assert 'east=Block{minecraft:dirt}' in first
assert 'Fuel:4080' in state(blocked['utc_ms']) and 'facing=east' in state(blocked['utc_ms'])
assert any('minecraft:dirt' in s and 'east=Block{minecraft:air}' in s for _,s in changes)
last=changes[-1][1]
assert '0, 66, 1 ' in last and 'facing=south' in last and 'Fuel:4079' in last and 'east=Block{minecraft:dirt}' in last
print(json.dumps(dict(passed=True,invalid_rejected=len(invalid),blocked_reason=blocked['detail'],first_state=first,final_state=last),indent=2))
