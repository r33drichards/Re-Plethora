"""Post-selection 2×2 mechanism test using exactly the two frozen checkpoints.

The winner and V8 repeat alongside both mixed combinations on the same world.
The new results describe mechanisms. They never enter checkpoint selection.
"""
from collections import defaultdict
import argparse
import asyncio
import fcntl
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from ..live import client
from ..mc_harbor.agent import MinecraftAgent, run_episode
from ..world import compact
from .jobs import BENCH, HERE, RESULTS, SUITE, deployment, policies, predict, read, build, specifications, digest
from .collect import world


def spec():
    config=specifications()[3]
    config["profiles"]=["v8","reader","trial","motor","reference"]
    return config


def components(weights):
    import numpy as np
    from .policy import Policy
    models=policies(weights)
    with np.load(HERE/"champion.npz",allow_pickle=False) as z:
        reader={k:z[k] for k in z if not k.startswith("motor.")}
        motor={k:z[k] for k in z if k.startswith("motor.")}
    assert motor and "vocab" in reader
    motor["mode"]=np.asarray("v8")
    engine=models["v8"].parent.engine
    for name,arrays in (("motor",motor),("reader",reader)):
        models[name]=Policy(engine=engine,arrays=arrays)
    return models


def play(task, output):
    client.BASE=Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS=0.003
    profiles=task["profiles"]
    paths=task["weights"]
    record=deployment(paths,True)
    (output/"model.json").write_text(compact(record))
    (output/"component.json").write_text(compact({"factor.py":digest(Path(__file__))}))
    models=components(paths)
    plans={r["id"]:r["plan"] for r in read(client.BASE/"spec.json")["cases"]}
    runs={p:[] for p in profiles}
    with (client.BASE/"agent.lock").open("w") as lock, (client.BASE/"progress.jsonl").open("x") as log:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for i,row in enumerate(task["cases"]):
            assert set(row)=={"id","fixture","family"}
            j=i%len(profiles)
            for name in profiles[j:]+profiles[:j]:
                if name=="reference":
                    plan=iter(plans[row["id"]])
                    episode=run_episode(row,name,lambda goal,obs:(next(plan),None))
                else:
                    agent=models[name]
                    agent.reset()
                    episode=run_episode(row,name,lambda goal,obs:predict(agent,goal,obs))
                runs[name].append(episode)
                log.write(compact(dict(profile=name,id=row["id"],session=episode["session"]))+"\n")
                log.flush()
    assert record==deployment(paths,True)
    (output/"submission.json").write_text(compact(runs)+"\n")


class CrossAgent(MinecraftAgent):
    @staticmethod
    def name():
        return "turtlebench-factorial"

    async def run(self,instruction,environment,context):
        task=json.loads(instruction.split("\nCases\n",1)[1])
        self.logs_dir.mkdir(parents=True,exist_ok=True)
        await asyncio.to_thread(play,task,self.logs_dir)
        await environment.upload_file(self.logs_dir/"submission.json","/submission.json")


def measure(scored):
    cases={r["id"]:r for r in read(HERE/"blind/benchmark.json")["cases"]}
    matches=defaultdict(list)
    for r in cases.values():matches[r["pair"],r["slot"]].append(r["id"])
    assert len(matches)==48 and all(len(v)==2 for v in matches.values())
    report={}
    for label,runs in scored.items():
        assert len(runs)==96
        table={r["id"]:r for r in runs}
        report[label]=dict(passed=sum(r["success"] for r in runs),
                           both=sum(all(table[i]["success"] for i in ids) for ids in matches.values()),
                           cases={k:dict(actions=[e["action"] for e in r["trace"]],passed=r["success"])
                                  for k,r in table.items()})
    for a,b in (("v8","motor"),("reader","trial")):
        for x,y in zip(scored[a],scored[b],strict=True):
            assert x["id"]==y["id"]
            f,g=x["trace"][0],y["trace"][0]
            assert f["obs"]==g["obs"]
            assert all(f["routing"].get(k)==g["routing"].get(k) for k in ("job","route","branch"))
    return report


def collect(name,archive):
    if not __debug__:raise RuntimeError("Keep assertions enabled")
    conf=spec()
    dest=RESULTS / name
    if archive and dest.exists():raise FileExistsError(dest)
    with TemporaryDirectory(dir=RESULTS) as temp:
        folder=Path(temp)/"release" if archive else dest
        src=BENCH.parent/"deps"/("mc-harbor-"+name+"-3") if archive else folder/"world-3"
        scored=world(src,conf,3,components(conf["weights"]),archived=not archive,
                     dest=folder/"world-3" if archive else None)
        summary=measure(scored)
        if archive:
            source,=(src/"jobs"/SUITE).glob("*/agent/component.json")
            shutil.copyfile(source,folder/"component.json")
            (folder/"summary.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
        assert read(folder/"component.json")=={"factor.py":digest(Path(__file__))}
        assert read(folder/"summary.json")==summary
        if archive:folder.rename(dest)
    for k,v in summary.items():print(k,v["passed"],v["both"])


if __name__=="__main__":
    import re
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("name",nargs="?",default="labcross")
    p.add_argument("--prepare",action="store_true")
    p.add_argument("--archive",action="store_true")
    a=p.parse_args()
    assert re.fullmatch("[a-zA-Z0-9_-]{1,42}",a.name)
    if a.prepare:
        build(Path(os.environ["TB_MC_ROOT"]),spec())
    else:
        RESULTS.mkdir(exist_ok=True)
        collect(a.name,a.archive)
