"""Offline Spatial viewer and the complete eight-suite episode table."""
from collections import defaultdict
import csv
import io
import json
import sys

from ..v8.spatial import JOBS
from ..v9.comparison import ORDER
from .comparison import SIZES
from .jobs import HERE, read
from .meaning import decode, parse_reference, cells

MODELS = ("v9","v10")
FOLDER = HERE/"results/v10live"


def details(row):
    trace = row["trace"]
    return dict(ok=row["success"], path=[s["action"] for s in trace],
                session=row["session"], routing=trace[0].get("routing"), errors=row["errors"])


def inspect(semantics,model):
    table = {}
    for r in semantics["models"][model]["requests"]:
        for e in r["episodes"]:
            table[e["id"]] = dict(reference=parse_reference(r["reference"]),
                reference_values=e["reference_values"], reference_counts=e["reference_counts"],
                expression=r.get("expression"), exact=r.get("equivalent"),
                predicate=r.get("predicate_match"), binding=r.get("binding_match"),
                values=e.get("values"), counts=e.get("counts"), computed=e.get("computed"))
    return table


def assemble():
    data = read(FOLDER/"comparison.json")
    semantics = read(HERE/"meaning.json")
    audit = {m:inspect(semantics,m) for m in MODELS}
    suites, masks = {}, {}
    examples = defaultdict(list)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["suite","id","group","order","goal","expected_job"]+
                    [m+"_"+n for m in MODELS for n in ("passed","job","route","method","commands","errors","world","session")])
    for s in SIZES:
        results = data["suites"][s]
        suites[s] = dict(n=results["n"], comparisons=results["episodes"], models={})
        for m in MODELS:
            item = results["models"][m]
            suites[s]["models"][m] = dict(passed=item["passed"], pairs=item.get("twins",{}).get("both"),
                                          complete=item.get("order",{}).get("complete"))
        profiles = {m:{r["id"]:r for r in read(FOLDER/s/m/"combined.json")["cases"]}
                    for m in (MODELS+("reference",) if s=="spatial" else MODELS)}
        for key,v in profiles["v10"].items():
            episodes = {m:details(rows[key]) for m,rows in profiles.items()}
            goal = v["fixture"]["goal"]
            target = JOBS[v["job"]] if "job" in v else ""
            line = [s,key,v["group"],v.get("order",""),goal,target]
            for m in MODELS:
                e = episodes[m]
                r = e["routing"]
                line.extend([e["ok"],r["job"],r["route"],r.get("method","v8")," ".join(e["path"]),
                             json.dumps(e["errors"]),profiles[m][key]["archive"],e["session"]])
            writer.writerow(line)
            if s=="spatial":
                item = {k:v[k] for k in ("id","assignment","pair","site","group","family","truth","order","rule","binding")}
                obs = v["trace"][0]["obs"]
                panel,_ = decode(obs)
                for m in MODELS:
                    a = episodes[m]["audit"] = audit[m][key]
                    for expr in [a["expression"],a["reference"]]:
                        if expr:
                            for term,sign in expr[0]+expr[2]:
                                if "." in term:
                                    masks[term] = [f"{d},{c}" for d,c in cells(term)[1]]
                item.update(goal=goal,expected=target,observation=obs,
                            panel={f"{d},{c}":mat for (d,c),mat in panel.items()},
                            alternatives=[JOBS[j] for j in v["alternatives"]],models=episodes)
                examples[v["pair"],v["assignment"]].append(item)
    quads = [sorted(batch,key=lambda v:(v["site"],ORDER.index(v["order"])))
             for _,batch in sorted(examples.items())]
    assert len(quads)==64 and all(len(g)==4 for g in quads)
    spatial = data["suites"]["spatial"]
    assert all(sum(all(x["models"][m]["ok"] for x in group) for group in quads)
               ==spatial["models"][m]["order"]["complete"] for m in MODELS)
    return dict(suites=suites,masks=masks,totals=read(HERE/"results/v10totals/summary.json"),
                gates=data["gates"],checks=spatial["all_four"],examples=quads,
                order={m:spatial["models"][m]["order"] for m in MODELS},
                audit={m:semantics["models"][m]["summary"] for m in MODELS},
                groups={m:semantics["models"][m]["by_group"] for m in MODELS},
                reference=spatial["models"]["reference"]["passed"],
                onboard=read(HERE/"port/evidence/summary.json")["cases"]),output.getvalue()


if __name__=="__main__":
    report, table = assemble()
    blob = json.dumps(report, separators=(",",":")).replace("<","\\u003c")
    html = (HERE/"review.template").read_text().replace("__EVIDENCE__",blob)
    for path, value in [(HERE/"index.html",html),(FOLDER/"episodes.csv",table.replace("\r\n","\n"))]:
        if "--check" in sys.argv:
            assert path.read_text()==value
        else:
            path.write_text(value)
