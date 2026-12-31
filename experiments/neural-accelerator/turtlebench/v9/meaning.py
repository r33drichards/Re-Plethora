"""Post-freeze Order analysis of recorded programs. Never load or run a policy."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import gcd
import operator
from pathlib import Path
import re

from ..v8.spatial import JOBS
from ..world import DIRECTIONS, HEADINGS, World, compact
from .sealed.sites import RULES, MATERIALS
from .sealed.verifier import predicate

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE/"results/v9live/order"
DEST = HERE/"meaning.json"
SEAL = "59a4ef280f14bb6aaccb9c4cd5c185844e1824c3f65053c329d47aa27ff80bd9"
MODELS = {"v9":"v9/policy.npz","lab":"lab/champion.npz"}
COMPARE = {">":operator.gt,"<":operator.lt,"=":operator.eq,
           ">=":operator.ge,"<=":operator.le,"!=":operator.ne}
SYMBOL = dict(gt=">",lt="<",ge=">=",le="<=",eq="=",ne="!=")
OPPOSITE = {"<":">=","<=":">",">":"<=",">=":"<","=":"!=","!=":"="}
SCOPE = {"":"total","w":"west_edge","e":"east_edge","n":"near","f":"far",
         "l":"left","r":"right","c":"center"}
ALIASES = {"a":"first","b":"second","bricks":"first","glass":"second"}


def ensure(ok, cause):
    if not ok:
        raise ValueError(cause)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def parse_reference(s):
    def parse(side):
        items = []
        for token in re.findall(r"[+-]?[A-Za-z0-9]+",side):
            name = token.lstrip("+-")
            key = MATERIALS[name[0]]+"."+SCOPE[name[1:]] if name[0] in MATERIALS else name
            items.append((ALIASES.get(key,key),-1 if token.startswith("-") else 1))
        return items
    a,op,b = s.split()
    return parse(a),op,parse(b)


def compiled(model,program):
    left,right = program["operands"]
    expr = (left,SYMBOL[program["relation"]],right)
    if model=="v9":
        jobs = [program["true_job"],program["false_job"]]
    else:
        jobs = program["jobs"][::-1] if program["reverse"] else program["jobs"]
    return expr,[JOBS[k] for k in jobs]


def signed_terms(expr):
    """Keep operator and sides intact. Match slot aliases and order of additions."""
    left,op,right = expr
    def terms(side):
        return sorted((ALIASES.get(k,k),sign) for k,sign in side)
    return terms(left),op,terms(right)


def canonical(expr, negate=False):
    """Canonical signed integer comparison, independent of the two observed values."""
    left,rel,right = expr
    if negate:
        rel = OPPOSITE[rel]
    # Write inequalities as A.x <= b over integer readings. Use the same
    # orientation for equality after removing arbitrary overall sign.
    if rel in (">",">="):
        left,right = right,left
    coefficients = Counter()
    bound = -int(rel in ("<",">"))
    for side,direction in ((left,1),(right,-1)):
        for name,sign in side:
            value = direction*sign
            if name.isdigit():
                bound -= value*int(name)
            else:
                coefficients[ALIASES.get(name,name)] += value
    terms = sorted((k,v) for k,v in coefficients.items() if v)
    if rel not in ("=","!="):
        rel = "<="
    if not terms:
        return COMPARE[rel](0,bound)
    factor = gcd(*(v for k,v in terms))
    if rel in ("=","!="):
        if bound%factor:
            return rel=="!="
        if terms[0][1]<0:
            factor *= -1
    return tuple((k,v//factor) for k,v in terms),rel,bound//factor


def readings(obs):
    """Independent raw count extraction for this suite's three-by-five displays."""
    (one,a,n),(two,b,m) = obs["items"]
    ensure((one,a,two,b)==(1,"bricks",2,"glass"),"Slot equivalences do not apply")
    values = Counter(first=n,second=m,bricks=n,glass=m,inventory=n+m,fuel=obs["fuel"],loose=0)
    heading = HEADINGS.index(obs["facing"])
    fx,_,fz = DIRECTIONS[heading]
    rx,_,rz = DIRECTIONS[(heading+1)%4]
    for x,y,z,mat in obs["blocks"]:
        if y or mat not in MATERIALS.values():
            continue
        depth = x*fx+z*fz
        column = x*rx+z*rz
        ensure(depth in (3,4,5) and -2<=column<=2,"Unexpected panel cell")
        values[mat+".total"] += 1
        values[mat+(".left" if column<0 else ".right" if column>0 else ".center")] += 1
        if depth!=4:
            values[mat+(".near" if depth==3 else ".far")] += 1
        if abs(column)==2:
            values[mat+(".west_edge" if column<0 else ".east_edge")] += 1
    return values


