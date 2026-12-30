"""Distinguish task selection from execution, including the hardware-only diagnostic."""
from pathlib import Path
import json, re
root=Path('evidence/positive')
def read(path):
    return [json.loads(r) for r in path.read_text().splitlines()]
old=read(root/'rejected/pickup.log')
actual=read(root/'pickup.log')
assert old[-1]['status']=='FAIL' and not any(e['event'] in ('move','suck','turn') for e in old)
attempts=[e for e in old+actual if e['event']=='prediction']
sensed=[e for e in actual if e['event']=='sense']
assert sensed[0]['items']==7 and sensed[-1]['items']==0
sucks=[e for e in actual if e['event']=='suck']
assert len(sucks)==2 and all(e['ok'] for e in sucks)
assert all([e['pos'][0],e['pos'][1]-1,e['pos'][2]]==[e['target'][k] for k in ('x','y','z')] for e in sucks)
expected={'minecraft:mangrove_log':3,'minecraft:mangrove_roots':4}
assert sucks[-1]['inventory']==expected
delivered=next(e for e in actual if e['event']=='delivered')
assert delivered['items']==expected
logs=(root/'dedicated.log').read_text()
states=[s for s in logs.splitlines() if '0, 65, 0 has the following block data' in s]
assert 'Items: []' in states[0] and 'Ground clear' in logs
assert {i:int(n) for n,i in re.findall(r'count: (\d+), Slot: \d+b, id: "([^"]+)"',states[-1])}==expected
assert any('0, 66, 0 has the following block data' in s and 'Items: []' in s for s in logs.splitlines())
start=next(e for e in actual if e['event'] in ('call','refused'))
print(json.dumps(dict(hardware_pass=True, model_pass=actual[-1]['status']=='PASS',attempts=len(attempts),
                      accepted=sum(bool(e['accepted']) for e in attempts),separate_diagnostic=start['event']=='refused',
                      elapsed_from_motion_start_through_deposit_ms=delivered['delivery_ms']-start['ms'],
                      successful_pickups=len(sucks), deposited=expected, items_left=0),indent=2))
