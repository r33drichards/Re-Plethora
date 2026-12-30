"""A custom Harbor agent for paired evaluation. Only public instructions and observations in."""
import asyncio, json, threading, time
from harbor.agents.base import BaseAgent
from .world import ACTIONS, World, compact, request
from .adapter import Policy
from . import decoder

VARIANTS=['base','gain','decoder','no_goal','adapter']
lock=threading.Lock()
policy=None

def prompt(goal,obs):
    # Same request for all three text-decoder comparisons. Keep the distant chest
    # and boundary, even when a longer seam would otherwise use the token budget.
    if obs['fuel_chest'] is None:return request(goal,obs)
    view=obs.copy()
    fixed=[r for r in obs['blocks'] if r[-1] in ('chest','bedrock')]
    near=sorted([r for r in obs['blocks'] if r[-1] not in ('chest','bedrock')],
                key=lambda r:sum(abs(x) for x in r[:3]))
    view['blocks']=fixed+near[:3]
    return request(goal,view)

def benchmark(fixtures):
    global policy
    if policy is None:policy=Policy()
    engine=policy.engine
    worlds={(v,i):World(f) for i,f in enumerate(fixtures) for v in VARIANTS}
    logs={v:[[] for f in fixtures] for v in VARIANTS}
    memo={}
    seen={key:set() for key in worlds}
    while worlds:
        inputs={}
        texts={}
        for key,w in list(worlds.items()):
            v,i=key
            obs=w.observe()
            if compact(obs) in seen[key]:
                # Repeated identical input to a deterministic policy is a loop.
                # Leave the sequence unterminated. The grader marks it incomplete.
                del worlds[key]
                continue
            seen[key].add(compact(obs))
            goal=fixtures[i]['goal']
            inputs[key]=(goal,obs)
            texts[key]=prompt(goal,obs)
        decisions={}
        unseen=list(dict.fromkeys(t for (v,i),t in texts.items() if v in ('base','gain','decoder') and t not in memo))
        if unseen:
            predictions=engine.predict(unseen)
            linear=decoder.predict([row['features'] for row in predictions])
            for t,row,a in zip(unseen,predictions,linear):
                row.pop('features')
                row['decoder']=a
                memo[t]=row
        for key in inputs:
            if key[0] in ('base','gain','decoder'):
                r=memo[texts[key]]
                decisions[key]=dict(action=r[key[0]],tokens=r['tokens'],truncated=r['truncated'])
        for v in ('adapter','no_goal'):
            keys=[key for key in inputs if key[0]==v]
            if not keys:continue
            for k,(a,prob) in zip(keys,policy.decide([inputs[k] for k in keys],blank=(v=='no_goal'))):
                decisions[k]=dict(action=a,confidence=prob)
        for key,(goal,obs) in inputs.items():
            v,i=key
            pred=decisions[key]
            a=pred['action']
            w=worlds[key]
            ok=w.step(a)
            record=dict(**pred,obs=obs,request=(texts[key] if v in ('base','gain','decoder') else goal if v=='adapter' else ''),ok=ok)
            if not ok:record['error']=w.errors[-1]
            logs[v][i].append(record)
            if w.stopped or not ok or len(logs[v][i])>=fixtures[i]['budget']:del worlds[key]
    return {v:[[s['action'] for s in rows] for rows in episodes] for v,episodes in logs.items()},logs

def paired(fixtures):
    # A single frozen engine per worker. Never share action history across worlds.
    with lock:return benchmark(fixtures)

class TurtleAgent(BaseAgent):
    @staticmethod
    def name():return "tact-turtle"
    def version(self):return "1.0.0"
    async def setup(self,environment):pass
    async def run(self,instruction,environment,context):
        fixtures=json.loads(instruction.split('\nWorlds\n',1)[1])
        start=time.monotonic()
        submission,trace=await asyncio.to_thread(paired,fixtures)
        self.logs_dir.mkdir(parents=True,exist_ok=True)
        out=self.logs_dir/'submission.json'
        out.write_text(compact(submission))
        (self.logs_dir/'observations.json').write_text(compact(trace))
        (self.logs_dir/'timing.json').write_text(compact({'agent_wall_s_including_queue':time.monotonic()-start}))
        await environment.upload_file(out,'/submission.json')
