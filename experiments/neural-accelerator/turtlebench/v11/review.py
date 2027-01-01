"""Offline viewer, nine-suite score table and two-suite version history."""
from collections import defaultdict
import csv
import io
import json
import sys

from ..v8.spatial import JOBS
from ..v9.comparison import ORDER
from .comparison import SIZES
from .jobs import HERE, PROFILES, read, CHALLENGER
from .meaning import decode, parse_reference, parse_spatial, cells, diagnose, grammar, grammar_verifier, spatial, spatial_verifier

MODELS = tuple(PROFILES)
ALL = tuple(f"v{i}" for i in range(10,17))
CURVE = HERE/"results/v11curve"
FOLDER = HERE/"results/v11live"


def details(row):
    trace = row["trace"]
    return dict(ok=row["success"], path=[s["action"] for s in trace],
                session=row["session"], routing=trace[0].get("routing"), errors=row["errors"])


def records(s,m):
    folder=FOLDER if m in MODELS or m=="reference" else CURVE
    return {r["id"]:r for r in read(folder/s/m/"combined.json")["cases"]}


def inspect(s,model,rows):
    if s=="grammar":
        root,sites,verify,parse=HERE,grammar,grammar_verifier,parse_reference
    else:
        root,sites,verify,parse=HERE.parent/"v10",spatial,spatial_verifier,parse_spatial
    formulas={name:x for group in sites.RULES.values() for name,_,x,_ in group}
    batches=defaultdict(list)
    for c in read(root/"sealed/benchmark.json")["cases"]:
        batches[c["pair"],c["slot"]].append(c)
    table={}
    for batch in batches.values():
        r=diagnose(model,batch,rows,formulas,parse,verify.predicate)
        for e in r["episodes"]:
            table[e["id"]]=dict(reference=parse(r["reference"]),cue=r["cue_position"],
                reference_values=e["reference_values"],reference_counts=e["reference_counts"],
                expression=r.get("expression"),exact=r.get("equivalent"),
                predicate=r.get("predicate_match"),binding=r.get("binding_match"),
                values=e.get("values"),counts=e.get("counts"),computed=e.get("computed"))
    return table


def assignments(s,profiles,curve,masks):
    audit={m:inspect(s,m,profiles[m]) for m in ALL}
    examples=defaultdict(list)
    for key,v in profiles["v10"].items():
        episodes={m:details(rows[key]) for m,rows in profiles.items()}
        item={k:v[k] for k in ("id","assignment","pair","site","group","family","truth","order","rule","binding")}
        obs=v["trace"][0]["obs"]
        panel,_=decode(obs)
        for m in ALL:
            a=episodes[m]["audit"]=audit[m][key]
            for expr in [a["expression"],a["reference"]]:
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
                    [m+"_"+n for m in models for n in ("passed","job","route","method","commands","errors","world","session")])
    def append(s,profiles):
        for key,v in profiles["v10"].items():
            line=[s,key,v["group"],v.get("order",""),v["fixture"]["goal"],JOBS[v["job"]] if "job" in v else ""]
            for m in models:
                row=profiles[m][key]
                e=details(row)
                r=e["routing"]
                line.extend([e["ok"],r["job"],r["route"],r.get("method","v8")," ".join(e["path"]),
                             json.dumps(e["errors"]),row["archive"],e["session"]])
            csvout.writerow(line)
    return output,append


def assemble():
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
        if s in ("grammar","spatial"):
            profiles.update({m:records(s,m) for m in ALL if m not in MODELS})
            if s=="grammar":
                profiles["reference"]=records(s,"reference")
            add(s,profiles)
            examples[s]=assignments(s,profiles,trials[s],masks)
            semantics=read(HERE/("meaning.json" if s=="grammar" else "spatial-meaning.json"))
            summary[s]={m:semantics["models"][m]["summary"] for m in MODELS}
    bench={m:read(HERE/("port/"+folder+"/summary.json"))["cases"]
           for m,folder in (("v11","evidence"),(CHALLENGER,"challenger-evidence"))}
    stats={f'v{r["version"]}':dict(dev=r['dev']['complete'],old=r['earlier']['complete'],
                 size=r.get('bytes'),training=r.get('training',{}).get('examples'))
           for r in (freeze["v10"],*freeze["candidates"])}
    return dict(suites=suites,curve=trials,summary=summary,masks=masks,selection=stats,models=ALL,
                gates=data["gates"],challenger_gates=data["challenger_gates"],challenger=CHALLENGER,
                examples=examples,onboard=bench,reference=data["suites"]["grammar"]["models"]["reference"]["passed"],
                components=read(HERE/"components.json")["suites"]),main.getvalue(),series.getvalue()


if __name__=="__main__":
    report, table, series = assemble()
    blob = json.dumps(report, separators=(",",":")).replace("<","\\u003c")
    html = (HERE/"review.template").read_text().replace("__EVIDENCE__",blob)
    for path, value in [(HERE/"index.html",html),(FOLDER/"episodes.csv",table),(CURVE/"versions.csv",series)]:
        if "--check" in sys.argv:
            assert path.read_text()==value
        else:
            path.write_text(value)
