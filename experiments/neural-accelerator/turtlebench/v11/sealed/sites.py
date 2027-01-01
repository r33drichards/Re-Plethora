"""Independent Grammar holdout. All spatial descriptions use the opening viewpoint."""
from itertools import combinations
from random import Random
import re

from ...v9.sealed.sites import CELLS, MATERIALS, OPS, action, plan, room
from ...world import HEADINGS

# Every rule has a declarative clause, a reference formula, and a single
# operand whose value changes by one when a pair of marks is exchanged.
RULES = {
    "shared": (
        ("diamond-flanks", "the number of diamond blocks to the left is greater than that to the right",
         "Dl > Dr", "Dr"),
        ("gold-fold", "there are fewer gold blocks in the nearest row than in the farthest one",
         "Gn < Gf", "Gn"),
        ("iron-outer", "the count of iron blocks in the rightmost column equals that in the leftmost one",
         "Ie = Iw", "Iw"),
        ("emerald-columns", "the leftmost column has at least as many emerald blocks as the middle column does",
         "Ew >= Ec", "Ec"),
        ("iron-flanks", "the iron blocks on the right outnumber those on the left",
         "Ir > Il", "Il"),
        ("diamond-fold", "the count of diamond blocks in the farthest row is below that in the nearest",
         "Df < Dn", "Df"),
        ("gold-axis", "there are just as many gold blocks in the middle column as in the rightmost one",
         "Gc = Ge", "Ge"),
        ("emerald-rows", "the count of emerald blocks in the closest row is at most that in the most distant row",
         "En <= Ef", "En"),
    ),
    "fronted": (
        ("west-cross", "in the leftmost column the count of iron blocks exceeds the gold block count on the right",
         "Iw > Gr", "Iw"),
        ("emerald-cross", "on the right there are fewer emerald blocks than there are diamond blocks in the center column",
         "Er < Dc", "Dc"),
        ("near-cross", "in the nearest row the diamond block count equals the count of emerald blocks on the left",
         "Dn = El", "Dn"),
        ("gold-cross", "on your left the gold block count is at least the count of iron blocks in the farthest row",
         "Gl >= If", "If"),
        ("far-cross", "in the farthest row the emerald blocks outnumber the iron blocks in the rightmost column",
         "Ef > Ie", "Ef"),
        ("center-cross", "in the center column the count of iron blocks is below the gold block count in the nearest row",
         "Ic < Gn", "Gn"),
        ("east-cross", "in the rightmost column there are as many gold blocks as there are diamond blocks in the farthest row",
         "Ge = Df", "Ge"),
        ("diamond-cross", "left of center the number of diamond blocks is at most the emerald block count in the closest row",
         "Dl <= En", "En"),
    ),
    "compound": (
        ("near-west", "the gold blocks to the left in the nearest row outnumber the iron blocks on the right in the farthest row",
         "Gnl > Ifr", "Gnl"),
        ("far-east", "the emerald block count on the right in the farthest row equals the diamond block count on the left in the closest row",
         "Efr = Dnl", "Dnl"),
        ("far-west", "the number of iron blocks in the farthest row on the left is less than the count of gold blocks in the nearest row on the right",
         "Ifl < Gnr", "Ifl"),
        ("near-east", "on the right of the closest row the diamond block count is at least the number of emerald blocks on the left of the farthest row",
         "Dnr >= Efl", "Efl"),
        ("striped-east", "there are more iron blocks on the right in the closest row than on the right in the farthest row",
         "Inr > Ifr", "Ifr"),
        ("striped-west", "the count of emerald blocks on the left in the nearest row equals that on the left in the farthest row",
         "Enl = Efl", "Enl"),
        ("near-split", "the count of gold blocks on the left in the closest row is below the count of gold blocks on the right in the closest row",
         "Gnl < Gnr", "Gnl"),
        ("far-split", "the count of diamond blocks in the farthest row on the right is at most that in the farthest row on the left",
         "Dfr <= Dfl", "Dfr"),
    ),
    "signed": (
        ("gold-difference", "the count of gold blocks on the left minus that on the right equals the iron block count in the center column",
         "Gl-Gr = Ic", "Ic"),
        ("iron-sum", "the sum of the iron block counts in the closest and farthest rows exceeds the number of emerald blocks on the left",
         "In+If > El", "If"),
        ("emerald-twice", "the emerald block count on the right is greater than the sum of the gold block count in the center column and the diamond block count on the left",
         "Er > Gc+Dl", "Dl"),
        ("east-difference", "the number of iron blocks in the rightmost column equals your second stack size minus the count of diamond blocks in the nearest row",
         "Ie = b-Dn", "Dn"),
        ("near-far", "your first stack size is less than the diamond count in the nearest row plus the gold count in the farthest row",
         "a < Dn+Gf", "Dn"),
        ("nested-sum", "the gold count in the closest row on the right plus the emerald count in the farthest row on the left is at least the count of iron blocks in the center column",
         "Gnr+Efl >= Ic", "Gnr"),
        ("iron-difference", "the count of diamond blocks on the left is at most the iron block count in the nearest row minus that in the farthest row",
         "Dl <= In-If", "In"),
        ("signed-pair", "the iron count in the middle column plus the gold count on the right equals the emerald count in the farthest row plus the diamond count on the left",
         "Ic+Gr = Ef+Dl", "Dl"),
    ),
}

