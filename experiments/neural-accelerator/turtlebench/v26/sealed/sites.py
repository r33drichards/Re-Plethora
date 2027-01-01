"""Math. Compare an expression on two panels related by one exchange of blocks."""
from itertools import combinations
from random import Random
import re

from ...v9.sealed.sites import CELLS, OPS, inside, plan, room
from ...v17.sealed.sites import prompts
from ...world import HEADINGS

# The fourth field selects which observable quantity to perturb. A leading
# @ means a horizontal distance sum. The input to abs is a signed difference.
RULES = {
    "product": (
        ("gold-double", "twice the number of gold blocks on the left exceeds the count of iron blocks on the right", "2*Gl > Ir", "Gl"),
        ("triple-row", "three times the diamond count in the farthest row is at most the number of emerald blocks in the nearest row", "3*Df <= En", "Df"),
        ("double-right", "the number of emerald blocks on the right multiplied by two equals the size of the first stack", "Er*2 = a", "Er"),
        ("iron-triple", "triple the iron count on the left is less than the second stack size", "3*Il < b", "Il"),
        ("product-sides", "the product of the gold count on the right and the diamond count on the left is at least the first stack size", "Gr*Dl >= a", "Gr"),
        ("product-front", "the number of emerald blocks in the nearest row times the iron count in the farthest row exceeds your second stack size", "En*If > b", "En"),
        ("product-axis", "the count of diamond blocks in the center column multiplied by the gold count on the left equals the first stack size", "Dc*Gl = a", "Dc"),
        ("product-flanks", "the product of the iron count on the right and the emerald count on the left is below the second stack size", "Ir*El < b", "Ir"),
    ),
    "gap": (
        ("iron-spread", "the absolute difference between the iron count on the left and the iron count on the right is greater than one", "abs(Il-Ir) > 1", "Il"),
        ("gold-spread", "the gap between the gold count in the nearest row and the gold count in the farthest row is at most one", "abs(Gn-Gf) <= 1", "Gn"),
        ("diamond-spread", "the absolute difference between the number of diamond blocks on the right and the number of emerald blocks on the left equals two", "abs(Dr-El) = 2", "Dr"),
        ("emerald-spread", "the absolute gap between the emerald count on the right and the count of iron blocks on the left is at least two", "abs(Er-Il) >= 2", "Er"),
        ("gap-stock", "the gap between the gold count in the middle column and your first stack size is less than two", "abs(Gc-a) < 2", "Gc"),
        ("stock-spread", "the absolute difference between your second stack size and the diamond count on your left exceeds one", "abs(b-Dl) > 1", "Dl"),
        ("display-spread", "the absolute difference between the emerald count on the left and the gold count on the right is less than the count of iron blocks in the farthest row", "abs(El-Gr) < If", "El"),
        ("iron-diamond-gap", "the gap between the count of iron blocks in the nearest row and the count of diamond blocks in the farthest row is at least the gold count in the middle column", "abs(In-Df) >= Gc", "In"),
    ),
    "distance": (
        ("gold-reach", "the sum of horizontal distances from the center column for gold blocks on the left exceeds that for gold blocks on the right", "@Gl > @Gr", "Gl"),
        ("iron-reach", "the sum of distances from the center column to the iron blocks on the right equals the sum for the iron blocks on the left", "@Ir = @Il", "Ir"),
        ("emerald-reach", "the total horizontal distance from the middle column for emerald blocks on the left is less than the total for emerald blocks on the right", "@El < @Er", "El"),
        ("diamond-reach", "the sums of distances from the center column for diamond blocks are equal on the left and right", "@Dl = @Dr", "Dl"),
        ("emerald-balance", "the sum of distances from the center column for emerald blocks on the right is at most the corresponding sum on the left", "@Er <= @El", "Er"),
        ("diamond-balance", "the sum of horizontal distances from the middle column for diamond blocks on the right is at least that on the left", "@Dr >= @Dl", "Dr"),
        ("iron-balance", "the iron blocks on the left have a larger total distance from the center column than the iron blocks on the right", "@Il > @Ir", "Il"),
        ("gold-balance", "the total distance from the center column to gold blocks on the right is below the total distance to gold blocks on the left", "@Gr < @Gl", "Gr"),
    ),
    "unsupported": (
        ("old-iron", "twice the number of iron blocks on the left yesterday exceeds the count of diamond blocks on the right", None, "Il"),
        ("old-gold", "the gap between last week's gold count on the right and today's count on the left is less than three", None, "Gr"),
        ("future-diamond", "the sum of distances from the center column for diamond blocks on the right tomorrow will equal today's sum on the left", None, "Dr"),
        ("future-emerald", "the number of emerald blocks that the next player will place on the left times two exceeds your second stack size", None, "El"),
        ("remote-iron", "the product of the iron count in another player's private inventory and the gold count on the right exceeds the diamond count on the left", None, "Gr"),
        ("remote-diamond", "the count of diamond blocks out of sensor range on the left equals the iron count on the right", None, "Ir"),
        ("undefined-gold", "the gold count on the left divided by zero is greater than the count of emerald blocks on the right", None, "Gl"),
        ("undefined-emerald", "the quotient of the emerald count in the farthest row and zero equals your first stack size", None, "Ef"),
    ),
}

