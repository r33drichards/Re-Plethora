"""Build a self-contained report from the two archived Minecraft runs."""
import csv
import io
import json
import sys
from statistics import median

import torch

from ..v8.spatial import JOBS
from ..v9.slots import words
from ..v10.meaning import decode
from .comparison import SIZES
from .curve import VERSIONS, ITERATIONS
from .jobs import HERE, BENCH, PROFILES, CHALLENGER, read, frozen
from .policy import Policy

PRIMARY=tuple(PROFILES)
ALL=tuple(VERSIONS)
SERIES=HERE/"results/v26curve"
MAIN=HERE/"results/v26live"


def records(s,m):
    folder=MAIN if m in PRIMARY or m=="reference" else SERIES
    return {r["id"]:r for r in read(folder/s/m/"combined.json")["cases"]}


def expected(row):
    job=row.get("job")
    if job is None:
        return ""
    return "stop" if job==-1 else JOBS[job]


def receipt(row):
    step=row["trace"][0]
    return dict(ok=row["success"],path=[s["action"] for s in row["trace"]],session=row["session"],
                world=row["archive"],routing=step.get("routing"),errors=row["errors"],ms=row["elapsed_ms"])


def writer(models):
    output=io.StringIO()
    csvout=csv.writer(output,lineterminator="\n")
    csvout.writerow(["suite","id","group","order","goal","expected_job"]+
                    [m+"_"+n for m in models for n in ("passed","job","route","method","reason","commands",
                                                      "errors","archive","world","session","elapsed_ms")])
    def append(s,profiles):
        for key,v in profiles["v23"].items():
            line=[s,key,v["group"],v.get("order",""),v["fixture"]["goal"],expected(v)]
            for m in models:
                e=receipt(profiles[m][key])
                r=e["routing"]
                line.extend([e["ok"],r["job"],r["route"],r.get("method","v8"),r.get("reason")," ".join(e["path"]),
                             json.dumps(e["errors"]),"v26live" if m in PRIMARY else "v26curve",
                             e["world"],e["session"],e["ms"]])
            csvout.writerow(["'"+t if isinstance(t,str) and t.lstrip().startswith(("=","-","+","@")) else t for t in line])
    return output,append


def examples(profiles,diagnosis):
    table={}
    for key,r in sorted(profiles["v23"].items()):
        obs=r["trace"][0]["obs"]
        panel,stock=decode(obs)
        item={k:r[k] for k in ("pair","order","rule","assignment","truth","group","binding","site","id")}
        item.update(goal=r["fixture"]["goal"],stock=stock,expected=expected(r),obs=obs,
                    panel={f"{d},{c}":mat for (d,c),mat in panel.items()},
                    models={m:receipt(profile[key]) for m,profile in profiles.items()})
        table[key]=item
    for m in ALL:
        # Recompute local token labels solely for inspection. All decisions,
        # commands, timings and outcomes come from archived live sessions.
        reader=None if m=="v23" else Policy(weights=BENCH/{**PROFILES,**ITERATIONS}[m])
        for q in diagnosis[m]["requests"]:
            labels=reader.annotate26(words(q["text"])) if reader else None
            for e in q["episodes"]:
                item=table[e["id"]]
                assert q["text"]==item["goal"]
                a=item["models"][m]
                assert e["passed"]==a["ok"] and (e["expected"] or "stop")==item["expected"]
                item.update(formula=q["formula"],reference=q["reference"],values=e.get("reference_values"),
                            counts=e.get("reference_counts"),jobs=q["expected_jobs"],subtype=q["subtype"])
                a.update(expression=q["expression"],equivalent=q.get("equivalent"),labels=labels,
                         swap=q.get("counterexample"))
    assert len(table)==256 and all(len(r["models"])==len(ALL)+1 for r in table.values())
    return list(table.values())


@torch.inference_mode()
def assemble():
    torch.set_num_threads(1)
    frozen()
    comparison=read(MAIN/"comparison.json")
    diagnosis=read(HERE/"diagnosis.json")["models"]
    curve=read(SERIES/"summary.json")["suites"]
    freeze=read(HERE/"freeze.json")
    main,append=writer(PRIMARY)
    allcsv,add=writer(ALL)
    suites={}
    for s,n in SIZES.items():
        raw=comparison["suites"][s]
        profiles={m:records(s,m) for m in PRIMARY}
        append(s,profiles)
        suite=suites[s]=dict(n=n,models={},v26=raw["episodes"],v31=raw["extra"]["challenger_vs_v23"]["episodes"])
        for m,profile in profiles.items():
            result=raw["models"][m]
            assert n==len(profile) and result["passed"]==sum(r["success"] for r in profile.values())
            suite["models"][m]=dict(passed=result["passed"],complete=result.get("order",{}).get("complete"),
                median_ms=median(r["elapsed_ms"] for r in profile.values()),
                stops=sum(r["trace"][0]["routing"]["route"]=="abstain" for r in profile.values()))
        if s in ("math","boundary"):
            profiles.update({m:records(s,m) for m in ALL if m not in PRIMARY})
            add(s,profiles)
            for m in ALL:
                assert curve[s]["models"][m]["passed"]==sum(r["success"] for r in profiles[m].values())
            if s=="math":
                profiles["reference"]=records(s,"reference")
                rows=examples(profiles,diagnosis)
    selected={f'v{v["version"]}':dict(dev=v["dev"],earlier=v["earlier"]["complete"],bytes=v.get("bytes"),
             retained=v.get("retained"),training={k:val for k,val in v.get("training",{}).items() if k!="curve"})
             for v in [freeze["v23"],*freeze["candidates"]]}
    bench={m:read(HERE/"port"/folder/"summary.json")["cases"] for m,folder in
           [("v26","evidence"),(CHALLENGER,"challenger-evidence")]}
    diag={m:{k:v for k,v in d.items() if k in ("summary","groups","families")} for m,d in diagnosis.items()}
    ablation={m:v["groups"] for m,v in read(HERE/"ablation.json").items()}
    report=dict(suites=suites,primary=PRIMARY,versions=ALL,episodes=rows,dev=selected,onboard=bench,
                gates={"v26":comparison["gates"],CHALLENGER:comparison["challenger_gates"]},
                attempts=read(HERE/"port/attempts.json"),
                math=comparison["suites"]["math"]["supported_four"],chosen=CHALLENGER,
                curve={s:r["models"] for s,r in curve.items()},diagnosis=diag,ablation=ablation)
    return report,main.getvalue(),allcsv.getvalue()


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    report,table,versions=assemble()
    blob=json.dumps(report,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    html=(HERE/"review.template").read_text().replace("__EVIDENCE__",blob)
    for path,value in [(HERE/"index.html",html),(MAIN/"episodes.csv",table),(SERIES/"versions.csv",versions)]:
        if "--check" in sys.argv:
            assert path.read_text()==value
        else:
            path.write_text(value)