def evaluate(expr,facts):
    left,rel,right = expr
    numbers = [sum((int(k) if k.isdigit() else facts[k])*s for k,s in terms)
               for terms in (left,right)]
    return COMPARE[rel](*numbers),numbers


def inputs(runtime,model,benchmark,checkpoint):
    if runtime:
        hashes = read(runtime.with_name("model.json"))
        ensure(hashes[MODELS[model]]==checkpoint and hashes["v9/sealed/benchmark.json"]==benchmark,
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
    program = routes[0].get("program")
    ensure(program==routes[1].get("program"),"Program changed with observation")
    wanted = [JOBS[j] for j in a["alternatives"]]
    formula = formulas[a["rule"]]
    ref = parse_reference(formula)
    info = dict(pair=a["pair"],slot=a["slot"],assignment=a["assignment"],order=a["order"],
                rule=a["rule"],group=a["group"],reference=formula,expected_jobs=wanted,
                inspectable=program is not None,episodes=[])
    if program:
        expr,jobs = compiled(model,program)
        match = canonical(expr)==canonical(ref)
        complement = canonical(expr)==canonical(ref,negate=True)
        exact = jobs==wanted
        equivalent = (match and exact) or (complement and jobs==wanted[::-1])
        info.update(expression=expr,jobs=jobs,predicate_match=match,binding_match=exact,
                    same_terms=signed_terms(expr)==signed_terms(ref),
                    both_actions_found=set(jobs)==set(wanted),
                    complementary_predicate=complement,equivalent=equivalent)
    for case,row,route in zip(batch,rows,routes,strict=True):
        first = row["trace"][0]
        obs = first["obs"]
        ensure(first["request"]==case["fixture"]["goal"] and obs==World(case["fixture"]).observe(),
               ("Input mismatch",case["id"]))
        facts = readings(obs)
        truth,values = evaluate(ref,facts)
        ensure(truth==case["truth"]==predicate(case["rule"],obs),"Reference does not agree")
        episode = dict(id=row["id"],session=row["session"],truth=truth,reference_values=values,
                       committed=route["job"],correct_job=route["job"]==wanted[int(not truth)],
                       passed=row["success"],actions=[s["action"] for s in row["trace"]])
        if program:
            computed,read_values = evaluate(expr,facts)
            if model=="v9":
                ensure([route["true_job"],route["false_job"]]==jobs and route["truth"]==computed,
                       ("Slot mismatch",row["id"]))
            ensure(read_values==route["values"] and route["job"]==jobs[int(not computed)]
                   and route["alternatives"][route["branch"]]==route["job"],
                   ("Compiler trace mismatch",row["id"]))
            episode.update(computed=computed,values=read_values)
        else:
            ensure(route["method"]=="v8","Non-fallback missing program")
        info["episodes"].append(episode)
    info["both_jobs"] = all(e["correct_job"] for e in info["episodes"])
    info["both_passed"] = all(e["passed"] for e in info["episodes"])
    if program:
        info["both_truths"] = all(e["computed"]==e["truth"] for e in info["episodes"])
    return info


def summary(items):
    inspected = [r for r in items if r["inspectable"]]
    matched = [r for r in inspected if r["both_passed"]]
    hidden = [r for r in matched if not r["equivalent"]]
    sets = defaultdict(list)
    for row in items:
        sets[row["pair"],row["assignment"]].append(row)
    complete = [v for v in sets.values() if all(r["both_passed"] for r in v)]
    return dict(requests=len(items),compiled=len(inspected),fallback=len(items)-len(inspected),
                same_terms=sum(r["same_terms"] for r in inspected),
                predicate_match=sum(r["predicate_match"] for r in inspected),
                both_actions_found=sum(r["both_actions_found"] for r in inspected),
                binding_match=sum(r["binding_match"] for r in inspected),
                reversed_binding=sum(r["both_actions_found"] and not r["binding_match"] for r in inspected),
                equivalent=sum(r["equivalent"] for r in inspected),
                truths_right_twice=sum(r["both_truths"] for r in inspected),
                hidden_predicate=sum(r["both_truths"] and not r["predicate_match"] for r in inspected),
                both_jobs=sum(r["both_jobs"] for r in inspected),
                both_jobs_nonmatching=sum(r["both_jobs"] and not r["equivalent"] for r in inspected),
                both_passed=sum(r["both_passed"] for r in items),compiled_both_passed=len(matched),
                passed_nonmatching=len(hidden),
                passed_wrong_expression=sum(not r["predicate_match"] for r in hidden),
                passed_wrong_binding=sum(not r["binding_match"] for r in hidden),
                compiled_episode_passes=sum(e["passed"] for r in inspected for e in r["episodes"]),
                single_pass_nonmatching=sum(e["passed"] for r in inspected if not r["equivalent"]
                                            for e in r["episodes"]),
                fallback_episode_passes=sum(e["passed"] for r in items if not r["inspectable"]
                                            for e in r["episodes"]),
                complete_assignments=len(complete),
                complete_equivalent=sum(all(r.get("equivalent") for r in v) for v in complete),
                complete_nonmatching=sum(any(r.get("equivalent") is False for r in v) for v in complete),
                complete_with_fallback=sum(any(not r["inspectable"] for r in v) for v in complete))


def analyze(runtime):
    manifest = HERE/"sealed/manifest.json"
    ensure(digest(manifest)==SEAL,"Order manifest changed")
    meta = read(manifest)
    ensure(digest(HERE/"sealed/benchmark.json")==meta["sha256"],"Order benchmark changed")
    for name,expected in meta["source_sha256"].items():
        ensure(digest(HERE/"sealed"/name)==expected,"Order source changed")
    formulas = {name:expr for rules in RULES.values() for name,_,expr,_ in rules}
    cases = read(HERE/"sealed/benchmark.json")["cases"]
    pairs = defaultdict(list)
    for c in cases:
        pairs[c["pair"],c["slot"]].append(c)
    ensure(len(pairs)==128,"Unexpected coverage")
    models = {}
    for model,path in MODELS.items():
        checkpoint = read(HERE.parent/model/"freeze.json")["checkpoint_sha256"]
        ensure(digest(HERE.parent/path)==checkpoint,"Checkpoint mismatch")
        traces = inputs(runtime,model,meta["sha256"],checkpoint)
        items = [diagnose(model,batch,traces,formulas) for batch in pairs.values()]
        by_group = {g:summary([r for r in items if r["group"]==g]) for g in RULES}
        models[model] = dict(checkpoint=checkpoint,summary=summary(items),
                             by_group=by_group,requests=items)
    shared = [(a,b) for a,b in zip(models["v9"]["requests"],models["lab"]["requests"],strict=True)
              if a["inspectable"] and b["inspectable"]]
    common = dict(same_predicate=sum(canonical(a["expression"])==canonical(b["expression"])
                                    for a,b in shared))
    for index,name in enumerate(("v9","lab")):
        items = [pair[index] for pair in shared]
        common[name] = dict(n=len(items),equivalent=sum(r["equivalent"] for r in items),
                            predicate_match=sum(r["predicate_match"] for r in items),
                            binding_match=sum(r["binding_match"] for r in items),
                            both_passed=sum(r["both_passed"] for r in items))
    return dict(benchmark=meta["sha256"],models=models,shared_coverage=common)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime",type=Path,help="Harbor agent/submission.json with adjacent verifier")
    parser.add_argument("--check",action="store_true",help="Reconstruct and check the saved diagnostic")
    args = parser.parse_args()
    report = analyze(args.runtime)
    text = json.dumps(report,indent=2,sort_keys=True)+"\n"
    if args.check:
        ensure(DEST.read_text()==text,"Meaning analysis changed")
    else:
        with DEST.open("x") as out:
            out.write(text)
    print("Shared compiled requests",report["shared_coverage"])
    for name,data in report["models"].items():
        print(name,data["summary"])


if __name__=="__main__":
    main()
