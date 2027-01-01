"""Matched language supervision. Never opens the new evaluation or run outcomes."""
from functools import lru_cache
from pathlib import Path
from random import Random
import gzip
import json
import re

from ..v7.data import keys
from ..v8.corpus import NUM, TITLES, digest, h, norm, read, store
from ..lab.language import action, condition, quantity
from ..lab.development import exclusions
from ..lab.reader import compile_tags
from ..mc_harbor.v4 import suites
from ..world import compact
from .slots import words
from .policy import HERE

CACHE = HERE.parents[1]/"deps/v9-cache"
PAIRS = 12000
TRAIN = HERE/"training.jsonl.gz"
DEV = HERE/"development.jsonl.gz"


@lru_cache(None)
def deny():
    # Original tasks are evaluated again only after the freeze. Only store
    # exclusion keys, never historical answers, actions, or scores.
    sets = exclusions()
    for cases, _ in suites().values():
        for row in cases:
            f = row["fixture"]
            g, v = keys(f)
            sets[0].add(g)
            sets[1].add(v)
            sets[2].add(h(norm(f["goal"])))
    return sets


def cues():
    yes = ["yes", "true", "valid", "correct", "affirmative", "positive", "holds", "satisfied",
           "success", "succeeds", "passes", "confirmed", "met", "accept", "so", "right", "pass",
           "successful", "supported", "accurate", "agrees", "applies", "wins", "approved"]
    no = ["no", "false", "invalid", "incorrect", "negative", "fails", "failure", "rejected",
          "unsatisfied", "fail", "wrong", "unsuccessful", "unmet", "reject", "inaccurate",
          "disagrees", "loses", "denied"]
    return (["if", "when", "provided", "whenever", "assuming", "given", "suppose", "where"],
            ["unless", "except", "barring"], ["otherwise", "else", "alternatively"], yes, no)


def phrase(r, positive):
    _, _, _, yes, no = cues()
    if positive:
        raw = r.choice(yes) + ":c.yes"
    elif r.random() < .28:
        raw = r.choice(["not:c.no", "not:c.no so", "not:c.no true", "does not:c.no hold",
                        "is not:c.no satisfied", "not:c.no met"])
    else:
        raw = r.choice(no) + ":c.no"
    return r.choice(["when it ", "for ", "on ", "in the ", "if ", "if the result is ",
                     "when the claim is ", "when ", "if this is ", "", "in case of ", "if it "]) + raw


def predicate(r, blocked):
    if blocked:
        # Give the tagger negative examples of computations outside its type system.
        noun = r.choice(TITLES)
        term = r.choice(["largest", "longest", "shortest", "adjacent", "unique", "distinct",
                         "streak", "consecutive", "contiguous", "parity", "average", "median",
                         "product", "divisible", "alternating", "diagonal", "odd", "even",
                         "majority", "minimum", "maximum", "distance", "ratio", "percentage"])
        return r.choice([f"the {term}:unsupported group of {noun} blocks is at least three",
                         f"the number of {noun} blocks is {term}:unsupported",
                         f"the row has two {term}:unsupported {noun} blocks",
                         f"the {noun} count has {term}:unsupported parity"])
    if r.random() < .57:
        return condition(r, True)
    a = quantity(r, True)
    if r.random() < .55:
        c = quantity(r, True)
        a = r.choice([f"{a} plus:o.add {c}", f"{a} minus:o.sub {c}",
                      f"the total:o.add of {a} and {c}", f"{a} combined:o.add with {c}",
                      f"the sum:o.add of {a} and {c}", f"{a} less:o.sub {c}"])
    n = r.randrange(13)
    b = quantity(r, True) if r.random() < .48 else r.choice([NUM[n], str(n)])+f":k.{n}"
    term = r.choice(["is:q.eq", "is exactly:q.eq", "is identical:q.eq to", "equal:q.eq to",
                     "comes to:q.eq", "equals:q.eq", "are equal:q.eq to", "is as many:q.eq as",
                     "is greater:q.gt than", "is more:q.gt than", "beats:q.gt", "is over:q.gt",
                     "is higher:q.gt than", "surpasses:q.gt", "exceeds:q.gt", "is above:q.gt",
                     "is below:q.lt", "is less:q.lt than", "is fewer:q.lt than", "is under:q.lt",
                     "falls below:q.lt", "is smaller:q.lt than", "is lower:q.lt than"])
    return f"{a} {term} {b}"


