"""A finite keep/discard loop. The Minecraft test sets are not inputs to this program."""
from collections import Counter, defaultdict
from pathlib import Path
from time import monotonic
import argparse
import gzip
import json
import numpy as np
import torch

from .motor import OUT, HERE, SEEDS
from .policy import Policy, words
from .reader import compile_tags
from ..world import World, ACTIONS, compact
from ..v7.common import legacy, steps
from ..v8.net import language
from ..v8.corpus import read, digest
from ..v8.spatial import JOBS
from ..v8.select import run
from ..v8.port.export import CAPACITY

BASE=3933898
RESERVE=100000
VARIANTS=("familiar","paraphrase","arithmetic")


def dataset():
    return [json.loads(x) for x in gzip.open(HERE/"screen.jsonl.gz","rt")]


def arrays(mode,reader=None,motor=None):
    result=dict(mode=np.asarray(mode))
    for file in (reader,motor):
        if file:
            path=OUT/(file+".npz")
            assert digest(path)==read(path.with_suffix(".json"))["sha256"]
            with np.load(path) as z:result.update(dict(z))
    return result


def storage(params):
    # The new motor replaces the old equal-sized network. Include a generous
    # reserve for the Lua interpreter, program vocabulary and file overhead.
    return BASE+RESERVE+sum(a.nbytes for k,a in params.items() if k.startswith("reader."))


def general_flags(choice,goals):
    result=[]
    for i in range(0,len(goals),64):
        p=choice.parse(language(goals[i:i+64]))["route"].softmax(1)
        result.extend(((p.argmax(1)==0)|((p.argmax(1)==1)&(p[:,1]<.97))).tolist())
    return result


def retention(model,probes):
    goals,base=probes
    def intercept(g):
        if model.reader is not None:return model.program(g) is not None
        return model.mode in ("gate","integer") and bool(set(words(g)) & {
            "when","if","unless","else","whether","otherwise"})
    return sum(x and not intercept(g) for g,x in zip(goals,base,strict=True))


def evaluate(model,data,swap=False,teacher=False):
    stats=defaultdict(Counter)
    details=[]
    for pair in data:
        variant=pair["variant"]
        goal=pair["goal"]
        results=[]
        for i,(f,expected,plan) in enumerate(zip(pair["worlds"],pair["jobs"],pair["plans"],strict=True)):
            oracle=World(f)
            opening=oracle.observe()
            for cmd in plan:assert oracle.step(cmd)
            model.reset()
            chosen=model.commit(goal,World(pair["worlds"][1-i]).observe() if swap else opening)
            model.opening=opening
            if teacher:
                chosen=expected
            passed=run(model,goal,f,opening,oracle,oracle=chosen if teacher else None)
            evidence=model.details
            results.append(dict(passed=passed,chosen=chosen,target=expected,correct=chosen==expected,
                                conditional=evidence["route"]=="conditional",program="program" in evidence,
                                both_options=set(evidence["alternatives"])=={JOBS[t] for t in pair["jobs"]}))
        s=stats[variant]
        s["pairs"]+=1
        s["both"]+=int(all(x["passed"] for x in results))
        s["both_chosen"]+=int(all(x["correct"] for x in results))
        s["switched"]+=int(results[0]["chosen"]!=results[1]["chosen"])
        for k in ("passed","correct","conditional","program","both_options"):
            s[k]+=sum(int(x[k]) for x in results)
        details.append(results)
    return {k:dict(stats[k]) for k in VARIANTS},details


def save(blob,name,check):
    path=HERE/name
    if path.exists() or check:
        assert path.read_bytes()==blob, name
    else:
        path.write_bytes(blob)


