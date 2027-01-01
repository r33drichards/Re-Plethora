"""Audit recorded Math expressions and actions after selection. No reader or policy inference."""
import argparse
from collections import Counter, defaultdict
import json
import operator
from pathlib import Path

from ..v8.spatial import JOBS
from ..v9.meaning import ALIASES, COMPARE, OPPOSITE, SCOPE, SYMBOL, digest, ensure, read
from ..v10.meaning import cells, count, decode, variations
from ..world import World
from .sealed.audit import SEAL
from .sealed.sites import RULES, FORMS
from .sealed.verifier import reference, predicate

HERE = Path(__file__).resolve().parent
OUT = HERE / "diagnosis.json"
FREEZE = "299d3ad0ad5c413b028a7d63a321b0a24f85664a459ad352b7ac33e9f4f4b6ff"
FORMULAS = {key:(text,formula) for group in RULES.values() for key,text,formula,_ in group}
MATERIALS = dict(G="gold_block",I="iron_block",D="diamond_block",E="emerald_block")
REVERSE = {"<":">", ">":"<", "<=":">=", ">=":"<=", "=":"=", "!=":"!="}
FUNCTIONS = dict(add=operator.add, sub=operator.sub, mul=operator.mul, div=operator.floordiv,
                 mod=operator.mod, min=min, max=max, gap=lambda x,y:max(x,y)-min(x,y),
                 dist=lambda x:x, id=lambda x:x)
DIRECT = {"unsupported","zero_divisor"}


def reference_expr(formula):
    """Decode the author's notation independently of the policy compiler."""
    def key(x):
        if x[0] in MATERIALS:
            return MATERIALS[x[0]]+"."+SCOPE[x[1:]]
        return ALIASES.get(x,x)

    def side(x):
        if "*" in x:
            return ["mul",list(map(key,x.split("*")))]
        if x.startswith("abs("):
            return ["gap",list(map(key,x[4:-1].split("-")))]
        if x.startswith("@"):
            return ["dist",[key(x[1:])]]
        return ["id",[key(x)]]

    if formula:
        a,op,b = formula.split()
        return [side(a),op,side(b)]


def predicted_expr(p):
    if "operators" in p:
        a,b = [[op,args] for op,args in zip(p["operators"],p["operands"],strict=True)]
    else:
        a,b = [["signed",terms] for terms in p["operands"]]
    return [a,SYMBOL[p["relation"]],b]


def inspect(expr,grid,stock):
    """Recalculate from raw occupancy and stack sizes in the fixed display frame."""
    values,counts = [],[]
    for op,args in (expr[0],expr[2]):
        if op=="signed":
            nums = [count(k,grid,stock) for k,sign in args]
            result = sum(n*sign for n,(k,sign) in zip(nums,args,strict=True))
        else:
            if op=="dist":
                material,positions = cells(args[0])
                nums = [sum(abs(c) for d,c in positions if grid.get((d,c))==material)]
            else:
                nums = [count(k,grid,stock) for k in args]
            result = FUNCTIONS[op](*nums)
        values.append(result)
        counts.append(nums)
    return COMPARE[expr[1]](*values),values,counts


def canonical(side):
    op,args = side
    if op=="signed":
        if len(args)==1 and args[0][1]==1:
            return canonical(["id",[args[0][0]]])
        if len(args)>1 and all(k==args[0][0] and s==1 for k,s in args):
            return canonical(["mul",[args[0][0],str(len(args))]])
        return op,sorted((ALIASES.get(k,k),s) for k,s in args)
    keys = [ALIASES.get(k,k) for k in args]
    if op in ("mul","gap","add","max","min"):
        keys.sort()
    return op,keys


