"""Policy selection uses V8 development sites with new pairs of instructions."""
from copy import deepcopy
from random import Random
import sys

from ..v8.corpus import rows, h, norm
from ..v8.spatial import scene
from ..lab.development import operand, clause, sparse
from ..v7.data import keys
from ..world import World
from .language import TRAIN, DEV, deny, emit, load


def prompts(group, jobs, i):
    left, right, relation = group["query"]
    a, b = operand(left), operand(right)
    if (i // 4) % 2:
        a, b = a+" minus "+b, "zero"
    statement = a+(" is greater than ", " is below ", " is equal to ")[relation]+b
    yes, no = [clause(j) for j in jobs]
    if group["domain"] == "farm":
        yes, no = [s.replace("mine the ore", "gather the wheat") for s in (yes, no)]
    prefix = "Use the first reading. "
    end = " Finish with the original direction and selected slot."
    pairs = [
        (f"If {statement}, {yes}. Otherwise {no}.", f"Unless {statement}, {no}. Otherwise {yes}."),
        (f"Review this assertion: {statement}. If correct, {yes}. If incorrect, {no}.",
         f"Review this assertion: {statement}. If incorrect, {no}. If correct, {yes}."),
        (f"Is the following claim valid? {statement}. For a pass, {yes}. For a failure, {no}.",
         f"Is the following claim valid? {statement}. For a failure, {no}. For a pass, {yes}."),
        (f"Check if {statement}. {yes} if so, {no} if not.",
         f"Check if {statement}. {no} if not, {yes} if so."),
    ]
    return [prefix+s+end for s in pairs[i % len(pairs)]]


def dataset():
    forbidden = deny()
    seen = {h(norm(r["goal"])) for r in load(TRAIN)}
    src = [r for r in rows("dev") if r["stage"]]
    Random(94561).shuffle(src)
    output = []
    for i, group in enumerate(src):
        task = group["choices"][i % len(group["choices"])]
        jobs = task["options"][::1-2*task["inverted"]]
        goals = prompts(group, jobs, i)
        worlds = deepcopy(group["worlds"])
        if (i//8) % 2:
            for f in worlds:
                sparse(f, jobs)
        texts = {h(norm(g)) for g in goals}
        if len(texts) != 2 or texts & (seen | forbidden[2]):
            continue
        if any(g in forbidden[0] or v in forbidden[1] for g,v in map(keys,worlds)):
            continue
        seen.update(texts)
        for side, (f, plan) in enumerate(zip(worlds, task["plans"], strict=True)):
            w = World(f)
            a, b, op = group["query"]
            _, facts = scene(w.observe())
            assert bool((facts[a]>facts[b], facts[a]<facts[b], facts[a]==facts[b])[op]) == (side==0)
            for command in plan:
                assert w.step(command)
            assert w.stopped
        output.append(dict(goals=goals, site=group["site"], jobs=jobs, worlds=worlds,
                           domain=group["domain"], form=i%4, plans=task["plans"]))
    return output


if __name__ == "__main__":
    cases = dataset()
    emit(DEV, cases, "--check" in sys.argv)
    print("Development groups", len(cases))
