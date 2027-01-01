"""Harbor evaluation for the fuel-calibrated action head."""
from .followup import HERE, GROUPS, challenge, FollowAgent
from .calibrate import seam, DEST
from .adapter import Policy, WEIGHTS
from .world import World, compact, verify
import asyncio, json, shutil

def stress():
    # New geometry, entirely outside the training distance range. Even from the
    # farthest chest the end of the tunnel is in the 24-cell scan.
    pairs=[(7,10),(7,14),(8,11),(8,14),(9,14),(10,13)]
    goals=[(HERE/'onboard/terse-goal.txt').read_text().strip(),
           'Clear the ore passage to bedrock and finish right next to it. The chest under the path behind you holds fuel.']
    for j,(d,n) in enumerate(pairs):
        for k,fuel in enumerate([d,d+1,d+2,n,n+1,n+3,n+6,n+12,79,80]):
            s=seam('east' if j%2 else 'north',d,n,fuel,('copper_ore','iron_ore','gold_ore')[j%3])
            f=s['fixture']
            f['goal']=goals[(k+j)%2]
            w=World(f)
            for a in s['plan']:assert w.step(a)
            yield dict(id=f'stress-{j}-{fuel:02d}',family='fuel-return',fixture=f,plan=s['plan'],
                target=dict(state=w.state(),allowed=[[op,list(p)] for op,p in w.edits]))

def build():
    for group in ['review','stress']:
        path=HERE/'cal_tasks'/group
        for sub in ['environment','tests','solution']:(path/sub).mkdir(parents=True,exist_ok=True)
        grouped=[(g,r) for g in GROUPS for r in challenge(g)] if group=='review' else [('stress',r) for r in stress()]
        targets=[]
        for g,r in grouped:
            f=r['fixture']
            assert verify(f,r['target'],r['plan'])['success']
            targets.append(dict(id=r['id'],family=r['family'],group=g,fixture=f,target=r['target'],flexible=g in ['stress','reserve']))
        (path/'tests/targets.json').write_text(compact(targets))
        base=HERE/'tasks/fuel-return'
        shutil.copy(HERE/'world.py',path/'tests/world.py')
        # Stress cases also face east. Fuel requirement is the whole axial displacement.
        (path/'tests/range_grade.py').write_text((HERE/'range_grade.py').read_text().replace("abs(target['state']['pos'][2])","sum(abs(v) for v in target['state']['pos'])"))
        (path/'tests/follow_grade.py').write_text((HERE/'follow_grade.py').read_text().replace("'oracle','original'","'oracle','calibrated','original'"))
        shutil.copy(base/'environment/Dockerfile',path/'environment/Dockerfile')
        (path/'task.toml').write_text((base/'task.toml').read_text().replace('fuel-return',group))
        intro=(base/'instruction.md').read_text().split('\nWorlds\n')[0].replace('six',str(len(targets)))
        (path/'instruction.md').write_text(group+'\n'+intro+'\nWorlds\n'+compact([r['fixture'] for g,r in grouped])+'\n')
        (path/'tests/test.sh').write_text('#!/bin/sh\nset -eu\npython /tests/follow_grade.py\n')
        (path/'solution/solve.sh').write_text("#!/bin/sh\nset -eu\ncat >/submission.json <<'END'\n"+compact(dict(oracle=[r['plan'] for g,r in grouped]))+"\nEND\n")
        for name in ['solution/solve.sh','tests/test.sh']:(path/name).chmod(0o755)
        print(group,len(targets))

def compare(fixtures,all_heads):
    p=Policy(weights=DEST)
    policies={'calibrated':p}
    if all_heads:
        policies['original']=Policy(engine=p.engine)
        policies['robust']=policies['blank']=Policy(engine=p.engine,weights=WEIGHTS.with_name('robust.npz'))
    words=sorted(set(f['goal'] for f in fixtures))
    trace={}
    for key,policy in policies.items():
        policy.encode(words)
        episodes=[[] for f in fixtures]
        worlds={i:World(f) for i,f in enumerate(fixtures)}
        seen=[set() for f in fixtures]
        while worlds:
            inputs={}
            for i,w in list(worlds.items()):
                obs=w.observe()
                if compact(obs) in seen[i]:
                    del worlds[i]
                    continue
                seen[i].add(compact(obs))
                inputs[i]=(fixtures[i]['goal'],obs)
            if not inputs:break
            actions=policy.decide(list(inputs.values()),blank=key=='blank',range_aware=True)
            for (i,(goal,obs)),(a,q) in zip(inputs.items(),actions,strict=True):
                w=worlds[i]
                ok=w.step(a)
                episodes[i].append(dict(action=a,confidence=q,obs=obs,ok=ok,request='' if key=='blank' else goal))
                if not ok or w.stopped or len(episodes[i])==fixtures[i]['budget']:del worlds[i]
        trace[key]=episodes
    return {k:[[s['action'] for s in ep] for ep in episodes] for k,episodes in trace.items()},trace

class FinalAgent(FollowAgent):
    @staticmethod
    def name():return 'tact-calibrated'
    def version(self):return '3.0'
    async def run(self,instruction,environment,context):
        fixtures=json.loads(instruction.split('\nWorlds\n',1)[1])
        submission,trace=await asyncio.to_thread(compare,fixtures,instruction.startswith('stress'))
        path=self.logs_dir/'submission.json'
        path.write_text(compact(submission))
        (self.logs_dir/'observations.json').write_text(compact(trace))
        await environment.upload_file(path,'/submission.json')

if __name__=='__main__':build()