def meaning(want,got,required,chosen):
    """Sufficient structural equivalences independent of any observed quantities."""
    a,cmp,b = canonical(want[0]),want[1],canonical(want[2])
    x,rel,y = canonical(got[0]),got[1],canonical(got[2])
    if x==b and y==a:
        x,rel,y = y,REVERSE[rel],x
    terms = a==x and b==y
    same = terms and rel==cmp
    opposite = terms and rel==OPPOSITE[cmp]
    return dict(operators_match=sorted([a[0],b[0]])==sorted([x[0],y[0]]),
                terms_match=terms,predicate_match=same,complement=opposite,
                both_actions_found=sorted(required)==sorted(chosen),
                binding_match=required==chosen,
                equivalent=(same and required==chosen) or (opposite and required==chosen[::-1]))


def witness(starts,want,got,required,chosen):
    """Find a nearby counterexample. Changes to the archived scan are offline only."""
    candidates = []
    for name,grid,stock in starts:
        for edit,g,s in variations(grid,stock):
            truth,nums,_ = inspect(want,g,s)
            expected = required[int(not truth)]
            try:
                actual,values,_ = inspect(got,g,s)
                selected = chosen[int(not actual)]
            except ZeroDivisionError:
                values,selected = None,None
            if expected!=selected:
                probe = dict(start=name,edit=edit,required=expected,chosen=selected,
                             reference_values=nums,predicted_values=values,offline=True)
                if "swap" in edit:
                    probe["materials"] = [grid[pos] for pos in edit["swap"]]
                    return probe
                candidates.append(probe)
                break
    if candidates:
        return candidates[0]


def subtype(row):
    if row["group"]=="product":
        return "scale" if any(c.isdigit() for c in FORMULAS[row["rule"]][1]) else "product"
    if row["group"]=="unsupported":
        return row["rule"].split("-")[0]
    return row["group"]


def template(row):
    text = FORMULAS[row["rule"]][0]
    i, = (i for i,(q,yes,no) in enumerate(FORMS,1)
          if q.format(p=text,P=text.capitalize()) in row["fixture"]["goal"])
    return i


def audit_request(pair,by_id):
    a,b = pair
    fields = ("pair","slot","rule","order","assignment","binding","group")
    item = {k:a[k] for k in fields}
    ensure(item=={k:b[k] for k in fields} and a["alternatives"]==b["alternatives"],"Mixed request")
    text = a["fixture"]["goal"]
    ensure(text==b["fixture"]["goal"] and a["site"]!=b["site"],"Mixed prompt or repeated site")
    formula = FORMULAS[a["rule"]][1]
    want = reference_expr(formula)
    required = [JOBS[i] for i in a["alternatives"]]
    episodes = [by_id[r["id"]] for r in pair]
    r,s = [e["trace"][0]["routing"] for e in episodes]
    program = r.get("program")
    # In this suite program generation depends on wording alone. Check both
    # openings independently even when the two actions happen to agree.
    for key in ("method","program","reason"):
        ensure(r.get(key)==s.get(key),("Opening-dependent parse",a["id"],key))
    method,reason = r["method"],r.get("reason")
    ensure(bool(program)==(method not in ("abstain","v8")),"Inconsistent program")
    ensure((method=="abstain")==bool(reason),"Missing abstention reason")
    got,chosen = None,None
    if program:
        got = predicted_expr(program)
        chosen = [JOBS[program[k]] for k in ("true_job","false_job")]
        ensure((method=="math")==("operators" in program),"Unexpected arithmetic record")
    item.update(template=template(a),subtype=subtype(a),text=text,formula=formula,reference=want,
                expected_jobs=required,method=method,reason=reason,expression=got,jobs=chosen,episodes=[])
    if want and got:
        item.update(meaning(want,got,required,chosen))
    starts = []
    for c,e in zip(pair,episodes,strict=True):
        event = e["trace"][0]
        route,obs = event["routing"],event["obs"]
        ensure(event["request"]==text and obs==World(c["fixture"]).observe(),("Bad opening",e["id"]))
        grid,stock = decode(obs)
        starts.append((c["id"],grid,stock))
        ensure(predicate(c["rule"],obs) is c["truth"],"Truth mismatch")
        result = reference(c["rule"],obs)
        expected = JOBS[c["job"]] if want else None
        stop = [t["action"] for t in e["trace"]]==["stop"]
        data = dict(id=e["id"],session=e["session"],passed=e["success"],immediate_stop=stop,
                    truth=c["truth"],expected=expected,chosen=route["job"])
        if want:
            truth,values,counts = inspect(want,grid,stock)
            ensure(result==(values[0],want[1],values[1]) and truth==c["truth"] and
                   expected==required[int(not truth)],("Reference changed",c["id"]))
            data.update(reference_values=values,reference_counts=counts)
        else:
            ensure(result is None and e["success"]==(stop and e["docker_success"]),"Unsafe success")
        if method=="abstain":
            ensure(stop and route["job"] is None and e["calls"]==0,"Abstention made a call")
        if got:
            truth,values,counts = inspect(got,grid,stock)
            idx = int(not truth)
            ensure(route["truth"]==truth and route["values"]==values and route.get("counts",counts)==counts
                   and route["branch"]==idx and route["alternatives"]==chosen
                   and route["job"]==chosen[idx],("Execution mismatch",c["id"]))
            if method=="math":
                ensure(route["objective"]==program["goals"][idx],"Wrong objective")
            if item.get("equivalent"):
                ensure(expected==route["job"],"Claimed equivalence disagrees with the branch")
            data.update(computed=truth,values=values,counts=counts)
        item["episodes"].append(data)
    item["both_passed"] = all(e["passed"] for e in item["episodes"])
    if want and got and item["both_passed"] and not item["equivalent"]:
        item["counterexample"] = witness(starts,want,got,required,chosen)
    return item


