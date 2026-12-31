"""Generate an offline role and goal inspector from two matched Minecraft archives."""
from collections import defaultdict
import csv
import io
import json
import sys
import torch

from ..v8.spatial import JOBS
from ..v9.comparison import ORDER
from ..v10.meaning import cells
from .comparison import SIZES
from .jobs import HERE, PROFILES, read, CHALLENGER, frozen
from .curve import VERSIONS, ITERATIONS
from .policy import Policy
from .frame import interval
from .effects import inspect as realization
from .diagnosis import decode, boundary, inspect, gold, meaning

MODELS=tuple(PROFILES)
ALL=tuple(VERSIONS)
CURVE=HERE/"results/v17curve"
FOLDER=HERE/"results/v17live"


def details(row):
    trace=row["trace"]
    return dict(ok=row["success"],path=[s["action"] for s in trace],
                session=row["session"],world=row["archive"],routing=trace[0].get("routing"),
                errors=row["errors"],elapsed_ms=row["elapsed_ms"])


def records(s,m):
    folder=FOLDER if m in MODELS or m=="reference" else CURVE
    return {r["id"]:r for r in read(folder/s/m/"combined.json")["cases"]}


def annotations(model,rows,labels):
    reader=None if model=="v14" else Policy(weights=HERE.parent/{**PROFILES,**ITERATIONS}[model])
    table={}
    cache={}
    for key,row in rows.items():
        annotation=labels[key]
        text=row["fixture"]["goal"]
        event=row["trace"][0]
        routing=event["routing"]
        p=routing.get("program")
        match=meaning(p,annotation)
        data=dict(expression=match.get("expression"),exact=match["equivalent"] if p else None,
                  predicate=match.get("predicate_match"),binding=match.get("binding_match"))
        if p:
            truth,values,counts=inspect(data["expression"],*decode(event["obs"]))
            assert truth==routing["truth"] and values==routing["values"]
            data.update(values=values,counts=counts,computed=truth)
        if reader:
            if text not in cache:
                tags,regions=reader.annotate(annotation["tokens"])
                cache[text]=dict(regions=regions,span=interval(regions),tags=tags)
            data.update(cache[text])
            if routing["method"]=="framed":
                assert data["regions"]==p["regions"] and list(data["span"])==p["span"]
                assert p["goals"][routing["branch"]]==routing["objective"]
        if routing.get("method")=="framed":
            data.update(realization=realization(row))
        table[key]=data
    return table


def assignments(s,profiles,curve,masks):
    labels={key:gold(v) for key,v in profiles["v14"].items()}
    audit={m:annotations(m,profiles[m],labels) for m in ALL}
    examples=defaultdict(list)
    for key,v in profiles["v14"].items():
        episodes={m:details(rows[key]) for m,rows in profiles.items()}
        item={k:v[k] for k in ("id","assignment","pair","site","group","family","truth","order","rule","binding")}
        obs=v["trace"][0]["obs"]
        panel,stock=decode(obs)
        ref=boundary.parse_reference(labels[key]["reference"])
        truth,values,counts=inspect(ref,panel,stock)
        assert truth==v["truth"]
        item.update(labels=labels[key],reference=ref,reference_values=values,reference_counts=counts)
        for m in ALL:
            a=episodes[m]["audit"]=audit[m][key]
            for expr in [a["expression"],ref]:
                if expr:
                    for term,sign in expr[0]+expr[2]:
                        if "." in term:
                            masks[term]=[f"{d},{c}" for d,c in cells(term)[1]]
        item.update(goal=v["fixture"]["goal"],expected=JOBS[v["job"]],observation=obs,
                    panel={f"{d},{c}":mat for (d,c),mat in panel.items()},
                    alternatives=[JOBS[j] for j in v["alternatives"]],models=episodes)
        examples[v["pair"],v["assignment"]].append(item)
    quads=[sorted(batch,key=lambda v:(v["site"],ORDER.index(v["order"])))
           for _,batch in sorted(examples.items())]
    assert len(quads)==64 and all(len(g)==4 for g in quads)
    for m in ALL:
        assert sum(all(x["models"][m]["ok"] for x in g) for g in quads)==curve[m]["complete"]
        assert sum(x["models"][m]["ok"] for g in quads for x in g)==curve[m]["passed"]
    return quads


