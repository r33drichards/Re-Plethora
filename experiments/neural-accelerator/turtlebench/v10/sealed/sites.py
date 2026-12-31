"""Independent spatial questions and worlds. No candidate weights or scores."""
from itertools import combinations
from random import Random
import re

from ...v9.sealed.sites import CELLS, MATERIALS, action, evaluate, inside, plan, room
from ...world import HEADINGS

# Authored sentence, independent integer formula and the one referenced
# operand whose value must change. Each pair transposes two marks.
RULES = {
    "region": (
        ("near-iron", "the count of iron blocks in the nearest row is greater than one",
         "In > 1", "In"),
        ("rear-emerald", "there are exactly two emerald blocks in the farthest row",
         "Ef = 2", "Ef"),
        ("right-gold", "the number of gold blocks on your right is below two",
         "Gr < 2", "Gr"),
        ("center-diamond", "the middle column contains at least one diamond block",
         "Dc >= 1", "Dc"),
        ("left-emerald", "you see more than two emerald blocks to your left",
         "El > 2", "El"),
        ("outer-iron", "the number of iron blocks in the leftmost column equals one",
         "Iw = 1", "Iw"),
        ("outer-gold", "at most one gold block lies in the rightmost column",
         "Ge <= 1", "Ge"),
        ("front-diamond", "the closest row has fewer than two diamond blocks",
         "Dn < 2", "Dn"),
    ),
    "compare": (
        ("gold-ends", "the count of gold blocks in the nearest row exceeds the count of gold blocks in the farthest row",
         "Gn > Gf", "Gf"),
        ("diamond-sides", "the number of diamond blocks on the left equals the number of diamond blocks on the right",
         "Dl = Dr", "Dl"),
        ("iron-corners", "the rightmost column has fewer iron blocks than the leftmost column",
         "Ie < Iw", "Iw"),
        ("emerald-axis", "the emerald block count in the middle column is at least the gold block count in the nearest row",
         "Ec >= Gn", "Ec"),
        ("near-right", "the number of diamond blocks in the closest row is less than the number of iron blocks to the right",
         "Dn < Ir", "Ir"),
        ("outer-rear", "there are as many emerald blocks in the farthest row as diamond blocks in the leftmost column",
         "Ef = Dw", "Ef"),
        ("gold-iron", "the gold block count on the left is greater than the iron block count in the center column",
         "Gl > Ic", "Gl"),
        ("rear-edge", "the number of iron blocks in the furthest row is at most the number of emerald blocks in the rightmost column",
         "If <= Ee", "Ee"),
    ),
    "arithmetic": (
        ("crossed-sum", "the number of emerald blocks on the right plus the number of diamond blocks on the left is more than three",
         "Er+Dl > 3", "Dl"),
        ("two-rows", "the gold block count in the closest row plus the iron block count in the most distant row equals three",
         "Gn+If = 3", "Gn"),
        ("edge-minus-center", "the count of diamond blocks in the rightmost column minus the count of gold blocks in the middle column is less than one",
         "De-Gc < 1", "De"),
        ("sides-difference", "the number of iron blocks to the left minus the number of iron blocks to the right exceeds one",
         "Il-Ir > 1", "Ir"),
        ("far-plus-center", "the count of iron blocks in the farthest row plus the count of diamond blocks in the center column equals the count of emerald blocks to your left",
         "If+Dc = El", "El"),
        ("metals-on-left", "the gold count on the left plus the iron count on the left is below the diamond count on the right",
         "Gl+Il < Dr", "Il"),
        ("neighbor-rows", "the number of emerald blocks in the nearest row minus the number of emerald blocks in the farthest row equals the number of gold blocks in the leftmost column",
         "En-Ef = Gw", "En"),
        ("front-minus-edge", "the number of diamond blocks in the nearest row minus the number of emerald blocks in the rightmost column is at least the number of iron blocks in the center column",
         "Dn-Ee >= Ic", "Ee"),
    ),
    "mixed": (
        ("stock-right", "the count of emerald blocks to the right is greater than your first stack size",
         "Er > a", "Er"),
        ("stock-left", "the size of your second stack equals the number of iron blocks on your left",
         "b = Il", "Il"),
        ("near-stock", "the count of gold blocks in the closest row plus the count of diamond blocks in the farthest row is at least the number of items in slot two",
         "Gn+Df >= b", "Df"),
        ("stock-edge", "your first stack size minus the count of iron blocks in the rightmost column is less than the count of diamond blocks on the left",
         "a-Ie < Dl", "Ie"),
        ("stock-gaps", "your second stack size minus your first stack size equals the count of emerald blocks in the leftmost column",
         "b-a = Ew", "Ew"),
        ("gold-stock", "your second stack size plus the number of gold blocks in the center column exceeds the total number of diamond blocks",
         "b+Gc > D", "Gc"),
        ("remote-stock", "the total number of iron blocks minus the count of gold blocks in the farthest row equals your first stack size",
         "I-Gf = a", "Gf"),
        ("outer-stock", "the count of diamond blocks in the leftmost column plus the count of emerald blocks in the rightmost column is below the size of your first stack",
         "Dw+Ee < a", "Dw"),
    ),
}