@torch.inference_mode()
def main(check):
    if not __debug__:raise RuntimeError("Keep assertions enabled")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    tasks=dataset()
    assert Counter(t["variant"] for t in tasks)=={k:160 for k in VARIANTS}
    base=Policy(arrays=arrays("v8"))
    prompts=[t["goal"] for _,_,t,_ in legacy("dev")]
    assert len(prompts)==2822
    probes=prompts,general_flags(base.choice,prompts)
    rows=[]
    evidence={}
    measured={}
    incumbent=None
    start=monotonic()

    def attempt(name,idea,parent,mode="v8",reader=None,motor=None,eligible=True,**options):
        nonlocal incumbent
        params=arrays(mode,reader,motor)
        model=Policy(arrays=params,engine=base.parent.engine)
        model.parent.cache=base.parent.cache
        try:
            stats,details=evaluate(model,tasks,**options)
            retain=retention(model,probes)
        except Exception as error:
            print("CRASH",name,repr(error),flush=True)
            raise
        total=sum(r["both"] for r in stats.values())
        size=storage(params)
        flags=[]
        if retain < .98*len(prompts):flags.append("legacy routing")
        if size>CAPACITY:flags.append("disk")
        if rows and stats["familiar"]["both"] < rows[0]["stats"]["familiar"]["both"]-3.2:
            flags.append("familiar pairs")
        rank=total,-size
        better=incumbent is None or rank>incumbent[0]
        status="diagnostic" if not eligible else "blocked" if flags else "keep" if better else "discard"
        record=dict(name=name,hypothesis=idea,parent=parent,mode=mode,reader=reader,motor=motor,
                    paired=total,storage_bound=size,retained=retain,stats=stats,checks_failed=flags,
                    status=status,prior_incumbent=incumbent and incumbent[1])
        rows.append(record)
        if status=="keep":incumbent=rank,name,params
        measured[name]=(rank,record)
        evidence[name]=details
        print(name,status,[r["both"] for r in stats.values()],retain,
              f"METRIC complete_pairs={total}",int(monotonic()-start),"s",flush=True)
        return record

    attempt("baseline","Frozen V8",None)
    attempt("cue","A. Promote explicit condition cues","baseline","gate")
    attempt("integer","B. Execute V8 top operands exactly","cue","integer")
    for seed in SEEDS:
        for width in (32,96):
            name=f"reader-{width}-{seed}"
            attempt(name,"C/D. Learned tags and integer programs","baseline","program",reader=name)
    # Select the strongest eligible reader before testing any motor variants.
    readers=[(r[0],name) for name,r in measured.items() if name.startswith("reader-") and not r[1]["checks_failed"]]
    best=max(readers,key=lambda r:r[0])[1] if readers else None
    for seed in SEEDS:
        for variant in ("plain","perturbed"):
            motor=f"{variant}-{seed}"
            attempt(motor,"E. Matched controller training",best or "baseline",
                    "program" if best else "v8",reader=best,motor=motor)
    # After the exploratory pass, check unknown-word abstention with the best
    # motor fixed. Compare unmodified reads to exactly matched weights.
    assert incumbent is not None
    picked=measured[incumbent[1]][1]
    for seed in SEEDS:
        for width in (32,96):
            reader=f"reader-{width}-{seed}"
            parent="matched-"+reader
            attempt(parent,"G. Unmodified tagger with selected motor",reader,"program",
                    reader=reader,motor=picked["motor"])
            attempt("ignore-"+reader,"G. Unknown words cannot supply a tag",parent,"ignore",
                    reader=reader,motor=picked["motor"])
    _,name,selected=incumbent
    winner=measured[name][1]
    for variant in ("plain","perturbed"):
        for seed in SEEDS:
            m=f"{variant}-{seed}"
            attempt("oracle-"+m,"E. Correct job, vary motor only",m,motor=m,eligible=False,teacher=True)
    attempt("wrong-reading","F. Substitute the matched opening for job choice",name,winner["mode"],
            winner["reader"],winner["motor"],eligible=False,swap=True)
    meta={p.name:read(p) for p in sorted(OUT.glob("*.json")) if p.stem.startswith(("plain-","perturbed-","reader-"))}
    from io import BytesIO
    archive=BytesIO()
    np.savez_compressed(archive,**selected)
    save(archive.getvalue(),"champion.npz",check)
    save((json.dumps(rows,indent=2,sort_keys=True)+"\n").encode(),"ledger.json",check)
    save(gzip.compress(compact(evidence).encode(),mtime=0),"decisions.json.gz",check)
    paths=("language.py","motor.py","reader.py","policy.py","development.py","search.py",
           "expressions.jsonl.gz","screen.jsonl.gz","ledger.json","decisions.json.gz",
           "PROTOCOL.md","blind/manifest.json","../v8/policy.npz","../v6/policy.npz")
    release=dict(checkpoint_sha256=digest(HERE/"champion.npz"),winner=name,candidates=meta,
                 sha256={p:digest(HERE/p) for p in paths},retention_n=len(prompts),cases=2*len(tasks),
                 selection="Highest eligible complete-pair count, then fewer bytes, then earliest.",
                 storage="Measured V8 disk plus dense extra reader tensors and 100,000 bytes of reserve.")
    save((json.dumps(release,indent=2,sort_keys=True)+"\n").encode(),"freeze.json",check)
    print("FROZEN",name,release["checkpoint_sha256"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    main(p.parse_args().check)
