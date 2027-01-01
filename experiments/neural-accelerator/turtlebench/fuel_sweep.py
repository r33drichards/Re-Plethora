"""Additional diagnostic. Change fuel alone, keeping the instruction and geometry fixed."""
from pathlib import Path
import json,csv
from .adapter import Policy
from .world import World,compact,verify
from .scenes import make
DEST=Path(__file__).parent/'results'
def target_for(f,n,d):
    w=World(f)
    actions=[]
    if f['fuel']<n:
        actions=['back']*d+['select2','suckDown','refuel','select1']+['forward']*d
    for a in actions+['dig','forward']*n+['stop']:assert w.step(a)
    return dict(state=w.state(),allowed=[[op,list(p)] for op,p in w.edits])
def main():
    DEST.mkdir(exist_ok=True)
    actor=Policy()
    cases=[]
    traces=[]
    # Floor chest 8 behind, twelve iron blocks ahead and then bedrock.
    original,_,_=make('fuel-return','test',0)
    for fuel in [8,9,10,11,12,13,14,16,20,24,40,80]:
        fixture=dict(original,fuel=fuel)
        target=target_for(fixture,12,8)
        naive=World(fixture)
        for a in ['dig','forward']*12:
            if not naive.step(a):break
        assert bool(naive.errors)==(fuel<12)
        actor_world=World(fixture)
        trace=[]
        past=set()
        for t in range(fixture['budget']):
            obs=actor_world.observe()
            if compact(obs) in past:break
            past.add(compact(obs))
            a,p=actor.decide([(fixture['goal'],obs)])[0]
            ok=actor_world.step(a)
            trace.append(dict(action=a,obs=obs,confidence=p,ok=ok))
            if not ok or actor_world.stopped:break
        cmds=[t['action'] for t in trace]
        # As in the Harbor diagnostic, any feasible turnaround is acceptable.
        moves=sum(a in ('forward','back','up','down') for a in cmds)
        target['state']['fuel']=fuel+80*cmds.count('refuel')-moves
        score=verify(fixture,target,cmds)
        score['success'] &= cmds.count('refuel')==int(fuel<12)
        row=dict(start_fuel=fuel,needs_coal=fuel<12,naive_moves=abs(naive.pos[2]),naive_failure=','.join(naive.errors),
                 first_back=cmds.index('back')+1 if 'back' in cmds else None,
                 reached_chest=any(t['obs']['pos']==[0,0,8] for t in trace),
                 refuels=sum(t['action']=='refuel' and t['ok'] for t in trace),end_fuel=actor_world.fuel,
                 success=score['success'],problem=','.join(score['errors']+score['diff']),steps=len(cmds))
        cases.append(row)
        traces.append(dict(summary=row,trace=trace,result=score))
        print(row,flush=True)
    (DEST/'fuel-sweep.jsonl').write_text(''.join(compact(r)+'\n' for r in traces))
    with (DEST/'fuel-sweep.csv').open('w') as out:
        w=csv.DictWriter(out,fieldnames=list(cases[0]),lineterminator="\n")
        w.writeheader();w.writerows(cases)
if __name__=='__main__':main()