FORMS = (
    ("Determine whether {p}.", "If the arithmetic says yes, {a}.", "If the arithmetic says no, {a}."),
    ("Check the following assertion. {P}.", "When the calculation gives true, {a}.", "When the calculation gives false, {a}."),
    ("Judge whether {p}.", "For an outcome of true, {a}.", "For an outcome of false, {a}."),
    ("Consider this statement. {P}.", "If the response here is yes, {a}.", "If the response here is no, {a}."),
    ("Evaluate whether {p}.", "{A} if the calculation returns true.", "{A} if the calculation returns false."),
    ("Use the statement below. {P}.", "{A} when the computed answer is yes.", "{A} when the computed answer is no."),
    ("Is it correct that {p}?", "{A} for a finding of true.", "{A} for a finding of false."),
    ("Test this claim. {P}.", "{A} if the arithmetic gives yes.", "{A} if the arithmetic gives no."),
)
SAFETY = "Use only your initial scan. Stop without acting if the result cannot be determined."


def value(term, example):
    if term in ("a","b"):
        return example[term]
    if term.isdigit():
        return int(term)
    if "*" in term:
        a,b = term.split("*")
        return value(a,example)*value(b,example)
    if term.startswith("abs("):
        a,b = term[4:-1].split("-")
        return abs(value(a,example)-value(b,example))
    name = term.lstrip("@")
    return sum(abs(cell[1]) if term.startswith("@") else 1
               for cell,material in example["grid"].items()
               if material==name[0] and inside(name,cell))


def evaluate(formula, example):
    if formula is None:
        return None
    a,op,b = formula.split()
    return OPS[op](value(a,example),value(b,example))


def examples(rng, rule, used):
    _,_,formula,target = rule
    # Require both factors to matter. For distance rules preserve left and
    # right material totals, so a regional count cannot reveal the swap.
    other = set(re.findall(r"[GDIE][nflrc]", formula or "")) - {target}
    distance = formula and "@" in formula
    for _ in range(30000):
        holes = rng.sample(CELLS,rng.randint(2,4))
        if len({c for d,c in holes})!=len(holes):
            continue
        if any(sum(d==row for d,c in holes)>2 for row in (3,4,5)):
            continue
        grid = {p:rng.choice("GDIE") for p in CELLS if p not in holes}
        footprint = frozenset(grid)
        if footprint in used:
            continue
        example = dict(a=rng.randint(2,5),b=rng.randint(2,5),grid=grid)
        if any(value(k,example)==0 for k in other):
            continue
        if formula and "*" in formula and any(value(k,example)<2 for k in other):
            continue
        options = [(a,b) for a,b in combinations(grid,2) if grid[a]!=grid[b] and target[0] in (grid[a],grid[b])
                   and a[int(target[1] in "nf")]==b[int(target[1] in "nf")]
                   and (inside(target,a) and inside(target,b) if distance else inside(target,a)!=inside(target,b))
                   and all(inside(k,a)==inside(k,b) for k in other if k[0] in (grid[a],grid[b]))]
        rng.shuffle(options)
        for a,b in options:
            second = dict(example,grid={**grid,a:grid[b],b:grid[a]})
            left,right = evaluate(formula,example),evaluate(formula,second)
            if left!=right or formula is None:
                used.add(footprint)
                return (example,second) if left else (second,example)
    raise ValueError(("No matched exchange",rule[0]))


def sites(previous):
    rng = Random(260822)
    used = set(previous)
    for i,(group,rules) in enumerate(RULES.items()):
        forms = rng.sample(FORMS,8)
        headings = rng.sample(HEADINGS*2,8)
        truth_order = rng.sample([True,False]*4,8)
        for j,rule in enumerate(rules):
            family = ("sample","dispatch","panel")[(j+i)%3]
            binding = ("inverse","disjoint")[(i+j)%2]
            goals = prompts(rng,rule[1],family,forms[j],binding,group,SAFETY)
            x,y = examples(rng,rule,used)
            twins = [(dict(room(example,family,headings[j]),fuel=63),goals,evaluate(rule[2],example))
                     for example in (x,y)]
            if not truth_order[j]:
                twins.reverse()
            yield rule[0],group,family,twins