def examples(rng, rule, used):
    """Change one queried count by one while all material totals stay fixed."""
    _,_,formula,target = rule
    spatial = re.findall(r"[GDIE][nflrwec]",formula)
    for _ in range(8000):
        holes = rng.sample(CELLS,rng.randint(2,4))
        if len({c for d,c in holes})!=len(holes):
            continue
        if any(sum(d==row for d,c in holes)>2 for row in (3,4,5)):
            continue
        grid = {p:rng.choice("GDIE") for p in CELLS if p not in holes}
        footprint = frozenset(grid)
        if footprint in used:
            continue
        first = dict(a=rng.randint(2,5),b=rng.randint(2,5),grid=grid)
        # All other explicitly named counts remain nonzero, including any
        # second term of a signed expression. Only the target may reach zero.
        if any(not any(v==key[0] and inside(key,p) for p,v in grid.items())
               for key in spatial if key!=target):
            continue
        # Keep the column fixed for a row comparison and the row fixed for
        # any other comparison. This removes an orthogonal shortcut.
        axis = int(target[1] in "nf")
        options = [(u,v) for u,v in combinations(grid,2) if u[axis]==v[axis]
                   and grid[u]!=grid[v] and target[0] in (grid[u],grid[v])
                   and inside(target,u)!=inside(target,v)
                   and all(inside(k,u)==inside(k,v) for k in spatial
                           if k!=target and k[0] in (grid[u],grid[v]))]
        rng.shuffle(options)
        for u,v in options:
            second = dict(first,grid={**grid,u:grid[v],v:grid[u]})
            if evaluate(formula,first)!=evaluate(formula,second):
                used.add(footprint)
                return (first,second) if evaluate(formula,first) else (second,first)
    raise ValueError(("No balanced exchange",rule[0]))


# Both job sentences are complete and can exchange positions verbatim.
FORMS = (
    ("Read the panel ahead. Check whether {p}.", "If true, {a}.", "If false, {a}."),
    ("From the distant display, decide whether {p}.", "If so, {a}.", "If not, {a}."),
    ("Inspect the panel before acting. Is it true that {p}?", "For yes, {a}.", "For no, {a}."),
    ("Use your initial scan of the display. {P}.", "If the statement holds, {a}.", "If the statement fails, {a}."),
    ("Looking at the panel ahead, determine if {p}.", "{A} if true.", "{A} if false."),
    ("Check the distant panel to see whether {p}.", "When the answer is yes, {a}.", "When the answer is no, {a}."),
    ("Use the arrangement ahead to test this claim. {P}.", "{A} if the claim is true.", "{A} if the claim is false."),
    ("Based on the display, establish whether {p}.", "For a positive answer, {a}.", "For a negative answer, {a}."),
)
FINISH = (
    "Stop facing the original direction with the starting slot selected.",
    "Finish with your original heading and slot.",
    "Restore the initial heading and selected slot before stopping.",
    "Keep the same heading and slot at the end.",
)


def prompts(rng, condition, family, form, binding):
    jobs = {"sample":range(6), "dispatch":range(6,10), "panel":range(12,24)}[family]
    for _ in range(100):
        a,b,c,d = rng.sample(jobs,4)
        if plan(a)[0]!=plan(b)[0] and plan(c)[0]!=plan(d)[0]:
            break
    else:
        raise ValueError("Ambiguous opening actions")
    assignments = ([a,b],[b,a] if binding=="inverse" else [c,d])
    wording = {job:action(job,rng) for job in (a,b,c,d)}
    start,yes,no = form
    intro = start.format(p=condition,P=condition.capitalize())
    finish = rng.choice(FINISH)
    goals = []
    for i,choices in enumerate(assignments,1):
        x,y = [wording[j] for j in choices]
        positive = yes.format(a=x,A=x.capitalize())
        negative = no.format(a=y,A=y.capitalize())
        for order,clauses in (("positive-first",(positive,negative)),("negative-first",(negative,positive))):
            goal = " ".join((intro,*clauses,finish))
            goals.append((goal,choices,i,order,binding))
    rng.shuffle(goals)
    return goals


def sites(previous):
    rng = Random(103921)
    used = set(previous)
    for i,(group,rules) in enumerate(RULES.items()):
        forms = rng.sample(FORMS,8)
        headings = rng.sample(HEADINGS*2,8)
        truth_order = rng.sample([True,False]*4,8)
        for j,rule in enumerate(rules):
            family = ("sample","dispatch","panel")[(j+i)%3]
            binding = ("inverse","disjoint")[(i+j)%2]
            goals = prompts(rng,rule[1],family,forms[j],binding)
            x,y = examples(rng,rule,used)
            twins = [(dict(room(example,family,headings[j]),fuel=55),goals,truth)
                     for example,truth in ((x,True),(y,False))]
            if not truth_order[j]:
                twins.reverse()
            yield rule[0],group,family,twins
