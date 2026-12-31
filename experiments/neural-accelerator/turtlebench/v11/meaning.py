"""Post-freeze audit of the Grammar and Spatial Minecraft traces. No policy inference."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import re

from ..v8.spatial import JOBS
from ..v9.meaning import (SYMBOL, digest, ensure, parse_reference as parse_spatial,
                          read, signed_terms, summary as paired)
from ..v10.meaning import (SEAL as SPATIAL_SEAL, cells, comparison, decode,
                           disagreement, inspect)
from ..v10.sealed import sites as spatial, verifier as spatial_verifier
from ..world import World
from .jobs import CHALLENGER, FREEZE, HERE, MANIFEST_HASH, PROFILES, V10_HASH, frozen
from .sealed import sites as grammar, verifier as grammar_verifier
from .sealed.sites import parse_reference

ARCHIVE = HERE/"results/v11live"
MODELS = tuple(PROFILES)


def inputs(runtime,suite,model,benchmark,checkpoint):
    if runtime:
        ensure(suite=="grammar","Spatial spans several Harbor worlds. Use the archive.")
        hashes = read(runtime.with_name("model.json"))
        ensure(hashes[PROFILES[model]]==checkpoint and hashes["v11/sealed/benchmark.json"]==benchmark,
               "Incorrect deployment")
        rows = read(runtime)[model]
        outcomes = read(runtime.parents[1]/"verifier/outcomes.json")[model]
        for row,result in zip(rows,outcomes,strict=True):
            ensure((row["id"],row["session"])==(result["id"],result["session"]),"Verifier mismatch")
            row["success"] = result["success"]
        sessions = {r["session"] for r in rows}
    else:
        obj = read(ARCHIVE/suite/model/"combined.json")
        ensure(obj["checkpoint_sha256"]==checkpoint and obj["benchmark_sha256"]==benchmark
               and obj["profile"]==model,"Incorrect archive")
        rows = obj["cases"]
        sessions = {(r["archive"],r["session"]) for r in rows}
    records = {r["id"]:r for r in rows}
    ensure(len(records)==len(sessions)==len(rows)==256,"Missing or duplicate sessions")
    return records


def per_operand(ref,expr):
    """Require the correct sign, side, material and mask, allowing commutative order."""
    def sides(formula):
        left,_,right = signed_terms(formula)
        return [Counter((k,sign) for k,sign in terms if "." in k) for terms in (left,right)]
    desired = sides(ref)
    parsed = sides(expr)
    hits = [sum((a&b).values()) for a,b in zip(desired,parsed,strict=True)]
    requested = [sum(v.values()) for v in desired]
    return dict(requested=requested,recovered=hits,emitted=[sum(v.values()) for v in parsed],
                exact=[a==b for a,b in zip(desired,parsed,strict=True)])


def cue_position(goal):
    """The last two job sentences precede the finish requirement in both suites."""
    clauses = re.split(r"[.?] ",goal.lower())[-3:-1]
    positions = []
    for clause in clauses:
        found = re.findall(r"\b(?:move|travel|mine|dig|extract|place|install|put)\b",clause)
        ensure(len(found)==1,("Ambiguous cue position",clause))
        positions.append("after" if clause.startswith(found[0]+" ") else "before")
    ensure(len(positions)==2 and positions[0]==positions[1],"Unexpected mixed opening")
    return positions[0]


def diagnose(model,batch,traces,formulas,parse,predicate):
    a,b = batch
    ensure(a["truth"]!=b["truth"] and a["alternatives"]==b["alternatives"]
           and a["fixture"]["goal"]==b["fixture"]["goal"],"Unmatched request")
    rows = [traces[c["id"]] for c in batch]
    routes = [row["trace"][0]["routing"] for row in rows]
    method = routes[0]["method"]
    program = routes[0].get("program")
    ensure(method==routes[1]["method"] and program==routes[1].get("program"),
           "Program changed with observation")
    ensure((method=="v8")== (program is None),"Unexpected fallback")
    ensure(method in (("v8","slots","spatial") if model=="v10" else ("v8","slots","spatial","bound")),
           "Unexpected compiler")
    wanted = [JOBS[j] for j in a["alternatives"]]
    formula = formulas[a["rule"]]
    ref = parse(formula)
    position = cue_position(a["fixture"]["goal"])
    info = dict(pair=a["pair"],slot=a["slot"],assignment=a["assignment"],order=a["order"],
                cue_position=position,
                rule=a["rule"],group=a["group"],reference=formula,expected_jobs=wanted,
                method=method,inspectable=program is not None,episodes=[])
    expr = ([],None,[])
    if program:
        left,right = program["operands"]
        expr = left,SYMBOL[program["relation"]],right
        jobs = [JOBS[program[k]] for k in ("true_job","false_job")]
        info.update(expression=expr,jobs=jobs,structure=program["structure"],
                    **comparison(ref,expr,wanted,jobs))
    info["operands"] = per_operand(ref,expr)
    if not program:
        info["operands"]["exact"] = [False,False]
    for case,row,route in zip(batch,rows,routes,strict=True):
        first = row["trace"][0]
        obs = first["obs"]
        ensure(first["request"]==case["fixture"]["goal"] and obs==World(case["fixture"]).observe(),
               ("Input mismatch",case["id"]))
        grid,stock = decode(obs)
        truth,values,counts = inspect(ref,grid,stock)
        ensure(truth==case["truth"]==predicate(case["rule"],obs),"Reference does not agree")
        episode = dict(id=row["id"],session=row["session"],truth=truth,reference_values=values,
                       reference_counts=counts,committed=route["job"],
                       correct_job=route["job"]==wanted[int(not truth)],
                       passed=row["success"],actions=[s["action"] for s in row["trace"]])
        if program:
            result,read_values,read_counts = inspect(expr,grid,stock)
            ensure([route["true_job"],route["false_job"]]==route["alternatives"]==jobs
                   and route["truth"]==result and route["branch"]==int(not result)
                   and route["values"]==read_values and route["job"]==jobs[int(not result)],
                   ("Trace discrepancy",row["id"]))
            if method in ("spatial","bound"):
                ensure(route["counts"]==read_counts,("Material or scope count discrepancy",row["id"]))
            episode.update(computed=result,values=read_values,counts=read_counts)
        info["episodes"].append(episode)
    info["both_jobs"] = all(e["correct_job"] for e in info["episodes"])
    info["both_passed"] = all(e["passed"] for e in info["episodes"])
    if program:
        info["both_truths"] = all(e["computed"]==e["truth"] for e in info["episodes"])
        if not info["equivalent"] and info["both_passed"]:
            info["counterexample"] = disagreement(rows,ref,expr,wanted,jobs)
    return info


def summary(items):
    inspected = [r for r in items if r["inspectable"]]
    fields = ("materials","selectors","stock","constants","arithmetic","comparator","ignoring_regions")
    checks = {"same_"+key:sum(r["same_"+key] for r in inspected) for key in fields}
    cue_position = {}
    for when in ("before","after"):
        rows = [r for r in items if r["cue_position"]==when]
        cue_position[when] = dict(n=len(rows),compiled=sum(r["inspectable"] for r in rows),
                                  binding_match=sum(bool(r.get("binding_match")) for r in rows))
    all_scopes = [r["operands"] for r in items]
    sides = {}
    for side,label in enumerate(("lhs","rhs")):
        sides[label] = {k:sum(r[k][side] for r in all_scopes) for k in ("requested","recovered","emitted","exact")}
    sets = defaultdict(list)
    for r in items:
        sets[r["pair"],r["assignment"]].append(r)
    complete = [v for v in sets.values() if all(r["inspectable"] for r in v)]
    order = dict(assignments=len(sets),compiled_twice=len(complete),
                 same_binding=sum(a["jobs"]==b["jobs"] for a,b in complete),
                 binding_correct_twice=sum(a["binding_match"] and b["binding_match"] for a,b in complete),
                 predicate_correct_twice=sum(a["predicate_match"] and b["predicate_match"] for a,b in complete),
                 equivalent_twice=sum(a["equivalent"] and b["equivalent"] for a,b in complete))
    return dict(**paired(items),operands=sides,order=order,**checks,methods=dict(Counter(r["method"] for r in items)),
                cue_position=cue_position,
                dropped_rhs_region=sum(r["dropped_rhs_region"] for r in inspected),
                all_episode_passes=sum(e["passed"] for r in items for e in r["episodes"]),
                counterexamples=sum(bool(r.get("counterexample")) for r in inspected))


def audit_by_reference(base,trial):
    changed = Counter()
    for before,after in zip(base,trial,strict=True):
        ensure((before["pair"],before["slot"])==(after["pair"],after["slot"]),"Pair order changed")
        for field in ("inspectable","predicate_match","binding_match","equivalent","both_passed"):
            if before.get(field) and not after.get(field):
                changed[field+"_lost"] += 1
            if not before.get(field) and after.get(field):
                changed[field+"_gained"] += 1
        if before.get("predicate_match") is False:
            changed["old_condition_errors"] += 1
            changed["condition_fixed"] += bool(after.get("predicate_match"))
            changed["condition_fixed_with_jobs"] += bool(after.get("equivalent"))
        if before.get("binding_match") is False and before.get("both_actions_found"):
            changed["old_job_reversals"] += 1
            changed["binding_fixed"] += bool(after.get("binding_match"))
            changed["binding_fixed_with_condition"] += bool(after.get("equivalent"))
    return dict(changed)


def template_sensitivity(cases,forms,formulas,models):
    """Descriptive sensitivity to repeated action wording, apart from the primary layout analysis."""
    by_pair = {}
    for c in cases:
        condition = formulas[c["rule"]]
        prefix = c["fixture"]["goal"]
        code, = [n for n,(pattern,*_) in enumerate(forms,1)
                 if prefix.startswith(pattern.format(p=condition,P=condition.capitalize()))]
        ensure(by_pair.setdefault(c["pair"],code)==code,"Mismatched wording in pair")
    ensure(len(by_pair)==32 and Counter(by_pair.values())==Counter({i:4 for i in range(1,9)}),
           "Unexpected template replication")
    table = []
    for i,(intro,yes,no) in enumerate(forms,1):
        counts = {}
        for model,data in models.items():
            requests = [r for r in data["requests"] if by_pair[r["pair"]]==i]
            assignments = defaultdict(list)
            for r in requests:
                assignments[r["pair"],r["assignment"]].append(r)
            ensure(len(assignments)==8 and all(len(v)==2 for v in assignments.values()),
                   "Expected eight assignments per action template")
            counts[model] = sum(a["both_passed"] and b["both_passed"] for a,b in assignments.values())
        table.append(dict(template=i,intro=intro,positive=yes,negative=no,complete=counts))
    changes = {}
    for a,b in combinations(models,2):
        deltas = [r["complete"][b]-r["complete"][a] for r in table]
        null = [0]
        for d in deltas:
            null = [s+e for s in null for e in (d,-d)]
        observed = sum(deltas)
        changes[f"{a}_to_{b}"] = dict(delta=observed,wins=sum(d>0 for d in deltas),
            losses=sum(d<0 for d in deltas),ties=deltas.count(0),
            p_swap=sum(abs(s)>=abs(observed) for s in null)/len(null),
            omit_one_deltas=[observed-d for d in deltas])
    return dict(n=8,assignments_per_template=8,templates=table,comparisons=changes)


def analyze(runtime,suite):
    if suite=="grammar":
        root,seal,sites,verifier,parse = HERE,MANIFEST_HASH,grammar,grammar_verifier,parse_reference
    else:
        root,seal,sites,verifier,parse = HERE.parent/"v10",SPATIAL_SEAL,spatial,spatial_verifier,parse_spatial
    manifest = root/"sealed/manifest.json"
    ensure(digest(manifest)==seal,"Manifest changed")
    meta = read(manifest)
    ensure(digest(root/"sealed/benchmark.json")==meta["sha256"],"Benchmark changed")
    for name,expected in meta["source_sha256"].items():
        ensure(digest(root/"sealed"/name)==expected,"Source changed")
    formulas = {name:expr for rules in sites.RULES.values() for name,_,expr,_ in rules}
    pairs = defaultdict(list)
    cases = read(root/"sealed/benchmark.json")["cases"]
    for c in cases:
        pairs[c["pair"],c["slot"]].append(c)
    ensure(len(pairs)==128,"Unexpected coverage")
    pins = {"v10":V10_HASH,"v11":frozen(),CHALLENGER:read(FREEZE)["challenger_sha256"]}
    models = {}
    for model in MODELS:
        traces = inputs(runtime,suite,model,meta["sha256"],pins[model])
        items = [diagnose(model,batch,traces,formulas,parse,verifier.predicate) for batch in pairs.values()]
        by_group = {g:summary([r for r in items if r["group"]==g]) for g in sites.RULES}
        models[model] = dict(checkpoint=pins[model],summary=summary(items),by_group=by_group,requests=items)
    common = [rows for rows in zip(*(models[m]["requests"] for m in MODELS),strict=True)
              if all(r["inspectable"] for r in rows)]
    shared = {}
    for i,model in enumerate(MODELS):
        records = [p[i] for p in common]
        shared[model] = dict(n=len(common),**{k:sum(r[k] for r in records)
            for k in ("equivalent","predicate_match","binding_match","same_selectors","both_passed")})
    changes = {f"{a}_to_{b}":audit_by_reference(models[a]["requests"],models[b]["requests"])
               for a,b in combinations(MODELS,2)}
    words = {name:q for rules in sites.RULES.values() for name,q,*_ in rules}
    sensitivity = template_sensitivity(cases,sites.FORMS,words,models)
    return dict(benchmark=meta["sha256"],models=models,shared_coverage=shared,
                changes=changes,template_sensitivity=sensitivity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime",type=Path,help="Grammar agent/submission.json with adjacent verifier")
    parser.add_argument("--check",action="store_true",help="Reconstruct and verify the saved analysis")
    parser.add_argument("--spatial",action="store_true",help="Evaluate the repeated Spatial suite")
    args = parser.parse_args()
    report = analyze(args.runtime,"spatial" if args.spatial else "grammar")
    dest = HERE/("spatial-meaning.json" if args.spatial else "meaning.json")
    text = json.dumps(report,indent=2,sort_keys=True)+"\n"
    if args.check:
        ensure(dest.read_text()==text,"Semantic checks changed")
    else:
        with dest.open("x") as out:
            out.write(text)
    print("Shared compiled requests",report["shared_coverage"])
    for name,data in report["models"].items():
        print(name,data["summary"])


if __name__=="__main__":
    main()
