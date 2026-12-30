"""Second Harbor job. Contrast range calibration and transfer on additional unseen layouts."""
from pathlib import Path
import json,shutil,asyncio
from harbor.agents.base import BaseAgent
from .adapter import Policy
from .world import DIRECTIONS, HEADINGS, World, compact
from .scenes import make, GOALS
from .fuel_sweep import target_for
HERE=Path(__file__).parent

def cases(group):
    if group=='fuel-sweep':
        original=make('fuel-return','test',0)[0]
        for fuel in [8,9,10,11,12,13,14,16,20,24,40,80]:
            yield dict(original,fuel=fuel),12,8
    else:
        # 4 distinct depot distances, two tunnel lengths not present at train
        # time, and six fuel levels per layout. No fitting on this set.
        for j,(d,n) in enumerate([(3,9),(5,11),(6,12),(7,13)]):
            for fuel in [d,d+2,d+3,d+5,n,n+5]:
                blocks=[[0,-1,d,'chest']]+[[0,0,-k,'iron_ore'] for k in range(1,n+1)]+[[0,0,-n-1,'bedrock'],[3,0,1,'barrel']]
                yield dict(fuel=fuel,facing='north',items=[],drops=[],blocks=blocks,fuelChest=[0,-1,d,'coal',1],
                           goal=GOALS['fuel-return'][j%2],budget=64),n,d

def build():
    for group in ('fuel-sweep','fuel-transfer'):
        d=HERE/'range_tasks'/group
        for child in ('environment','tests','solution'):(d/child).mkdir(parents=True,exist_ok=True)
        fixtures=[];targets=[];solutions=[]
        for f,n,distance in cases(group):
            fixtures.append(f)
            targets.append(dict(fixture=f,target=target_for(f,n,distance)))
            solutions.append((['back']*distance+['select2','suckDown','refuel','select1']+['forward']*distance if f['fuel']<n else [])+['dig','forward']*n+['stop'])
        (d/'instruction.md').write_text('Complete each tunnel in order. Use the fuel chest only if the job cannot be completed without coal. Finish facing the bedrock. Write /submission.json with key custom and one list of primitive commands per case, ending with stop. Coordinates relative to start, north is -z.\nWorlds\n'+json.dumps(fixtures,indent=1)+'\n')
        (d/'task.toml').write_text((HERE/'tasks/fuel-return/task.toml').read_text().replace('fuel-return',group))
        shutil.copy(HERE/'tasks/fuel-return/environment/Dockerfile',d/'environment/Dockerfile')
        shutil.copy(HERE/'world.py',d/'tests/world.py')
        shutil.copy(HERE/'range_grade.py',d/'tests/range_grade.py')
        (d/'tests/targets.json').write_text(compact(targets))
        (d/'tests/test.sh').write_text('#!/bin/sh\nset -eu\npython /tests/range_grade.py\n')
        (d/'solution/solve.sh').write_text("#!/bin/sh\nset -eu\ncat >/submission.json <<'END'\n"+compact({'oracle':solutions})+"\nEND\n")
        for name in ['solution/solve.sh','tests/test.sh']:(d/name).chmod(0o755)

def paired(fixtures):
    policy=Policy()
    policy.encode([f['goal'] for f in fixtures])
    trace={}
    for key in ('adapter','range'):
        episodes=[]
        for f in fixtures:
            w=World(f);past=set();steps=[]
            for step in range(f['budget']):
                obs=w.observe()
                if compact(obs) in past:break
                past.add(compact(obs))
                a,confidence=policy.decide([(f['goal'],obs)],range_aware=(key=='range'))[0]
                ok=w.step(a)
                steps.append(dict(action=a,confidence=confidence,obs=obs,ok=ok))
                if not ok or w.stopped:break
            episodes.append(steps)
        trace[key]=episodes
    return {k:[[s['action'] for s in ep] for ep in episodes] for k,episodes in trace.items()},trace

class RangeAgent(BaseAgent):
    @staticmethod
    def name():return 'tact-range'
    def version(self):return '1.0'
    async def setup(self,environment):pass
    async def run(self,instruction,environment,context):
        fixtures=json.loads(instruction.split('\nWorlds\n',1)[1])
        submission,trace=await asyncio.to_thread(paired,fixtures)
        path=self.logs_dir/'submission.json'
        path.write_text(compact(submission))
        (self.logs_dir/'observations.json').write_text(compact(trace))
        await environment.upload_file(path,'/submission.json')
if __name__=='__main__':build()
