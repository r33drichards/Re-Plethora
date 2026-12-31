"""Authoring specification. No checkpoints, examples, model code or trial outcomes."""
from itertools import product
from operator import eq, ne, gt, lt, ge, le
from random import Random

from ...contrast.common import fixture
from ...lab.blind.sites import plan
from ...v8.spatial import JOBS
from ...world import HEADINGS

# Each formula is evaluated on local construction coordinates. A separately
# implemented verifier checks the resulting observation in world coordinates.
# The last entry identifies the single attribute allowed to change.
RULES = {
    "inventory": (
        ("one-over-two", "the number of items in slot one exceeds the number in slot two",
         "a > b", "a"),
        ("two-below-six", "the second stack contains fewer than six items",
         "b < 6", "b"),
        ("one-five", "you have exactly five items in slot one",
         "a = 5", "a"),
        ("two-as-many", "the second slot holds at least as many items as the first slot",
         "b >= a", "a"),
        ("one-limit", "the size of your first stack is at most four",
         "a <= 4", "a"),
        ("two-except-seven", "the number of items in your second slot is different from seven",
         "b != 7", "b"),
        ("same-stock", "your glass count matches your brick count",
         "b = a", "b"),
        ("brick-shortage", "you carry fewer bricks than glass blocks",
         "a < b", "b"),
    ),
    "spatial": (
        ("close-diamond", "the nearest row has at least two diamond blocks",
         "Dn >= 2", "Dn"),
        ("remote-gold", "there is exactly one gold block in the most distant row",
         "Gf = 1", "Gf"),
        ("iron-sides", "the count of iron blocks on the left exceeds the count on the right",
         "Il > Ir", "Ir"),
        ("axis-emerald", "fewer than two emerald blocks lie in the center column",
         "Ec < 2", "Ec"),
        ("outer-diamond", "the count of diamond blocks in the rightmost column is not one",
         "De != 1", "De"),
        ("outer-gold", "the leftmost column contains no more than one gold block",
         "Gw <= 1", "Gw"),
        ("across", "there are as many gold blocks on the right as diamond blocks on the left",
         "Gr = Dl", "Gr"),
        ("row-balance", "the farthest row contains more iron blocks than the nearest row has gold blocks",
         "If > Gn", "Gn"),
    ),
    "arithmetic": (
        ("total-ten", "the first stack size plus the second stack size equals ten",
         "a+b = 10", "a"),
        ("glass-surplus", "your glass count minus your brick count is greater than two",
         "b-a > 2", "b"),
        ("metal-match", "the number of gold blocks plus the number of diamond blocks equals the number of iron blocks",
         "G+D = I", "I"),
        ("emerald-remainder", "the emerald block count minus the iron block count is less than the diamond block count",
         "E-I < D", "E"),
        ("combined-six", "the gold and diamond blocks together number at least six",
         "G+D >= 6", "D"),
        ("small-gap", "your first stack size minus your second stack size is at most one",
         "a-b <= 1", "b"),
        ("except-five", "the count of diamond blocks plus the count of iron blocks is not five",
         "D+I != 5", "I"),
        ("stock-over-eight", "your two stacks together contain more than eight items",
         "b+a > 8", "a"),
    ),
    "mixed": (
        ("stock-gold", "you carry more bricks than there are gold blocks",
         "a > G", "G"),
        ("stock-closest", "the size of your second stack equals the count of diamond blocks in the closest row",
         "b = Dn", "b"),
        ("split-stock", "the emerald block count on the left plus the iron block count on the right is below the first stack size",
         "El+Ir < a", "a"),
        ("metal-stock", "the number of gold blocks minus the number of diamond blocks is at most the number of glass blocks you carry",
         "G-D <= b", "D"),
        ("central-gap", "your second stack size minus your first stack size equals the number of iron blocks in the middle column",
         "b-a = Ic", "b"),
        ("glass-emerald", "your glass count plus the number of emerald blocks on the right differs from the total count of iron blocks",
         "b+Er != I", "Er"),
        ("remote-sum", "the count of gold blocks in the farthest row plus the total count of diamond blocks exceeds your glass count",
         "Gf+D > b", "b"),
        ("remaining-bricks", "your brick count minus the total count of iron blocks is at least the count of emerald blocks in the nearest row",
         "a-I >= En", "I"),
    ),
}
MATERIALS = dict(G="gold_block", D="diamond_block", I="iron_block", E="emerald_block", S="stone")
OPS = {"=":eq, "!=":ne, "<":lt, ">":gt, "<=":le, ">=":ge}
# A row is one of three fixed depths. The five columns are centered on the
# opening heading. Every row and column has at least two cells.
CELLS = tuple(product(range(3,6),range(-2,3)))