def writer(models):
    output=io.StringIO()
    csvout=csv.writer(output,lineterminator="\n")
    csvout.writerow(["suite","id","group","order","goal","expected_job"]+
                    [m+"_"+n for m in models for n in ("passed","job","route","method","commands","errors","archive","world","session","elapsed_ms")])
    def append(s,profiles):
        for key,v in profiles["v14"].items():
            line=[s,key,v["group"],v.get("order",""),v["fixture"]["goal"],JOBS[v["job"]] if "job" in v else ""]
            for m in models:
                row=profiles[m][key]
                e=details(row)
                r=e["routing"]
                line.extend([e["ok"],r["job"],r["route"],r.get("method","v8")," ".join(e["path"]),
                             json.dumps(e["errors"]),"v17live" if m in MODELS else "v17curve",row["archive"],e["session"],e["elapsed_ms"]])
            csvout.writerow(line)
    return output,append


@torch.inference_mode()
def assemble():
    torch.set_num_threads(1)
    frozen()
    diagnoses=read(HERE/"diagnosis.json")["suites"]
    probes=[q["counterexample"] for q in diagnoses["boundary"]["models"][CHALLENGER]["requests"]
            if q.get("counterexample")]
    assert len(probes)==5 and all(len(p["edit"]["swap"])==2 for p in probes)
    data=read(FOLDER/"comparison.json")
    curve=read(CURVE/"summary.json")["suites"]
    trials={s:r["models"] for s,r in curve.items()}
    freeze=read(HERE/"freeze.json")
    main,append=writer(MODELS)
    series,add=writer(ALL)
    suites,examples,masks,summary={},{},{},{}
    for s in SIZES:
        results=data["suites"][s]
        suites[s]=dict(n=results["n"],comparisons=results["episodes"],extra=results["extra"],
                       full=results.get("all_four"),models={})
        for m in MODELS:
            item=results["models"][m]
            suites[s]["models"][m]=dict(passed=item["passed"],complete=item.get("order",{}).get("complete"))
        profiles={m:records(s,m) for m in MODELS}
        append(s,profiles)
        if s in ("boundary","grammar"):
            profiles.update({m:records(s,m) for m in ALL if m not in MODELS})
            if s=="boundary":
                profiles["reference"]=records(s,"reference")
            add(s,profiles)
            examples[s]=assignments(s,profiles,trials[s],masks)
            semantics=diagnoses[s]
            summary[s]={m:semantics["models"][m]["summary"] for m in MODELS}
    bench={m:read(HERE/("port/"+folder+"/summary.json"))["cases"]
           for m,folder in (("v17","evidence"),(CHALLENGER,"challenger-evidence"))}
    stats={f'v{r["version"]}':dict(dev=r['dev']['complete'],old=r['earlier']['complete'],
                 size=r.get("bytes",4543232),training=r.get("training",{}).get("examples",58000),
                 conflicts=r["dev"]["conflicts"],passed=r["dev"]["passed"],radius=r.get("training",{}).get("radius",2))
           for r in (freeze["v14"],*freeze["candidates"])}
    return dict(probes=probes,suites=suites,curve=trials,summary=summary,masks=masks,selection=stats,models=ALL,
                gates=data["gates"],challenger_gates=data["challenger_gates"],challenger=CHALLENGER,
                examples=examples,onboard=bench,reference=data["suites"]["boundary"]["models"]["reference"]["passed"],
                effects=read(HERE/"effects.json")["suites"],components=read(HERE/"components.json")["suites"]),main.getvalue(),series.getvalue()


if __name__=="__main__":
    report, table, series = assemble()
    blob = json.dumps(report, separators=(",",":")).replace("<","\\u003c")
    html = (HERE/"review.template").read_text().replace("__EVIDENCE__",blob)
    for path, value in [(HERE/"index.html",html),(FOLDER/"episodes.csv",table),(CURVE/"versions.csv",series)]:
        if "--check" in sys.argv:
            assert path.read_text()==value
        else:
            path.write_text(value)
