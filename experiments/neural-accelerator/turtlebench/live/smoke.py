"""Fixture and command transport controls. These are human scripted, never model scores."""
from pathlib import Path
import json
import client

cases = [
    dict(id="iron", blocks=[[0,0,1,"iron_ore"]], commands=["dig"]),
    dict(id="column", items=[[1,"cobblestone",2]], commands=["place","up","place"]),
    dict(id="farm", blocks=[[0,-1,1,"farmland[moisture=7]"],[0,0,1,"wheat[age=7]"]],
         items=[[1,"wheat_seeds",1]], commands=["dig","place"]),
    dict(id="stump", blocks=[[0,0,1,"oak_log"],[0,1,1,"oak_log"]], commands=["dig","forward","digUp"]),
    dict(id="chest", blocks=[[0,-1,0,"chest"]], items=[[2,"raw_iron",3]], commands=[["select",2],"dropDown"]),
    dict(id="pickup", drops=[[0,0,1,"apple",1]], commands=["suck"]),
    dict(id="empty_floor", blocks=[[0,-1,0,"air"]], fuel=0, items=[[1,"coal",2]], commands=[["refuel",1]]),
    dict(id="blocked", blocks=[[0,0,1,"stone"]], commands=["forward"]),
]

def count(stacks, name):
    return sum(s['count'] for s in stacks if s['name'] == 'minecraft:'+name)

def verify(result):
    task=result['id']
    after=result['after']
    steps=result['steps']
    stacks=after['inventory']
    grid={(b['x'],b['y'],b['z']): b for b in after['blocks']}
    if task=="blocked":
        return not steps[0]['ok'] and result['before']['fuel']==after['fuel'] and after['pos']==[0,0,0]
    if not all(row['ok'] for row in steps):
        return False
    if task=="iron":
        return count(stacks,'raw_iron')==1 and not grid
    if task=="column":
        return all(grid[p]['name']=="minecraft:cobblestone" for p in [(0,0,1),(0,1,1)]) and not stacks
    if task=="farm":
        return count(stacks,'wheat')==1 and 'age=0' in grid[0,0,1]['state']
    if task=="stump":
        return count(stacks,'oak_log')==2 and not grid
    if task=="chest":
        return not stacks and count(grid[0,-1,0]['inventory'],'raw_iron')==3
    if task=="pickup":
        return count(stacks,'apple')==1 and not after['entities']
    if task=="empty_floor":
        return after['fuel']==80 and count(stacks,'coal')==1 and grid[0,-1,0]['name']=='minecraft:air'
    if task=="turn":
        return after['facing']=='east' and after['pos']==[0,0,0]
    if task=="move":
        return after['pos']==[1,0,0] and after['fuel']==3999
    raise ValueError(task)

def main():
    out=Path(__file__).with_name("smoke.jsonl")
    failures=[]
    with out.open('w') as f:
        def check(sample,case):
            sample['fixture']=case
            sample['verified']=verify(sample)
            f.write(json.dumps(sample,separators=(',',':'))+'\n')
            f.flush()
            if sample['id']=='farm' and sample['verified']:
                out.with_suffix('.json').write_text(json.dumps(sample,indent=2)+'\n')
            print(sample['id'], sample['elapsed_ms'], sample['verified'], flush=True)
            if not sample['verified']:
                failures.append(sample['id'])
        for case in cases:
            check(client.run(case),case)
        reset=client.reset(dict(id='reset'))
        for name,action in [('turn','turnLeft'),('move','forward')]:
            result=client.step(action)
            if result['session']!=reset['session']:
                raise ValueError("Lost incremental session")
            result['id']=name
            check(result,dict(session=reset['session'],commands=[action]))
    if failures:
        raise AssertionError(failures)

if __name__=='__main__':
    main()
