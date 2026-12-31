"""Post-freeze Spatial control. Replace V10 region filters by totals on the same display."""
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
from ..v8.spatial import JOBS, PALETTE
from ..world import compact
from .collect import world
from .jobs import BENCH, PROFILES, RESULTS, SPATIAL_HASH, SUITE, build, deployment, digest, predict, read, specifications
from .policy import Policy
from .spatial import evaluate

INDEX = 4
PROFILE = "totals"


def whole_display(program):
    """Change only the spatial scope. Keep the relation, signs, term order and job binding."""
    def scope(key):
        material, separator, _ = key.partition(".")
        if separator and material in PALETTE:
            return material + ".total"
        return key

    original = program["operands"]
    operands = [[[scope(key), sign] for key, sign in side] for side in original]
    return program | dict(original_operands=original, operands=operands)


class TotalsPolicy(Policy):
    def parse(self, goal):
        program = super().parse(goal)
        return whole_display(program) if program else None

    def commit(self, goal, obs):
        # V10 evaluates the modified expression on its original opening frame.
        # Uncompiled instructions still delegate to the unchanged V9 fallback.
        job = super().commit(goal, obs)
        if self.details["method"] == "spatial":
            self.details["method"] = PROFILE
        return job


def spec():
    rows = specifications()[INDEX]["cases"]
    # Both checkpoint paths are needed for the V10 -> V9 inheritance chain.
    return dict(profiles=[PROFILE], weights=PROFILES,
                cases=[{k:v for k,v in r.items() if k!="plan"} for r in rows])


def component():
    paths = ["v10/totals.py", "v10/totals.sh"]
    return deployment(PROFILES, True) | {p:digest(BENCH/p) for p in paths}


def play(task, output):
    client.BASE = Path(os.environ["TB_MC_ROOT"]).resolve()
    client.POLL_SECONDS = 0.003
    assert task["profiles"] == [PROFILE] and task["weights"] == PROFILES
    initial = component()
    (output/"component.json").write_text(compact(initial)+"\n")
    (output/"model.json").write_text(compact(deployment(task["weights"], True))+"\n")
    policy = TotalsPolicy()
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


class TotalsAgent(MinecraftAgent):
    @staticmethod
    def name():
        return "turtlebench-totals-control"

    async def run(self, instruction, environment, context):
        task = json.loads(instruction.split("\nCases\n",1)[1])
        self.logs_dir.mkdir(parents=True,exist_ok=True)
        await asyncio.to_thread(play,task,self.logs_dir)
        await environment.upload_file(self.logs_dir/"submission.json","/submission.json")


def verify(source, *, dest=None, archived=False):
    runs = world(source, spec(), INDEX, {PROFILE:TotalsPolicy()}, archived=archived, dest=dest)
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
    assert main["profile"] == "v10" and main["checkpoint_sha256"] == digest(BENCH/PROFILES["v10"])
    assert main["benchmark_sha256"] == SPATIAL_HASH
    assert len(rows) == len(main["cases"]) == 256
    units = defaultdict(list)
    compiled = filtered = changed_values = changed_jobs = 0
    for i,(base,control) in enumerate(zip(main["cases"],rows,strict=True)):
        assert base["id"] == control["id"] and base["fixture"] == control["fixture"]
        a,b = base["trace"][0], control["trace"][0]
        assert a["obs"] == b["obs"], base["id"]
        original, trial = a["routing"], b["routing"]
        if original["method"] == "spatial":
            compiled += 1
            program = whole_display(original["program"])
            truth, values, counts = evaluate(program, a["obs"])
            branch = int(not truth)
            selected = original["alternatives"][branch]
            assert trial == original | dict(program=program, method=PROFILE, counts=counts,
                                            truth=truth, values=values, branch=branch, job=selected)
            assert JOBS[program["true_job" if truth else "false_job"]] == selected
            filtered += program["original_operands"] != program["operands"]
            changed_values += original["values"] != values
            changed_jobs += original["job"] != selected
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

    return dict(note="Post-freeze diagnostic only. Replace spatial filters with material totals "
                     "on the same display. V9 fallback is unchanged. Complete requires both "
                     "readings and both orders.",
                checkpoint_sha256=main["checkpoint_sha256"], primary_sha256=digest(primary),
                cases=len(rows), quartets=len(units), same_opening=len(rows), compiled=compiled,
                changed_operands=filtered, changed_values=changed_values, changed_jobs=changed_jobs,
                v10=metrics(main["cases"]), totals=metrics(rows))


def collect(name, primary, archive):
    path = RESULTS/primary/"spatial/v10/combined.json"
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
    p.add_argument("name",nargs="?",default="v10totals")
    p.add_argument("--primary",default="v10live")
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