def job(r):
    text = action(r)
    if r.random() < .55:
        text = text.replace("underfoot", "underneath")
    return text


def unpack(text):
    tags, spell = [], []
    for token, label in re.findall(r"([a-z0-9]+|[.,!?;:])(?::([a-z0-9_]+(?:\.[a-z0-9_]+)?))?", text.lower()):
        spell.append(token)
        tags.append(label or "_")
    plain = re.sub(r":[a-z0-9_]+(?:\.[a-z0-9_]+)?", "", text)
    plain = " ".join(plain.split())
    assert words(plain) == spell, (text, plain, spell)
    return plain, tags


def generate(r, blocked=False):
    cond = predicate(r, blocked)
    a, b = job(r), job(r)
    intro, inverse, other, _, _ = cues()
    yes, no = phrase(r, True), phrase(r, False)
    ifword = r.choice(intro) + ":c.if"
    neg = r.choice(inverse) + ":c.unless"
    otherwise = r.choice(other) + ":c.other"
    template = r.randrange(10)
    prefix = r.choice(["", "Please", "From this reading,", "Use the starting state.", "Before the first step,",
                       "Decide only once.", "First read the panel.", "At the beginning,"])
    opening = r.choice(["Check whether", "Test if", "Take this claim:", "Ask yourself if", "Consider",
                        "Check this statement:", "Decide whether", "The test is", "Determine if", ""])
    ending = r.choice(["Restore your heading and slot.", "Leave the rest alone.", "End facing the original direction.",
                       "When done, stop.", "Keep your starting orientation.", "Do nothing else.", "",
                       "Face the original way and select the initial slot."])
    delim = r.choice([".", ";", ",", ". Then", ", and"])
    pair = []
    for swap in (False, True):
        x, y = (b, a) if swap else (a, b)
        p, q = (no, yes) if swap else (yes, no)
        pre = neg if swap else ifword
        suffix = ifword if swap else neg
        forms = [
            f"{pre} {cond}, {x}{delim} {otherwise} {y}",
            f"{x} {pre} {cond}{delim} {otherwise}, {y}",
            f"{opening} {cond}. {p}, {x}{delim} {q}, {y}",
            f"{opening} {cond}? {p}: {x}{delim} {q}: {y}",
            f"{opening} {cond}. {x} {p}{delim} {y} {q}",
            f"{opening} {cond}. {p} means {x}{delim} {q} means {y}",
            f"{opening} {cond}. {p}, {x}{delim} {otherwise} {y}",
            f"{x} {pre} {cond}. {q}, {y}",
            f"{opening} {cond}. {x} {p}. {otherwise} {y}",
            f"{x} by default{delim} {suffix} {cond}, {y}",
        ]
        text, tags = unpack(f"{prefix} {forms[template]}. {ending}")
        if not blocked and compile_tags(tags) is None:
            return None
        pair.append(dict(goal=text, tags=tags, slots=[int(swap), int(not swap)],
                         blocked=blocked, template=template))
    if not blocked:
        u, v = [compile_tags(row["tags"]) for row in pair]
        assert u["jobs"] == v["jobs"][::-1] and u["operands"] == v["operands"]
    return pair


def corpus():
    rng = Random(95010)
    seen = set(deny()[2])
    rows = []
    while len(rows) < 2*PAIRS:
        pair = generate(rng, rng.randrange(12) == 0)
        if not pair:
            continue
        hashes = {h(norm(r["goal"])) for r in pair}
        if len(hashes) != 2 or hashes & seen:
            continue
        seen.update(hashes)
        rows.extend(pair)
    return rows


def load(path):
    with gzip.open(path, "rt") as stream:
        return [json.loads(line) for line in stream]


def emit(path, rows, check):
    store(path, "".join(compact(row)+"\n" for row in rows), check)


if __name__ == "__main__":
    import sys
    rows = corpus()
    emit(TRAIN, rows, "--check" in sys.argv)
    print("Labeled instructions", len(rows), "blocked", sum(row["blocked"] for row in rows))
