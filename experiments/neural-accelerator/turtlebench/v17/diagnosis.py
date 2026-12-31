"""After selection only. Annotate held-out prompts and audit recorded Minecraft outcomes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from ..v8.spatial import JOBS
from ..v9.meaning import digest, ensure, read, SYMBOL
from ..v9.slots import words
from ..v10.meaning import comparison, decode, disagreement, inspect
from ..v11.sealed import sites as grammar, verifier as grammar_verifier
from ..world import DIRECTIONS, HEADINGS, World
from .sealed import sites as boundary, verifier as boundary_verifier

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE/"results/v17live"
OUT = HERE/"diagnosis.json"


def gold(case):
    """Locate literal regions from the independently authored rules and frames.

    The zero-based, half-open ranges index V9 tokens. Punctuation outside
    comparisons is marked as context. Commands and answer
    cues are in truth order even when the false clause appears first.
    """
    domain = boundary if case["id"].startswith("boundary-") else grammar
    text = case["fixture"]["goal"]
    tokens = words(text)
    name = case["rule"]
    condition,formula = next((t,x) for rules in domain.RULES.values() for n,t,x,_ in rules if n==name)
    forms = [(i,yes,no) for i,(q,yes,no) in enumerate(domain.FORMS,1)
             if q.format(p=condition,P=condition.capitalize()) in text]
    ensure(len(forms)==1 and text.lower().count(condition)==1,("Unclear boundary",case["id"]))
    number,positive,negative = forms[0]
    offset = text.lower().index(condition)
    start = len(words(text[:offset]))
    end = start+len(words(condition))
    ensure(tokens[start:end]==words(condition),"Token misalignment")
    regions = [0]*len(tokens)
    regions[start:end] = [1]*(end-start)
    cues,actions = [],[]
    for frame in (positive,negative):
        pattern = re.escape(frame.replace("{A}","{a}")).replace(re.escape("{a}"),r"([^.?!]+)")
        hits = list(re.finditer(r"(?<!\S)"+pattern,text))
        ensure(len(hits)==1,("Missing active clause",case["id"],frame))
        hit, = hits
        left = len(words(text[:hit.start()]))
        right = len(words(text[:hit.end()]))-1
        verb = len(words(text[:hit.start(1)]))
        arg = len(words(text[:hit.end(1)]))
        ensure(not any(regions[left:right]),"Overlapping spans")
        regions[verb:arg] = [2]*(arg-verb)
        a,b = (arg,right) if left==verb else (left,verb)
        while tokens[b-1] in ",:":
            b -= 1
        ensure(a<b,"Empty answer cue")
        regions[a:b] = [3]*(b-a)
        actions.append([verb,arg])
        cues.append([a,b])
    ensure((actions[0]<actions[1])==(case["order"]=="positive-first"),"Wrong order")
    note = len(words(text.split(".",1)[0]))+1 if domain is boundary else 0
    ensure(not any(regions[:note]),"Note overlaps active sentence")
    return dict(tokens=tokens,regions=regions,span=[start,end],actions=actions,cues=cues,
                template=number,cue_position="before" if cues[0]<actions[0] else "after",
                note_tokens=note,reference=formula,expected_jobs=[JOBS[x] for x in case["alternatives"]])


def meaning(program,labels):
    """Conservative equivalence, including reordered sums and opposite comparisons."""
    if not program:
        return dict(compiled=False, predicate_match=False, binding_match=False,
                    both_actions_found=False, equivalent=False)
    left,right = program["operands"]
    expr = [left,SYMBOL[program["relation"]],right]
    jobs = [JOBS[program[key]] for key in ("true_job","false_job")]
    ref = boundary.parse_reference(labels["reference"])
    match = comparison(ref,expr,labels["expected_jobs"],jobs)
    return dict(compiled=True,expression=expr,jobs=jobs,
                **{k:match[k] for k in ("predicate_match","binding_match",
                                          "both_actions_found","equivalent")})


def goal_record(job):
    """Map a job to a local [forward, vertical, right] target independently."""
    op,where = job.split()
    offsets = {"front":[1,0,0],"back":[-1,0,0],"left":[0,0,-1],"right":[0,0,1],
               "above":[0,1,0],"below":[0,-1,0]}
    step = offsets[where]
    verb = op if op in ("move","dig") else "place"
    return dict(verb=verb,direction=where,material=op if verb=="place" else "",
                offset=step,finish=step if verb=="move" else [0,0,0],
                effect={"move":"occupy","dig":"clear"}.get(verb,op))


def predicted(labels,model):
    from .frame import interval, compile_frame
    tokens = labels["tokens"]
    tags,regions = model.annotate(tokens)
    span = interval(regions)
    native = compile_frame(tags,tokens,regions,model.slot17)
    privileged = compile_frame(tags,tokens,labels["regions"],model.slot17)
    fixed = meaning(privileged,labels)
    # Enforce test membership alone. Other labels remain as predicted, except
    # that erroneous test labels outside the claim become context.
    claim = [1 if g==1 else r if r!=1 else 0 for g,r in zip(labels["regions"],regions,strict=True)]
    claim_only = meaning(compile_frame(tags,tokens,claim,model.slot17),labels)
    return native,dict(predicted=regions,span=list(span) if span else None,
                       span_exact=bool(span and list(span)==labels["span"]),
                       regions_exact=regions==labels["regions"],
                       note_used=any(regions[:labels["note_tokens"]]),
                       oracle=fixed,claim_only=claim_only)


def recheck_swap(example, rows, rule, jobs, verifier, model):
    """Replay a proposed swap on a copy of the observed blocks, entirely offline."""
    event = rows[example["start"]]["trace"][0]
    obs = event["obs"]
    h = HEADINGS.index(obs["facing"])
    fx,_,fz = DIRECTIONS[h]
    rx,_,rz = DIRECTIONS[(h+1)%4]
    blocks = [list(b) for b in obs["blocks"]]
    local = {(x*fx+z*fz,x*rx+z*rz):i for i,(x,y,z,_) in enumerate(blocks) if y==0}
    i,j = [local[tuple(point)] for point in example["edit"]["swap"]]
    before = [blocks[i][-1],blocks[j][-1]]
    blocks[i][-1],blocks[j][-1] = reversed(before)
    changed = dict(obs,blocks=blocks)
    needed = jobs[int(not verifier.predicate(rule,changed))]
    chosen = JOBS[model.commit(event["request"],changed)]
    ensure(needed==example["required"] and chosen==example["predicted"] and needed!=chosen
           and model.details["values"]==example["values"],"Could not replay counterexample")
    example.update(materials=before,offline_replay=True)


def audit_request(batch,rows,model,verifier):
    a,b = batch
    ensure(a["truth"]!=b["truth"] and gold(a)==gold(b),"Unmatched request")
    labels = gold(a)
    episodes = [rows[c["id"]] for c in batch]
    r,s = (e["trace"][0]["routing"] for e in episodes)
    p = r.get("program")
    method = r["method"]
    ensure(p==s.get("program") and method==s["method"],"A program changed across openings")
    ensure((p is None)==(method=="v8"),"Inconsistent fallback")
    item = dict(pair=a["pair"],group=a["group"],slot=a["slot"],assignment=a["assignment"],
                order=a["order"],binding=a["binding"],rule=a["rule"],labels=labels,
                method=method,episodes=[],framed=method=="framed",**meaning(p,labels))
    # Compute native coverage separately from support supplied by the older stack.
    text = a["fixture"]["goal"]
    if model is None:
        ensure(method!="framed","Unexpected boundary reader on V14")
    else:
        native,metrics = predicted(labels,model)
        ensure((native is not None)==item["framed"],"Program route mismatch")
        item.update(metrics)
        if native:
            for key in ("span","goals","regions","true_job","false_job","relation","operands"):
                ensure(native[key]==p[key],("Replay changed",a["id"],key))
            for g,job in zip(p["goals"],item["jobs"],strict=True):
                ensure(0<=g["start"]<g["end"]<=len(labels["tokens"]),"Bad action span")
                expected = goal_record(job)
                ensure({key:g[key] for key in expected}==expected,"Goal descriptor disagrees with job")
            item["goal_sources"] = [[g["start"],g["end"]] for g in p["goals"]]
            item["command_from_note"] = any(x<labels["note_tokens"] for x,y in item["goal_sources"])
            item["active_sources"] = all(any(i<=x<y<=j for i,j in labels["actions"])
                                        for x,y in item["goal_sources"])
            item["branch_sources"] = all(i<=x<y<=j for (i,j),(x,y) in
                                         zip(labels["actions"],item["goal_sources"],strict=True))
        # Text-only diagnostic. Remove the first sentence and replay the native
        # reader. Card introductions never determine the correct response.
        if labels["note_tokens"]:
            short = text.split(". ",1)[1]
            item["without_note"] = meaning(model.program17(short),labels)
    for c,e in zip(batch,episodes,strict=True):
        event = e["trace"][0]
        obs,route = event["obs"],event["routing"]
        ensure(event["request"]==text and obs==World(c["fixture"]).observe(),("Bad opening",e["id"]))
        grid,stock = decode(obs)
        truth,values,counts = inspect(boundary.parse_reference(labels["reference"]),grid,stock)
        ensure(truth==c["truth"]==verifier.predicate(c["rule"],obs),"Bad reference")
        expected = JOBS[c["job"]]
        info = dict(id=e["id"],session=e["session"],truth=truth,reference_values=values,
                    reference_counts=counts,expected=expected,chosen=route["job"],
                    correct_job=route["job"]==expected,passed=e["success"])
        if p:
            actual,nums,ns = inspect(item["expression"],grid,stock)
            idx = int(not actual)
            ensure(route["truth"]==actual and route["values"]==nums and route.get("counts",ns)==ns
                   and route["branch"]==idx and item["jobs"]==route["alternatives"]
                   and route["job"]==item["jobs"][idx],("Program execution mismatch",c["id"]))
            if item["framed"]:
                ensure(route["objective"]==p["goals"][idx],"Wrong explicit goal")
            info.update(computed=actual,values=nums,counts=ns)
        item["episodes"].append(info)
    item["both_passed"] = all(e["passed"] for e in item["episodes"])
    if item["both_passed"] and item["compiled"] and not item["equivalent"]:
        example = disagreement(episodes,boundary.parse_reference(labels["reference"]),
                               item["expression"],labels["expected_jobs"],item["jobs"])
        if model and example and "swap" in example["edit"]:
            recheck_swap(example,rows,a["rule"],labels["expected_jobs"],verifier,model)
        item["counterexample"] = example
    item["native_equivalent"] = item["framed"] and item["equivalent"]
    return item


def summary(requests):
    assignments = defaultdict(list)
    for x in requests:
        assignments[x["pair"],x["assignment"]].append(x)
    ensure(all(len(q)==2 for q in assignments.values()),"Partial assignment")
    episodes = [e for q in requests for e in q["episodes"]]
    fields = ("compiled","framed","predicate_match","binding_match","both_actions_found",
              "equivalent","native_equivalent","both_passed","command_from_note","active_sources","branch_sources")
    sums = {k:sum(bool(q.get(k)) for q in requests) for k in fields}
    errors = Counter()
    for q in requests:
        cat = ("none" if q["equivalent"] else "no_program" if not q["compiled"] else
               "condition" if q["binding_match"] else "both" if not q["predicate_match"]
               else "reversed" if q["both_actions_found"] else "job_selection")
        errors[cat] += 1
    sums.update(n=len(requests),wrong=sums["compiled"]-sums["equivalent"],
                failure=dict(errors),methods=dict(Counter(q["method"] for q in requests)),
                correct_jobs=sum(e["correct_job"] for e in episodes),
                passed=sum(e["passed"] for e in episodes),
                complete=sum(all(q["both_passed"] for q in group) for group in assignments.values()),
                wrong_both=sum(q["both_passed"] and not q["equivalent"] for q in requests),
                counterexamples=sum(bool(q.get("counterexample")) for q in requests))
    if "predicted" in requests[0]:
        for key in ("span_exact","regions_exact","note_used"):
            sums[key] = sum(q[key] for q in requests)
        sums["exact_with_wrong_program"] = sum(q["span_exact"] and not q["equivalent"] for q in requests)
        conf = [[0]*4 for _ in range(4)]
        for q in requests:
            for desired,estimated in zip(q["labels"]["regions"],q["predicted"],strict=True):
                conf[desired][estimated] += 1
        sums["confusion"] = conf
        for key in ("oracle","claim_only","without_note"):
            if key not in requests[0]:
                continue
            sums[key] = dict(
                equivalent=sum(q[key]["equivalent"] for q in requests),
                gained=sum(q[key]["equivalent"] and not q["native_equivalent"] for q in requests),
                lost=sum(q["native_equivalent"] and not q[key]["equivalent"] for q in requests))
    return sums


def grouped(requests,key):
    bags = defaultdict(list)
    for q in requests:
        bags[key(q)].append(q)
    return {k:summary(g) for k,g in sorted(bags.items())}


def sensitivity(models):
    """Repeated frames are another plausible unit for correlated decisions."""
    first = models["v14"]["by_form"]
    result = {}
    for name,data in models.items():
        if name=="v14":
            continue
        changes = [data["by_form"][k]["complete"]-base["complete"] for k,base in first.items()]
        ensure(len(changes)==8,"Expected eight wording families")
        null = [0]
        for d in changes:
            null = [y for x in null for y in (x-d,x+d)]
        total = sum(changes)
        result[name] = dict(changes=changes, delta=total,
            p_swap=sum(abs(x)>=abs(total) for x in null)/len(null),
            leave_one_out=[total-d for d in changes])
    return result


def load_rows(suite,name,weights,benchmark,runtime):
    if runtime:
        deployment = read(runtime.with_name("model.json"))
        ensure(suite=="boundary" and deployment[weights]==digest(HERE.parent/weights)
               and deployment["v17/sealed/benchmark.json"]==benchmark,"Invalid runtime")
        data = read(runtime)[name]
        grades = read(runtime.parents[1]/"verifier/outcomes.json")[name]
        for episode,grade in zip(data,grades,strict=True):
            ensure((episode["id"],episode["session"])==(grade["id"],grade["session"]),"Mismatched ledger")
            episode["success"] = grade["success"]
    else:
        archive = read(ARCHIVE/suite/name/"combined.json")
        ensure(archive["checkpoint_sha256"]==digest(HERE.parent/weights) and archive["profile"]==name
               and archive["benchmark_sha256"]==benchmark,"Invalid archive")
        data = archive["cases"]
    rows = {r["id"]:r for r in data}
    ensure(len(rows)==len({(r.get("archive"),r["session"]) for r in data})==len(data)==256,
           "Missing or reused episodes")
    return rows


def examine(suite,runtime=None):
    from .jobs import (BOUNDARY_HASH, GRAMMAR, MANIFEST_HASH, PROFILES, frozen)
    from .policy import Policy
    from ..v11.jobs import MANIFEST_HASH as PREVIOUS, GRAMMAR_HASH
    import torch
    frozen()
    torch.set_num_threads(1)
    if suite=="grammar":
        folder,seal,benchmark,verify = GRAMMAR.parent,PREVIOUS,GRAMMAR_HASH,grammar_verifier
    else:
        ensure(suite=="boundary","Unexpected suite")
        folder,seal,benchmark,verify = HERE/"sealed",MANIFEST_HASH,BOUNDARY_HASH,boundary_verifier
    ensure(digest(folder/"manifest.json")==seal and digest(folder/"benchmark.json")==benchmark,
           "Benchmark changed since selection")
    manifest = read(folder/"manifest.json")
    for key,expected in manifest["source_sha256"].items():
        ensure(digest(folder/key)==expected,("Source changed",key))
    prompts = defaultdict(list)
    for case in read(folder/"benchmark.json")["cases"]:
        prompts[case["pair"],case["slot"]].append(case)
    ensure(len(prompts)==128,"Unmatched prompt count")
    models = {}
    with torch.inference_mode():
        for name,path in PROFILES.items():
            rows = load_rows(suite,name,path,benchmark,runtime)
            policy = None if name=="v14" else Policy(weights=HERE.parent/path)
            requests = [audit_request(pair,rows,policy,verify) for pair in prompts.values()]
            counts = summary(requests)
            if not runtime:
                score = read(ARCHIVE/"comparison.json")["suites"][suite]["models"][name]
                ensure(counts["passed"]==score["passed"] and counts["complete"]==score["order"]["complete"],
                       "Scores differ from the primary evaluation")
            models[name] = dict(checkpoint=digest(HERE.parent/path),summary=counts,
                                by_group=grouped(requests,lambda r:r["group"]),
                                by_cue=grouped(requests,lambda r:r["labels"]["cue_position"]),
                                by_form=grouped(requests,lambda r:str(r["labels"]["template"])),
                                requests=requests)
    return dict(benchmark=benchmark,models=models,wording=sensitivity(models))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--runtime",type=Path,help="Preview the completed Boundary trial without writing a report.")
    mode.add_argument("--check",action="store_true",help="Reconstruct and verify both archived results.")
    args = parser.parse_args()
    names = ["boundary"] if args.runtime else ["boundary","grammar"]
    suites = {s:examine(s,args.runtime) for s in names}
    for s,data in suites.items():
        for m,stats in data["models"].items():
            print(s,m,stats["summary"])
            print({g:(r["equivalent"],r["complete"]) for g,r in stats["by_group"].items()})
        print(s,"Wordings",data["wording"])
    if args.runtime:
        return
    report = dict(suites=suites,unit="One exact instruction over two independent Minecraft sessions.",
                  roles=["context","condition","command","cue"],
                  note="Span offsets are zero-based and half-open. Oracle, claim_only and without_note are "
                       "offline native program comparisons without fallback, execution or benchmark credit.")
    text = json.dumps(report,sort_keys=True,separators=(",",":"))+"\n"
    if args.check:
        ensure(OUT.read_text()==text,"Diagnostic changed")
    else:
        with OUT.open("x") as stream:
            stream.write(text)


if __name__=="__main__":
    main()