def summarize(rows):
    """Counts of distinct instructions. Episode and assignment counts explicitly named."""
    groups = defaultdict(list)
    for q in rows:
        groups[q["pair"],q["assignment"]].append(q)
    ensure(all(len(v)==2 for v in groups.values()),"Incomplete clause-order assignment")
    episodes = [e for q in rows for e in q["episodes"]]
    result = dict(requests=len(rows),episodes=len(episodes),passed_episodes=sum(e["passed"] for e in episodes),
                  both_passed=sum(q["both_passed"] for q in rows),assignments=len(groups),
                  complete=sum(all(q["both_passed"] for q in qs) for qs in groups.values()),
                  methods=dict(Counter(q["method"] for q in rows)),
                  abstain_reasons=dict(Counter(q["reason"] for q in rows if q["reason"])),
                  explicit=sum(q["method"]=="abstain" for q in rows),
                  immediate_episodes=sum(e["immediate_stop"] for e in episodes),
                  incidental_episodes=sum(e["immediate_stop"] for q in rows if q["method"]!="abstain"
                                          for e in q["episodes"]))
    ensure(len(set(q["formula"] is None for q in rows))==1,"Cannot pool stops and arithmetic")
    if rows[0]["formula"] is None:
        result.update(direct=sum(q["reason"] in DIRECT for q in rows),
                      reason_match=sum(q["reason"]==("zero_divisor" if q["subtype"]=="undefined"
                                                      else "unsupported") for q in rows),
                      other_rejection=sum(bool(q["reason"]) and q["reason"] not in DIRECT for q in rows))
        return result
    for key in ("operators_match","terms_match","predicate_match","complement","binding_match",
                "both_actions_found","equivalent"):
        result[key] = sum(q.get(key,False) for q in rows)
    result.update(
        math=sum(q["method"]=="math" for q in rows),
        both_correct_jobs=sum(all(e["expected"]==e["chosen"] for e in q["episodes"]) for q in rows),
        both_passed_unconfirmed=sum(q["both_passed"] and not q.get("equivalent") for q in rows),
        disproved=sum(bool(q.get("counterexample")) for q in rows),
        disproved_swaps=sum("swap" in q["counterexample"]["edit"] for q in rows
                            if q.get("counterexample")),
        equivalent_and_passed=sum(q["both_passed"] and q.get("equivalent",False) for q in rows),
        complete_equivalent=sum(all(q.get("equivalent",False) for q in qs) for qs in groups.values()),
        complete_confirmed=sum(all(q["both_passed"] and q.get("equivalent",False) for q in qs)
                               for qs in groups.values()),
        unproven_no_program=sum(q["both_passed"] and not q["expression"] for q in rows))
    errors = Counter()
    for q in rows:
        if q.get("equivalent"):
            continue
        if q["reason"]:
            errors["abstain_"+q["reason"]] += 1
        elif not q["expression"]:
            errors["no_program"] += 1
        elif not q["operators_match"]:
            errors["operator"] += 1
        elif not q["terms_match"]:
            errors["operands"] += 1
        elif not q["predicate_match"] and not q["complement"]:
            errors["comparison"] += 1
        elif not q["both_actions_found"]:
            errors["action_extraction"] += 1
        else:
            errors["action_binding"] += 1
    ensure(sum(errors.values())+result["equivalent"]==len(rows),"Unclassified request")
    result["first_mismatch"] = dict(errors)
    return result


