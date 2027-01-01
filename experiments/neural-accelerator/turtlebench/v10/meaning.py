"""Post-freeze semantic checks on Spatial Minecraft traces. No policy inference."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import re
from pathlib import Path

from ..v8.spatial import JOBS
from ..v9.meaning import (ALIASES, COMPARE, SYMBOL, canonical, digest, ensure,
                          parse_reference, read, signed_terms, summary as paired)
from ..world import HEADINGS, DIRECTIONS, World
from .sealed.sites import RULES
from .sealed.verifier import predicate

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE/"results/v10live/spatial"
DEST = HERE/"meaning.json"
SEAL = "32456cc5de7aff505550e848390d6e3df5a9f1ce3dcaa7d36103a4fa6020668b"
MODELS = ("v9","v10")
REGIONS = {
    "total": lambda d,c: True,
    "left": lambda d,c: c<0, "right": lambda d,c: c>0, "center": lambda d,c: c==0,
    "near": lambda d,c: d==3, "far": lambda d,c: d==5, "midrow": lambda d,c: d==4,
    "west_edge": lambda d,c: c==-2, "east_edge": lambda d,c: c==2,
}
FRAME = [(d,c) for d in (3,4,5) for c in (-2,-1,0,1,2)]
BLOCKS = ("diamond_block","gold_block","iron_block","emerald_block","stone","cobblestone")


def decode(obs):
    """Inspect raw blocks on the fixed panel. Independent of the learned reader."""
    h = HEADINGS.index(obs["facing"])
    fx,_,fz = DIRECTIONS[h]
    rx,_,rz = DIRECTIONS[(h+1)%4]
    grid = {}
    for x,y,z,name in obs["blocks"]:
        if y==0 and name in BLOCKS:
            pos = (fx*x+fz*z,rx*x+rz*z)
            ensure(pos in FRAME and pos not in grid,"Bad display")
            grid[pos] = name
    (a,first,n),(b,second,m) = obs["items"]
    ensure((a,first,b,second)==(1,"bricks",2,"glass"),"Unexpected stock")
    return grid,dict(first=n,second=m,inventory=n+m,fuel=obs["fuel"],loose=0)


def cells(key):
    material,*scopes = key.split(".")
    ensure(material in BLOCKS and scopes,("Unknown cell mask",key))
    return material,[pos for pos in FRAME if all(REGIONS[s](*pos) for s in scopes)]


def count(key,grid,stock):
    if key.isdigit():
        return int(key)
    if "." not in key:
        return stock[ALIASES.get(key,key)]
    material,positions = cells(key)
    return sum(grid.get(pos)==material for pos in positions)


def inspect(expr,grid,stock):
    lhs,op,rhs = expr
    counts = [[count(key,grid,stock) for key,_ in side] for side in (lhs,rhs)]
    values = [sum(n*sign for n,(_,sign) in zip(ns,terms,strict=True))
              for ns,terms in zip(counts,(lhs,rhs),strict=True)]
    return COMPARE[op](*values),values,counts


def expand(expr):
    """Each region count is a sum of material indicators on the same 15 positions."""
    def expand_side(side):
        out = []
        for key,sign in side:
            if "." in key:
                material,positions = cells(key)
                out.extend((f"{material}@{d},{c}",sign) for d,c in positions)
            elif key=="inventory":
                out.extend([("first",sign),("second",sign)])
            else:
                out.append((key,sign))
        return out
    left,op,right = expr
    return expand_side(left),op,expand_side(right)


def dimensions(expr):
    """Unordered material and selector lists plus the arithmetic on each side."""
    a,_,b = signed_terms(expr)
    selectors = sorted(k for k,_ in a+b if "." in k)
    return dict(materials=sorted(k.split(".")[0] for k in selectors), selectors=selectors,
                stock=sorted(k for k,_ in a+b if "." not in k and not k.isdigit()),
                constants=sorted(k for k,_ in a+b if k.isdigit()),
                arithmetic=[sorted(s for k,s in terms) for terms in (a,b)])


def unscoped(expr, right_only=False):
    """For diagnosis only, replace the indicated region tests by material totals."""
    left,op,right = expr
    def strip(terms):
        return [(key.split(".")[0]+".total" if "." in key else key,sign) for key,sign in terms]
    return (left if right_only else strip(left)),op,strip(right)


def comparison(ref,expr,expected,jobs):
    want,actual = dimensions(ref),dimensions(expr)
    same = {f"same_{k}":want[k]==actual[k] for k in want}
    gold,learned = expand(ref),expand(expr)
    match = canonical(gold)==canonical(learned)
    opposite = canonical(gold,negate=True)==canonical(learned)
    return dict(**same,same_comparator=ref[1]==expr[1],
                same_ignoring_regions=signed_terms(unscoped(ref))==signed_terms(unscoped(expr)),
                dropped_rhs_region=not match and signed_terms(unscoped(ref,True))==signed_terms(expr),
                same_terms=signed_terms(expr)==signed_terms(ref),
                predicate_match=match,complementary_predicate=opposite,
                both_actions_found=set(expected)==set(jobs),binding_match=expected==jobs,
                equivalent=(match and expected==jobs) or (opposite and expected==jobs[::-1]))


def variations(grid,stock):
    # First preserve the counts of every material. If necessary vary stock
    # or replace one mark. None of these analytical probes are game trials.
    for u,v in combinations(sorted(grid),2):
        if grid[u]!=grid[v]:
            yield dict(swap=[u,v]),{**grid,u:grid[v],v:grid[u]},stock
    for slot in ("first","second"):
        for n in range(2,6):
            diff = n-stock[slot]
            if diff:
                yield dict(slot=slot,count=n),grid,{**stock,slot:n,"inventory":stock["inventory"]+diff}
    for pos in sorted(grid):
        for material in BLOCKS[:4]:
            if grid[pos]!=material:
                yield dict(cell=pos,material=material),{**grid,pos:material},stock


def disagreement(rows,ref,expr,wanted,jobs):
    for row in rows:
        grid,stock = decode(row["trace"][0]["obs"])
        for edit,blocks,items in variations(grid,stock):
            t,values,_ = inspect(ref,blocks,items)
            p,other,_ = inspect(expr,blocks,items)
            correct = wanted[int(not t)]
            chosen = jobs[int(not p)]
            if correct!=chosen:
                return dict(start=row["id"],edit=edit,reference_values=values,values=other,
                            required=correct,predicted=chosen)


def inputs(runtime,model,benchmark,checkpoint):
    if runtime:
        hashes = read(runtime.with_name("model.json"))
        ensure(hashes[model+"/policy.npz"]==checkpoint and hashes["v10/sealed/benchmark.json"]==benchmark,
               "Incorrect deployment")
        rows = read(runtime)[model]
        outcomes = read(runtime.parents[1]/"verifier/outcomes.json")[model]
        for row,result in zip(rows,outcomes,strict=True):
            ensure((row["id"],row["session"])==(result["id"],result["session"]),"Verifier mismatch")
            row["success"] = result["success"]
    else:
        obj = read(ARCHIVE/model/"combined.json")
        ensure(obj["checkpoint_sha256"]==checkpoint and obj["benchmark_sha256"]==benchmark
               and obj["profile"]==model,"Incorrect archive")
        rows = obj["cases"]
    ensure(len(rows)==len({r["session"] for r in rows})==256,"Missing or duplicate session")
    return {r["id"]:r for r in rows}


def diagnose(model,batch,traces,formulas):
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
    ensure(method in (("v8","slots","spatial") if model=="v10" else ("v8","slots")),
           "Unexpected compiler")
    wanted = [JOBS[j] for j in a["alternatives"]]
    formula = formulas[a["rule"]]
    ref = parse_reference(formula)
    # The last two job sentences and the final instruction are separate.
    # This annotation follows surface word order independently of any predicted tags.
    clauses = re.split(r"[.?] ",a["fixture"]["goal"].lower())[-3:-1]
    position, = {"after" if " if " in clause else "before" for clause in clauses}
    info = dict(pair=a["pair"],slot=a["slot"],assignment=a["assignment"],order=a["order"],
                cue_position=position,
                rule=a["rule"],group=a["group"],reference=formula,expected_jobs=wanted,
                method=method,inspectable=program is not None,episodes=[])
    if program:
        left,right = program["operands"]
        expr = left,SYMBOL[program["relation"]],right
        jobs = [JOBS[program[k]] for k in ("true_job","false_job")]
        info.update(expression=expr,jobs=jobs,structure=program["structure"],
                    **comparison(ref,expr,wanted,jobs))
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
            if method=="spatial":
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
    return dict(**paired(items),**checks,methods=dict(Counter(r["method"] for r in items)),
                cue_position=cue_position,
                dropped_rhs_region=sum(r["dropped_rhs_region"] for r in inspected),
                all_episode_passes=sum(e["passed"] for r in items for e in r["episodes"]),
                counterexamples=sum(bool(r.get("counterexample")) for r in inspected))


def analyze(runtime):
    manifest = HERE/"sealed/manifest.json"
    ensure(digest(manifest)==SEAL,"Spatial manifest changed")
    meta = read(manifest)
    ensure(digest(HERE/"sealed/benchmark.json")==meta["sha256"],"Spatial benchmark changed")
    for name,expected in meta["source_sha256"].items():
        ensure(digest(HERE/"sealed"/name)==expected,"Spatial source changed")
    formulas = {name:expr for rules in RULES.values() for name,_,expr,_ in rules}
    pairs = defaultdict(list)
    for c in read(HERE/"sealed/benchmark.json")["cases"]:
        pairs[c["pair"],c["slot"]].append(c)
    ensure(len(pairs)==128,"Unexpected coverage")
    models = {}
    for model in MODELS:
        checkpoint = read(HERE.parent/model/"freeze.json")["checkpoint_sha256"]
        ensure(digest(HERE.parent/model/"policy.npz")==checkpoint,"Checkpoint mismatch")
        traces = inputs(runtime,model,meta["sha256"],checkpoint)
        items = [diagnose(model,batch,traces,formulas) for batch in pairs.values()]
        by_group = {g:summary([r for r in items if r["group"]==g]) for g in RULES}
        models[model] = dict(checkpoint=checkpoint,summary=summary(items),
                             by_group=by_group,requests=items)
    common = [(a,b) for a,b in zip(models["v9"]["requests"],models["v10"]["requests"],strict=True)
              if a["inspectable"] and b["inspectable"]]
    shared = {}
    for i,model in enumerate(MODELS):
        records = [p[i] for p in common]
        shared[model] = dict(n=len(common),**{k:sum(r[k] for r in records)
            for k in ("equivalent","predicate_match","binding_match","same_selectors","both_passed")})
    return dict(benchmark=meta["sha256"],models=models,shared_coverage=shared)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime",type=Path,help="Harbor agent/submission.json with adjacent verifier")
    parser.add_argument("--check",action="store_true",help="Reconstruct and verify the saved analysis")
    args = parser.parse_args()
    report = analyze(args.runtime)
    text = json.dumps(report,indent=2,sort_keys=True)+"\n"
    if args.check:
        ensure(DEST.read_text()==text,"Spatial semantic checks changed")
    else:
        with DEST.open("x") as out:
            out.write(text)
    print("Shared compiled requests",report["shared_coverage"])
    for name,data in report["models"].items():
        print(name,data["summary"])


if __name__=="__main__":
    main()