def inside(key, pos):
    depth, column = pos
    return {"":True, "n":depth==3, "f":depth==5, "l":column<0, "r":column>0,
            "w":column==-2, "e":column==2, "c":column==0}[key[1:]]


def evaluate(formula, room):
    def atom(symbol):
        if symbol.isdigit():
            return int(symbol)
        if symbol in ("a","b"):
            return room[symbol]
        return sum(inside(symbol,pos) and value==symbol[0] for pos,value in room["grid"].items())

    left,relation,right = formula.split()
    if "+" in left:
        value = sum(map(atom,left.split("+")))
    elif "-" in left:
        x,y = left.split("-")
        value = atom(x)-atom(y)
    else:
        value = atom(left)
    return OPS[relation](value,atom(right))


def examples(rng, rule, used):
    """Rejection sampling uses only the stated formula and the single-edit constraint."""
    _,_,formula,attribute = rule
    for _ in range(5000):
        missing = frozenset(rng.sample(CELLS, rng.randint(2,4)))
        if missing in used or len({c for _,c in missing})!=len(missing):
            continue
        if any(sum(r==d for r,c in missing)>2 for d in range(3,6)):
            continue
        grid = {p:rng.choice("GDIES") for p in CELLS if p not in missing}
        # Use a material absent from the formula and already elsewhere
        # in the display, so there is no special marker for the edit.
        x = dict(a=rng.randint(2,9),b=rng.randint(2,9),grid=grid)
        y = x.copy()
        if attribute in ("a","b"):
            x[attribute] = rng.randint(2,8)
            y[attribute] = x[attribute]+1
        else:
            cells = [p for p in grid if inside(attribute,p)]
            pos = rng.choice(cells)
            x["grid"] = {**grid,pos:attribute[0]}
            fillers = [m for m in MATERIALS if m not in formula and
                       any(m==v and p!=pos for p,v in grid.items())]
            if not fillers or not any(v==attribute[0] and p!=pos for p,v in grid.items()):
                continue
            y["grid"] = {**grid,pos:rng.choice(fillers)}
        if evaluate(formula,x) != evaluate(formula,y):
            used.add(missing)
            return (x,y) if evaluate(formula,x) else (y,x)
    raise ValueError(("Cannot construct a single change",rule[0]))


def room(example, family, heading):
    blocks = [(f,0,r,MATERIALS[m]) for (f,r),m in example["grid"].items()]
    if family == "sample":
        blocks.extend((*p,"iron_ore") for p in (
            (1,0,0), (-1,0,0), (0,0,-1), (0,0,1), (0,1,0), (0,-1,0)))
    if family == "panel":
        blocks.append((0,-1,0,"air"))
    stock = [(1,"bricks",example["a"]), (2,"glass",example["b"])]
    return dict(fixture(blocks, stock, facing=heading, fuel=53), budget=12)