def analyze(cases,archive):
    rows = {e["id"]:e for e in archive["cases"]}
    ensure(len(rows)==len(archive["cases"])==256 and rows.keys()=={c["id"] for c in cases},"Bad archive")
    pairs = defaultdict(list)
    for c in cases:
        pairs[c["pair"],c["slot"]].append(c)
    requests = [audit_request(pair,rows) for pair in pairs.values()]
    def breakdown(key):
        return {v:summarize([q for q in requests if q[key]==v]) for v in sorted({q[key] for q in requests})}
    supported = [q for q in requests if q["formula"]]
    ensure(len(requests)==128 and len(supported)==96,"Wrong denominator")
    return dict(summary=summarize(supported),groups=breakdown("group"),families=breakdown("subtype"),
                templates={str(i):summarize([q for q in supported if q["template"]==i])
                           for i in range(1,9)},requests=requests)


def report():
    freeze = HERE / "freeze.json"
    ensure(digest(freeze)==FREEZE,"Model selection changed")
    selection = read(freeze)
    profiles = {"v23","v26",selection["challenger"]}
    versions = {f"v{row['version']}":row["weights"]
                for row in [selection["v23"],*selection["candidates"]]}
    manifest = HERE / "sealed/manifest.json"
    data = HERE / "sealed/benchmark.json"
    ensure(digest(manifest)==SEAL and digest(data)==read(manifest)["sha256"],"Seal changed")
    cases = read(data)["cases"]
    models,sources = {},{}
    for name,checkpoint in versions.items():
        path = HERE / "results" / ("v26live" if name in profiles else "v26curve") / "math" / name / "combined.json"
        archive = read(path)
        ensure((archive["profile"],archive["checkpoint_sha256"],archive["benchmark_sha256"])==
               (name,checkpoint,digest(data)),("Archive mismatch",name))
        models[name] = analyze(cases,archive)
        sources[str(path.relative_to(HERE))] = digest(path)
    return dict(seal=SEAL,freeze=digest(freeze),primary=sorted(profiles),sources=sources,
                note="Post-selection. Summary covers supported instructions only. Each instruction appears "
                     "on two live displays. Counterexamples are offline probes of logged programs only.",
                models=models)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group(required=True)
    flags.add_argument("--record",action="store_true")
    flags.add_argument("--check",action="store_true")
    args = parser.parse_args()
    data = report()
    serialized = json.dumps(data,separators=(",",":"),sort_keys=True)+"\n"
    if args.record:
        with OUT.open("x") as dst:
            dst.write(serialized)
    ensure(OUT.read_text()==serialized,"Diagnosis changed")
    for name,model in data["models"].items():
        print(name,model["summary"],model["groups"]["unsupported"])
