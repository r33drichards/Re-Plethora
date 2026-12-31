"""Attach spatial relations inside operand spans and bind both actions jointly."""
import torch
from ..v10.spatial import action_jobs, expression
from ..v8.spatial import JOBS
from ..v9.slots import structure, features

# Words shared between an operand's region and the argument of a command.
# They must be interpreted within their own span, regardless of clause order.
LATERAL = {"left","right"}
PUNCT = {".",";","!","?",","}


def scoped(tags,tokens):
    """Split action arguments away from quantities before reading local masks.

    Comparators and arithmetic marks bound every operand. An axis attached
    locally to one term cannot be inherited by the next. An omitted noun
    can still refer back to a unique material, as in V10.
    """
    out = list(tags)
    inside = False
    for i,(t,w) in enumerate(zip(tags,tokens,strict=True)):
        before = tokens[i-1] if i else ""
        after = tokens[i+1] if i+1<len(tokens) else ""
        if t.startswith("a."):
            inside = True
        elif w in PUNCT or w in ("if","when","unless","whether") or t.startswith(("q.","o.","c.if","c.unless")):
            inside = False
        if inside:
            if w in LATERAL:
                out[i] = "d."+w
            elif t.startswith("s."):
                out[i] = "_"
            if out[i].startswith("d."):
                inside = False
        elif w in LATERAL and (before in ("the","your","on","at","to","its","far","extreme")
                                or after in ("side","half","of","portion","columns","column","edge")):
            # An edge column and a half-plane are different predicates.
            edge = after=="edge" or before in ("far","extreme")
            out[i] = "s."+({"left":"west_edge","right":"east_edge"}[w] if edge else w)
            if before=="far" and out[i-1]=="s.far":
                out[i-1] = "_"
        if w in ("true","false","yes","no") and before!="not" and after not in ("that","more","less","fewer"):
            out[i] = "c.yes" if w in ("true","yes") else "c.no"
    return out


def bind(tags,tokens,slot):
    if "unsupported" in tags:
        return
    tags = scoped(tags,tokens)
    expr = expression(tags)
    if not expr:
        return
    jobs = action_jobs(tags)
    if not jobs:
        return
    stream = structure(tags,tokens)
    logits = slot(torch.tensor(features(stream))).tolist()
    direct = logits[0][0]+logits[1][1]
    reverse = logits[0][1]+logits[1][0]
    yes,no = jobs[::-1] if reverse>direct else jobs
    return dict(**expr,true_job=yes,false_job=no,text_order=[JOBS[j] for j in jobs],
                structure=stream,slot_logits=logits)