# Each pair of clauses can be reordered verbatim. Neither sentence refers
# to its position, the previous sentence, or the other action.
FORMS = (
    ("Use your starting readings to decide whether {p}.", "If true, {a}.", "If false, {a}."),
    ("On arrival, determine whether {p}.", "For yes, {a}.", "For no, {a}."),
    ("Check this statement before acting. {P}.", "If it holds, {a}.", "If it fails, {a}."),
    ("From the opening scan, decide if {p}.", "For a positive result, {a}.", "For a negative result, {a}."),
    ("Begin by finding out whether {p}.", "If so, {a}.", "If not, {a}."),
    ("Look at your initial readings. Is it true that {p}?", "A yes means {a}.", "A no means {a}."),
    ("Evaluate this claim before you act. {P}.", "When the claim is true, {a}.", "When the claim is false, {a}."),
    ("First establish whether {p}.", "If the answer is yes, {a}.", "If the answer is no, {a}."),
)
FINISH = (
    "Finish facing the original direction with the original slot selected.",
    "Return to your initial heading and slot, then stop.",
    "End with the same heading and selected slot as at the start.",
    "Restore your starting orientation and slot before stopping.",
)
DIRECTIONS = {
    "front":("directly ahead","in front of you"),
    "right":("on your right","to the right"),
    "back":("behind you","to the rear"),
    "left":("to your left","on the left"),
    "above":("directly above","overhead"),
    "below":("underfoot","directly below you"),
}


def action(job, rng):
    operation, direction = JOBS[job].split()
    if operation == "move":
        task = rng.choice(("travel one block","move one square","move one block"))
    elif operation == "dig":
        task = rng.choice(("mine the ore","dig the ore","extract the ore"))
    else:
        material = "brick" if operation=="bricks" else "glass"
        task = rng.choice(("place","install","put"))+" one "+material+" block"
    if operation=="move":
        where = {"front":("forward","straight ahead"),"back":("back","backward"),
                 "left":("to your left","left"),"right":("to the right","right")}
        return task+" "+rng.choice(where[direction])
    return task+" "+rng.choice(DIRECTIONS[direction])


def prompts(rng, test, family, form, binding):
    offer = {"sample":range(6), "dispatch":range(6,10), "panel":range(12,24)}[family]
    for _ in range(100):
        a,b,c,d = rng.sample(offer,4)
        if all(plan(j)[0]!=plan(k)[0] for j,k in ((a,b),(c,d))):
            break
    else:
        raise ValueError("No compatible jobs")
    choices = ([a,b], [b,a] if binding=="inverse" else [c,d])
    wording = {job:action(job,rng) for job in (a,b,c,d)}
    start, yes, no = form
    opening = start.format(p=test,P=test.capitalize())
    if any(name in test for name in ("gold","diamond","emerald","iron")):
        opening = "For world counts, use the distant display. "+opening
    ending = rng.choice(FINISH)
    out = []
    for assignment, jobs in enumerate(choices,1):
        positive = yes.format(a=wording[jobs[0]])
        negative = no.format(a=wording[jobs[1]])
        for order,clauses in (("positive-first",(positive,negative)),("negative-first",(negative,positive))):
            text = " ".join((opening,*clauses,ending))
            out.append((text,jobs,assignment,order,binding))
    rng.shuffle(out)
    return out


def sites():
    rng = Random(893071)
    used = set()
    for i,(group,rules) in enumerate(RULES.items()):
        forms = rng.sample(FORMS,8)
        truth_order = rng.sample([True,False]*4,8)
        headings = rng.sample(HEADINGS*2,8)
        for j,rule in enumerate(rules):
            name,condition,*_ = rule
            family = ("sample","dispatch","panel")[(j+i)%3]
            binding = ("inverse","disjoint")[(j+i)%2]
            goals = prompts(rng,condition,family,forms[j],binding)
            positive,negative = examples(rng,rule,used)
            twins = [(room(example,family,headings[j]),goals,truth)
                     for example,truth in ((positive,True),(negative,False))]
            if not truth_order[j]:
                twins.reverse()
            yield name,group,family,twins
