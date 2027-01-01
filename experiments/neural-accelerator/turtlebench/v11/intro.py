"""Post-hoc preamble diagnostic. Mask the annotated preamble only after frozen tagging."""
from collections import Counter
import json
import sys

import torch

from ..v8.spatial import JOBS
from ..v9.slots import words, windows
from .binding import bind
from .jobs import HERE, CHALLENGER, PROFILES, GRAMMAR, GRAMMAR_HASH, SPATIAL, frozen, read
from .meaning import comparison, digest, ensure, parse_reference, parse_spatial, SYMBOL
from .policy import Policy
from .sealed.sites import RULES
from ..v10.jobs import SPATIAL_HASH
from ..v10.sealed.sites import RULES as OLD


def outcome(program,ref,expected):
    if not program:
        return dict(compiled=False,equivalent=False)
    left,right = program["operands"]
    expr = [left,SYMBOL[program["relation"]],right]
    jobs = [JOBS[program[k]] for k in ("true_job","false_job")]
    metrics = comparison(ref,expr,expected,jobs)
    return dict(compiled=True,expression=expr,jobs=jobs,
                predicate_match=metrics["predicate_match"],binding_match=metrics["binding_match"],
                equivalent=metrics["equivalent"])


def examine(prompt,case,model,conditions,parse):
    text = case["fixture"]["goal"]
    claim = conditions[case["rule"]]
    start = text.lower().index(claim)
    prefix = text[:start]
    tokens = words(text)
    n = len(words(prefix))
    ensure(tokens[n:n+len(words(claim))]==words(claim),"Bad prefix")
    batch = windows(model.lex,tokens)
    roles = [model.labels[i] if w!=1 else "_" for i,w in zip(
        model.tagger(batch).argmax(1).tolist(),batch[:,2].tolist(),strict=True)]
    # Preserve every token, its context and punctuation. Mask only role labels
    # before the known condition. This uses privileged annotations after testing.
    ref = parse(prompt["reference"])
    results = [outcome(bind(tags,tokens,model.bound_slot),ref,prompt["expected_jobs"])
               for tags in (roles,["_"]*n+roles[n:])]
    before,after = results
    ensure(before["compiled"]==(prompt["method"]=="bound"),"Unexpected route")
    if before["compiled"]:
        ensure(all(v==prompt[k] for k,v in before.items() if k!="compiled"),("Replay mismatch",case["id"]))
    return dict(id=case["id"],prefix=prefix,
                removed=[[w,t] for w,t in zip(tokens[:n],roles[:n],strict=True) if t!="_"],
                before=before,after=after)


@torch.inference_mode()
def run(spatial=False):
    torch.set_num_threads(1)
    frozen()
    src,seal,domain = (SPATIAL,SPATIAL_HASH,OLD) if spatial else (GRAMMAR,GRAMMAR_HASH,RULES)
    ensure(digest(src)==seal,"Suite changed")
    audit = read(HERE/("spatial-meaning.json" if spatial else "meaning.json"))
    ensure(audit["benchmark"]==seal,"Archive mismatch")
    cases = {r["id"]:r for r in read(src)["cases"]}
    conditions = {name:q for rules in domain.values() for name,q,*_ in rules}
    parse = parse_spatial if spatial else parse_reference
    out = {}
    for name in ("v11",CHALLENGER):
        model = Policy(weights=HERE.parent/PROFILES[name])
        records = audit["models"][name]["requests"]
        items = [examine(r,cases[r["episodes"][0]["id"]],model,conditions,parse) for r in records]
        ensure(len(items)==128,"Incomplete coverage")
        counts = {which:{key:sum(bool(i[which].get(key)) for i in items)
                         for key in ("compiled","binding_match","predicate_match","equivalent")}
                  for which in ("before","after")}
        gains = [i for i in items if i["after"]["equivalent"] and not i["before"]["equivalent"]]
        losses = [i for i in items if i["before"]["equivalent"] and not i["after"]["equivalent"]]
        out[name] = dict(**counts,gains=len(gains),losses=len(losses),records=items,
                         gained_by_prefix=dict(Counter(i["prefix"] for i in gains)))
    return dict(unit="Native programs only. Privileged condition boundaries, no fallback or execution.",
                models=out)


if __name__=="__main__":
    spatial = "--spatial" in sys.argv
    data = run(spatial)
    path = HERE/("spatial-intro.json" if spatial else "intro.json")
    if "--check" in sys.argv:
        ensure(read(path)==data,"Diagnostic changed")
    else:
        with path.open("x") as dst:
            dst.write(json.dumps(data,indent=2,sort_keys=True)+"\n")
    for model,info in data["models"].items():
        print(model,{k:v for k,v in info.items() if k!="records"})
