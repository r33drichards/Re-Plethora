"""Run the trained sensor policy, one real CC call at a time, in the disposable GameTest."""
from pathlib import Path
from collections import Counter
from time import monotonic
import json, re, sys
from .live import client
from .adapter import Policy, WEIGHTS
from .world import compact,command,block_id
from .scenes import dataset

V3='--v3' in sys.argv
V2='--v2' in sys.argv
DEST=Path(__file__).parent/'results'/('live-v3' if V3 else 'live-v2' if V2 else 'live')
def bare(s):return s.removeprefix('minecraft:')
def grid(rows):
    result={}
    for r in rows:
        name=bare(r['name'])
        if name in ('wheat','carrots'):
            name+='[age='+re.search(r'age=(\d+)',r['state'])[1]+']'
        result[(r['x'],r['y'],r['z'])]=name
    return result
def stacks(rows):return sorted([[r['slot'],bare(r['name']),r['count']] for r in rows])

def observation(response,fixture,previous):
    s=response['after']
    cc=response['steps'][-1] if response['steps'] else response['initial']
    # World position/heading, crop age and terrain are from read-only GameTest snapshots.
    # Near/far blocks, items, inventory, fuel and slot use real CC sensor results.
    pos=s['pos']
    relative=lambda p:tuple(x-y for x,y in zip(p,pos))
    blocks={(r['x'],r['y'],r['z']):bare(r['name']) for r in cc['blocks']}
    for p,n in grid(s['blocks']).items():
        if block_id(n) in ('wheat','carrots','bedrock','dirt','air'):
            blocks[relative(p)]=n
    entities=[[r['x'],r['y'],r['z'],bare(r['item']),r['count']] for r in cc['entities'] if 'item' in r]
    assert stacks(s['inventory'])==stacks(cc['inventory']) and cc['fuel']==s['fuel'] and cc['slot']==s['slot']
    return dict(pos=pos,facing=s['facing'],fuel=cc['fuel'],slot=cc['slot'],items=stacks(cc['inventory']),
        floor=blocks.get((0,-1,0),'grass_block' if pos[1]==0 else 'air'),
        blocks=[[*p,n] for p,n in sorted(blocks.items()) if n!='air'],entities=entities,previous=previous,
        fuel_chest=list(relative(fixture['fuelChest'][:3])) if 'fuelChest' in fixture else None)

def totals(ss):
    counts=Counter()
    for _,n,c in ss:counts[n]+=c
    return counts

def check(row,state,trace):
    target=row['target']['state']
    family=row['family']
    issues=[]
    for field in ['pos','facing','slot','fuel']:
        if state[field]!=target[field]:issues.append(field)
    blocks=grid(state['blocks'])
    expected={(x,y,z):n if block_id(n) in ('wheat','carrots') else block_id(n) for x,y,z,n in target['blocks']}
    if blocks!=expected:issues.append('blocks')
    actual={tuple(b[k] for k in 'xyz'):totals(stacks(b['inventory'])) for b in state['blocks'] if b.get('inventory')}
    chests={(x,y,z):Counter(stock) for x,y,z,stock in target['chests'] if stock}
    if actual!=chests:issues.append('chests')
    if any('item' in e for e in state['entities']):issues.append('loose items')
    inventory=totals(stacks(state['inventory']))
    required=totals(target['items'])
    # Vanilla yields of seeds, carrots and copper are stochastic. Enforce minima
    # for variable drops, exact counts for everything else and no extra types.
    variable={'wheat':{'wheat_seeds'},'carrots':{'carrot'},'ore':{'raw_copper'},'tunnel':{'raw_copper'}}.get(family,set())
    for name in sorted(set(inventory)|set(required)):
        if inventory[name]<required[name] or (name not in variable and inventory[name]!=required[name]):
            issues.append('inventory '+name)
    if not trace or trace[-1]['action']!='stop':issues.append('incomplete')
    if not all(t['ok'] for t in trace):issues.append('command failed')
    return issues

def run(policy,row):
    fixture=row['fixture']
    episode={k:v for k,v in fixture.items() if k not in ('goal','budget')}
    timer=monotonic()
    response=client.reset(dict(episode,id=row['id']))
    session=response['session']
    start=monotonic()
    trace=[]
    past=set()
    previous='start'
    with (DEST/(row['id']+'.jsonl')).open('w') as out:
        out.write(compact(response)+'\n')
        for _ in range(fixture['budget']):
            obs=observation(response,fixture,previous)
            if compact(obs) in past:break
            past.add(compact(obs))
            t=monotonic()
            a,conf=policy.decide([(fixture['goal'],obs)],range_aware=V2 or V3)[0]
            event=dict(obs=obs,action=a,confidence=conf,request=fixture['goal'],inference_ms=round(1000*(monotonic()-t),2),
                       elapsed_ms=round(1000*(monotonic()-start)),ok=True)
            trace.append(event)
            if a=='stop':break
            response=client.step(command(a),session=session)
            out.write(compact(response)+'\n')
            out.flush()
            step=response['steps'][0]
            event.update(ok=step['ok'],duration_ms=step['duration_ms'])
            if not step['ok']:
                event['reason']=step.get('detail')
                break
            previous=a
    elapsed=monotonic()-start
    after=response['after']
    issues=check(row,after,trace)
    return dict(id=row['id'],family=row['family'],fixture=fixture,session=session,trace=trace,success=not issues,
                errors=issues,elapsed_ms=round(elapsed*1000),setup_ms=round((start-timer)*1000),after=after)

def main():
    DEST.mkdir(parents=True,exist_ok=True)
    policy=Policy(weights=WEIGHTS.with_name('calibrated.npz') if V3 else WEIGHTS.with_name('robust.npz') if V2 else WEIGHTS)
    rows=list(dataset('test'))
    # First index for each family, plus predetermined negative/turn controls.
    primary=[c for c in rows if c['id'].endswith('-00')]
    extra=[c for c in rows if c['id'].endswith('-01') and c['family'] in ('wheat','ore','fuel-return','beacon','blocked')]
    for c in primary+extra:
        dest=DEST/(c['id']+'.json')
        if dest.exists():continue
        trial=run(policy,c)
        dest.write_text(compact(trial)+'\n')
        print(c['id'],trial['success'],trial['elapsed_ms'],trial['errors'],[r['action'] for r in trial['trace']],flush=True)
if __name__=='__main__':main()
