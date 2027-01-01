"""Compare the second training run to the first with identical sensor features."""
import asyncio, json, shutil
from pathlib import Path
from harbor.agents.base import BaseAgent
from .world import World, compact, verify
from .adapter import Policy, WEIGHTS
from .scenes import GOALS, dataset
from .augment import wordings
from .range_check import cases
from .fuel_sweep import target_for
HERE=Path(__file__).parent
GROUPS=['repeat','blind','intent','reserve']

def challenge(group):
    new=json.loads((HERE/'paraphrases.json').read_text())
    training={g.casefold() for group_ in wordings().values() for g in group_}
    assert set(new)==set(GOALS) and all(len(gs)==2 for gs in new.values())
    assert not training.intersection(g.casefold() for gs in new.values() for g in gs)
    if group=='reserve':
        for subgroup in ['fuel-sweep','fuel-transfer']:
            for i,(f,n,d) in enumerate(cases(subgroup)):
                actions=(['back']*d+['select2','suckDown','refuel','select1']+['forward']*d if f['fuel']<n else [])+['dig','forward']*n+['stop']
                yield dict(id=f'{subgroup}-{i:02d}',family=subgroup,fixture=f,plan=actions,target=target_for(f,n,d))
        return
    alternatives={'bridge':'stairs','tunnel':'ore','timber':'tree'}
    for row in dataset('test'):
        if group=='repeat':
            yield row
            continue
        family=row['family']
        if group=='intent' and family not in alternatives:continue
        i=int(row['id'][-2:])
        for task in ([family,alternatives[family]] if group=='intent' else [family]):
            f=dict(row['fixture'],goal=new[task][i%2])
            a=row['plan']
            if task!=family:
                if task=='stairs':a=['placeDown']+['up','forward','placeDown']*(f['items'][0][2]-1)+['stop']
                if task=='ore':a=['dig','stop']
                if task=='tree':a=a[:a.index('dropDown')-a.count('down')]+['stop']
            w=World(f)
            for action in a:assert w.step(action)
            t=dict(state=w.state(),allowed=[[op,list(p)] for op,p in w.edits])
            if task==family:assert t==row['target']
            yield dict(id=f'{group}-{family}-{i:02d}-{task}',family=task,fixture=f,plan=a,target=t)

def build():
    for group in GROUPS:
        path=HERE/'follow_tasks'/group
        for sub in ['environment','solution','tests']:(path/sub).mkdir(parents=True,exist_ok=True)
        rows=list(challenge(group))
        for r in rows:assert verify(r['fixture'],r['target'],r['plan'])['success']
        targets=[dict(fixture=r['fixture'],target=r['target'],flexible=group=='reserve') for r in rows]
        (path/'tests/targets.json').write_text(compact(targets))
        base=HERE/'tasks/fuel-return'
        for src in ('range_grade.py','world.py','follow_grade.py'):shutil.copy(HERE/src,path/'tests'/src)
        shutil.copy(base/'environment/Dockerfile',path/'environment/Dockerfile')
        (path/'task.toml').write_text((base/'task.toml').read_text().replace('fuel-return',group))
        intro=(base/'instruction.md').read_text().split('\nWorlds\n')[0].replace('six',str(len(rows)))
        (path/'instruction.md').write_text(intro+'\nWorlds\n'+compact([r['fixture'] for r in rows])+'\n')
        (path/'tests/test.sh').write_text('#!/bin/sh\nset -eu\npython /tests/follow_grade.py\n')
        (path/'solution/solve.sh').write_text("#!/bin/sh\nset -eu\ncat >/submission.json <<'END'\n"+compact(dict(oracle=[r['plan'] for r in rows]))+"\nEND\n")
        for name in ['solution/solve.sh','tests/test.sh']:(path/name).chmod(0o755)
        print(group,len(rows))

def run(fixtures):
    old=Policy()
    new=Policy(engine=old.engine,weights=WEIGHTS.with_name('robust.npz'))
    words=sorted(set(f['goal'] for f in fixtures))
    for p in [old,new]:p.encode(words)
    trace={}
    for key,p in [('original',old),('robust',new),('blank',new)]:
        episodes=[]
        for f in fixtures:
            w=World(f)
            past=set()
            steps=[]
            for _ in range(f['budget']):
                obs=w.observe()
                if compact(obs) in past:break
                past.add(compact(obs))
                a,confidence=p.decide([(f['goal'],obs)],blank=key=='blank',range_aware=True)[0]
                ok=w.step(a)
                steps.append(dict(action=a,confidence=confidence,obs=obs,ok=ok,request='' if key=='blank' else f['goal']))
                if not ok or w.stopped:break
            episodes.append(steps)
        trace[key]=episodes
    return {k:[[s['action'] for s in ep] for ep in episodes] for k,episodes in trace.items()},trace

class FollowAgent(BaseAgent):
    @staticmethod
    def name():return 'tact-followup'
    def version(self):return '2.0'
    async def setup(self,environment):pass
    async def run(self,instruction,environment,context):
        fixtures=json.loads(instruction.split('\nWorlds\n',1)[1])
        submission,trace=await asyncio.to_thread(run,fixtures)
        path=self.logs_dir/'submission.json'
        path.write_text(compact(submission))
        (self.logs_dir/'observations.json').write_text(compact(trace))
        await environment.upload_file(path,'/submission.json')
if __name__=='__main__':build()
