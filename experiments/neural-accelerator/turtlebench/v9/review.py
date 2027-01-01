"""Export a self-contained comparison notebook plus a full per-episode CSV."""
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import sys

from ..v8.spatial import JOBS
from .comparison import HERE, SIZES, source, read, ORDER

MODELS = ("v8", "lab", "v9")
FOLDER = HERE/"results/v9live"


def details(row):
    trace = row["trace"]
    return dict(ok=row["success"], path=[s["action"] for s in trace],
                routing=trace[0].get("routing"), errors=row["errors"])


def assemble():
    data = read(FOLDER/"comparison.json")
    semantics = read(HERE/"meaning.json")
    audit = {e["id"]:dict(reference=r["reference"], values=e["reference_values"],
                           expression=r.get("expression"), exact=r.get("equivalent"))
             for r in semantics["models"]["v9"]["requests"] for e in r["episodes"]}
    suites = {}
    examples = defaultdict(list)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["suite", "id", "group", "order", "goal", "expected_job"]+
                    [m+"_"+n for m in MODELS for n in ("passed","job","route","method","commands")])
    for s in SIZES:
        results = data["suites"][s]
        suites[s] = dict(n=results["n"], comparisons=results["episodes"],
                          controls=results["controls"], models={})
        for m in MODELS:
            item = results["models"][m]
            suites[s]["models"][m] = dict(passed=item["passed"], pairs=item.get("twins",{}).get("both"))
        profiles = {m:{r["id"]:r for r in read(source(FOLDER,s,m))["cases"]} for m in MODELS}
        if s=="order":
            profiles["reference"] = {r["id"]:r for r in read(source(FOLDER,s,"reference"))["cases"]}
        for key, v in profiles["v9"].items():
            episodes = {m:details(rows[key]) for m,rows in profiles.items()}
            goal = v["fixture"]["goal"]
            target = JOBS[v["job"]] if "job" in v else ""
            line = [s,key,v["group"],v.get("order",""),goal,target]
            for m in MODELS:
                e = episodes[m]
                r = e["routing"]
                line.extend([e["ok"], r["job"], r["route"], r.get("method","v8"), " ".join(e["path"])])
            writer.writerow(line)
            if s=="order":
                item = {k:v[k] for k in ("id","assignment","pair","site","group","family","truth","order","rule","binding")}
                item.update(goal=goal, expected=target, audit=audit[key], observation=v["trace"][0]["obs"],
                            alternatives=[JOBS[j] for j in v["alternatives"]], models=episodes)
                examples[v["pair"],v["assignment"]].append(item)
    quads = [sorted(batch,key=lambda v:(v["site"], ORDER.index(v["order"])))
             for _,batch in sorted(examples.items())]
    assert len(quads)==64 and all(len(g)==4 for g in quads)
    order = data["suites"]["order"]
    assert all(sum(all(x["models"][m]["ok"] for x in group) for group in quads)
               ==order["models"][m]["order"]["complete"] for m in MODELS)
    return dict(suites=suites, shared=semantics["shared_coverage"],
                position=read(HERE/"results/v9position/summary.json")["position"], gates=data["gates"], checks=order["all_four"], examples=quads,
                order={m:order["models"][m]["order"] for m in MODELS},
                reference=order["models"]["reference"]["passed"],
                seeds=read(HERE/"prefix.json"), onboard=read(HERE/"port/evidence/summary.json")["cases"]), output.getvalue()


if __name__=="__main__":
    report, table = assemble()
    blob = json.dumps(report, separators=(",",":")).replace("<","\\u003c")
    html = (HERE/"review.template").read_text().replace("__EVIDENCE__",blob)
    for path, value in [(HERE/"index.html",html),(FOLDER/"episodes.csv",table.replace("\r\n","\n"))]:
        if "--check" in sys.argv:
            assert path.read_text()==value
        else:
            path.write_text(value)