SCOPE = dict(n="near",f="far",l="left",r="right",w="west_edge",e="east_edge",c="center")


def parse_reference(formula):
    """Render the shorthand for report readers. No policy or verifier calls."""
    def side(text):
        result = []
        for sign,symbol in re.findall(r"([+-]?)([A-Za-z0-9]+)",text):
            key = {"a":"first","b":"second"}.get(symbol,symbol)
            if symbol[0] in MATERIALS:
                key = ".".join([MATERIALS[symbol[0]],*[SCOPE[s] for s in symbol[1:]]])
            result.append((key,-1 if sign=="-" else 1))
        return result
    left,op,right = formula.split()
    return side(left),op,side(right)


def inside(key, pos):
    depth,column = pos
    masks = dict(n=depth==3,f=depth==5,l=column<0,r=column>0,w=column==-2,e=column==2,c=column==0)
    return all(masks[k] for k in key[1:])


def evaluate(formula, room):
    def value(symbol):
        if symbol in ("a","b"):
            return room[symbol]
        return sum(inside(symbol,pos) and material==symbol[0] for pos,material in room["grid"].items())

    def side(text):
        if "-" in text:
            a,b = text.split("-")
            return value(a)-value(b)
        return sum(value(term) for term in text.split("+"))
    left,op,right = formula.split()
    return OPS[op](side(left),side(right))



def examples(rng, rule, used):
    """Change one queried count by one while all material totals stay fixed."""
    _,_,formula,target = rule
    spatial = re.findall(r"[GDIE][nflrwec]+",formula)
    for _ in range(50000):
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


# A single instruction has either two prefix cues or two suffix cues.
# Each family has a unique pair of cue frames unseen in the older suites.
FORMS = (
    ("Use the display in front of you to settle this point. {P}.", "With yes as the answer, {a}.", "With no as the answer, {a}."),
    ("Read the distant panel once. Is it the case that {p}?", "A true result calls for this: {a}.", "A false result calls for this: {a}."),
    ("Looking at the panel, consider the following statement. {P}.", "Should that be true, {a}.", "Should that be false, {a}."),
    ("Take the opening display as your evidence. Decide whether {p}.", "For a verdict of yes, {a}.", "For a verdict of no, {a}."),
    ("Examine the panel from where you start. Decide whether {p}.", "{A} in the event that the answer is yes.", "{A} in the event that the answer is no."),
    ("Read the panel at the outset. Evaluate the claim that {p}.", "{A} if the claim proves true.", "{A} if the claim proves false."),
    ("Using the display as it stands, work out whether {p}.", "{A} for an answer of yes.", "{A} for an answer of no."),
    ("Check the opening scan of the distant panel. Is it the case that {p}?", "{A} when the result comes back true.", "{A} when the result comes back false."),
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
    rng = Random(113949)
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
            twins = [(dict(room(example,family,headings[j]),fuel=57),goals,truth)
                     for example,truth in ((x,True),(y,False))]
            if not truth_order[j]:
                twins.reverse()
            yield rule[0],group,family,twins
