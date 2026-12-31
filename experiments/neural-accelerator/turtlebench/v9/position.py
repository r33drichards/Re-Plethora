"""Post-freeze Order diagnostic. The first named job is assigned to true, the second to false."""
import argparse
import asyncio
from collections import defaultdict
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from ..live import client
from ..mc_harbor.agent import MinecraftAgent, run_episode
from ..v5.collect import runtime
from ..v8.spatial import JOBS
from ..world import compact
from .collect import world
from .jobs import BENCH, PROFILES, RESULTS, SUITE, build, deployment, digest, predict, read, specifications
from .policy import Policy

INDEX = 1
PROFILE = "position"


class PositionPolicy(Policy):
    def program(self, goal):
        program = super().program(goal)
        if program is not None:
            # Same intervention as select.evaluate(position_only=True), applied
            # before evaluating the predicate so the routing record is accurate.
            first, second = program["text_order"]
            program.update(true_job=JOBS.index(first), false_job=JOBS.index(second))
        return program

    def commit(self, goal, obs):
        job = super().commit(goal, obs)
        if self.details["method"] == "slots":
            self.details["method"] = PROFILE
        return job


def spec():
    rows = specifications()[3]["cases"]
    return dict(profiles=[PROFILE], weights={"v9": PROFILES["v9"]},
                cases=[{k:v for k,v in r.items() if k!="plan"} for r in rows])


def component():
    paths = ["v9/position.py", "v9/position.sh", "v9/select.py"]
    return deployment(PROFILES, True) | {p:digest(BENCH/p) for p in paths}


def play(task, output):
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = 0.003
    assert task["profiles"] == [PROFILE] and task["weights"] == {"v9": PROFILES["v9"]}
    initial = component()
    (output/"component.json").write_text(compact(initial)+"\n")
    (output/"model.json").write_text(compact(deployment(task["weights"]))+"\n")
    policy = PositionPolicy()
    runs = []
    with (client.BASE/"agent.lock").open("w") as lock, (client.BASE/"progress.jsonl").open("x") as progress:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for row in task["cases"]:
            assert set(row) == {"id","fixture","family"}
            policy.reset()
            episode = run_episode(row, PROFILE, lambda goal,obs: predict(policy,goal,obs))
            runs.append(episode)
            progress.write(compact(dict(id=row["id"],profile=PROFILE,session=episode["session"]))+"\n")
            progress.flush()
    assert component() == initial
    (output/"submission.json").write_text(compact({PROFILE:runs})+"\n")


class PositionAgent(MinecraftAgent):
    @staticmethod
    def name():
        return "turtlebench-position-control"

    async def run(self, instruction, environment, context):
        task = json.loads(instruction.split("\nCases\n",1)[1])
        self.logs_dir.mkdir(parents=True,exist_ok=True)
        await asyncio.to_thread(play,task,self.logs_dir)
        await environment.upload_file(self.logs_dir/"submission.json","/submission.json")


def verify(source, *, dest=None, archived=False):
    runs = world(source, spec(), INDEX, {PROFILE:PositionPolicy()}, archived=archived, dest=dest)
    if not archived:
        record, = (source/"jobs"/SUITE).glob("*/agent/component.json")
        assert read(record) == component()
        if dest:
            shutil.copyfile(record,dest/"component.json")
    else:
        assert read(source/"component.json") == component()
    return runs[PROFILE]


def compare(rows, primary):
    # Never consult the primary ledger or any evaluation labels during play.
    main = read(primary)
    assert main["profile"] == "v9" and main["checkpoint_sha256"] == digest(BENCH/PROFILES["v9"])
    assert len(rows) == len(main["cases"]) == 256
    units = defaultdict(list)
    compiled = changed = 0
    for i,(base,control) in enumerate(zip(main["cases"],rows,strict=True)):
        assert base["id"] == control["id"] and base["fixture"] == control["fixture"]
        a,b = base["trace"][0], control["trace"][0]
        assert a["obs"] == b["obs"], base["id"]
        original, trial = a["routing"], b["routing"]
        if original["method"] == "slots":
            compiled += 1
            first,second = order = original["program"]["text_order"]
            selected = order[original["branch"]]
            program = original["program"] | dict(true_job=JOBS.index(first),false_job=JOBS.index(second))
            assert trial == original | dict(program=program, method=PROFILE, true_job=first,
                                          false_job=second, alternatives=order,job=selected)
            changed += original["job"] != selected
        else:
            assert original == trial and a["action"] == b["action"]
        units[base["pair"],base["assignment"]].append(i)
    assert len(units) == 64 and all(len(group)==4 for group in units.values())

    def metrics(data):
        return dict(passed=sum(r["success"] for r in data),
                    complete=sum(all(data[i]["success"] for i in ids) for ids in units.values()),
                    passed_by_order={order:sum(r["success"] for r,b in zip(data,main["cases"],strict=True)
                                               if b["order"] == order)
                                     for order in ("positive-first","negative-first")})

    return dict(note="Post-freeze diagnostic only. Assign the first job to true on compiled prompts. "
                     "V8 fallback is unchanged. Complete requires both readings and both orders.",
                checkpoint_sha256=main["checkpoint_sha256"], primary_sha256=digest(primary),
                cases=len(rows), quartets=len(units), same_opening=len(rows), compiled=compiled,
                changed_jobs=changed, v9=metrics(main["cases"]), position=metrics(rows))


def collect(name, primary, archive):
    path = RESULTS/primary/"order/v9/combined.json"
    if not path.is_file():
        raise FileNotFoundError(f"Archive the primary comparison first: {path}")
    target = RESULTS/name
    if archive and target.exists():
        raise FileExistsError(target)
    with TemporaryDirectory(dir=RESULTS) as tmp:
        folder = Path(tmp) if archive else target
        dest = folder/f"world-{INDEX}"
        source = runtime(name,INDEX) if archive else dest
        rows = verify(source, dest=dest if archive else None, archived=not archive)
        summary = compare(rows,path)
        if archive:
            (folder/"summary.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")
            folder.rename(target)
        assert read(target/"summary.json") == summary
        print(summary)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name",nargs="?",default="v9position")
    p.add_argument("--primary",default="v9live")
    flags = p.add_mutually_exclusive_group()
    for flag in ("--prepare","--archive","--check-world"):
        flags.add_argument(flag,action="store_true")
    args = p.parse_args()
    assert all(re.fullmatch(r"[a-zA-Z0-9_-]{1,42}",n) for n in (args.name,args.primary))
    if args.prepare:
        build(Path(os.environ["TB_MC_ROOT"]),spec())
    elif args.check_world:
        verify(runtime(args.name,INDEX))
    else:
        collect(args.name,args.primary,args.archive)
