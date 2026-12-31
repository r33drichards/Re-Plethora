"""Hand-authored scene pairs and task language. No model or score dependencies."""
from random import Random

from ...contrast.common import fixture
from ...v8.spatial import JOBS
from ...world import HEADINGS

MATERIAL = dict(G="gold_block", I="iron_block", D="diamond_block", S="stone")
# Each line gives the rule and its wording, then the two stock quantities and the
# rows of the panel from nearest to farthest. The first example is positive.
SETTINGS = {
    "gold-total": (
        "the count of gold blocks exceeds three",
        (5,7,"GIDGG IGSDS"), (5,7,"GIDGG ISSDS")),
    "diamond-iron": (
        "the count of diamond blocks is less than the count of iron blocks",
        (3,6,"GIDI DGSI"), (3,6,"GIDI DGSG")),
    "equal-stacks": (
        "the first stack size equals the second stack size",
        (6,6,"DIGID"), (6,5,"DIGID")),
    "glass-total": (
        "the number of items in slot two is greater than four",
        (7,5,"DGS SII DGI"), (7,4,"DGS SII DGI")),
    "nearest-iron": (
        "the count of iron blocks in the closest row is exactly two",
        (4,3,"IGIDS DIGGI GSIID"), (4,3,"DGIDS DIGGI GSIID")),
    "farthest-gold": (
        "the count of gold blocks in the furthest row is below two",
        (5,4,"DGIGS IDGGI GIDSI"), (5,4,"DGIGS IDGGI GIDSG")),
    "left-diamond": (
        "the count of diamond blocks on the left is more than one",
        (2,6,"GDIGI DIGGI"), (2,6,"GSIGI DIGGI")),
    "middle-gold": (
        "the count of gold blocks in the middle column equals one",
        (3,7,"DGIGD IDGIG GDIID"), (3,7,"DGIGD IDSIG GDIID")),
    "stock-sum": (
        "the first stack size plus the second stack size equals eight",
        (3,5,"SIDG GISD"), (4,5,"SIDG GISD")),
    "combined-metals": (
        "the count of gold blocks plus the count of diamond blocks exceeds the count of iron blocks",
        (6,4,"GIID GIDS"), (6,4,"SIID GIDS")),
    "stock-gap": (
        "the first stack size minus the second stack size is less than three",
        (7,5,"GID DIS"), (8,5,"GID DIS")),
    "stock-panel": (
        "the count of gold blocks plus the count of diamond blocks equals the first stack size",
        (5,4,"GIGID IIGSD"), (5,4,"GIGII IIGSD")),
}

# Familiar and new constructions each include affirmative-first and negative-first
# wording. Every site uses both orders for each class of phrasing.
FAMILIAR = (
    ("If {p}, {a}. Otherwise {b}.", "Unless {p}, {b}. Otherwise {a}."),
    ("When {p}, {a}. If not, {b}.", "Test if {p}. If false, {b}. If true, {a}."),
    ("{A} if {p}. In every other case, {b}.", "Check if {p}. If not, {b}. If yes, {a}."),
    ("Is it true that {p}? If so, {a}. If not, {b}.", "{B} unless {p}. If true, {a}."),
)
NOVEL = (
    ("Consider whether {p}. A yes means you should {a}. A no means you should {b}.",
     "Use the opening readings. Only if it is false that {p} should you {b}. If true, {a}."),
    ("Your first decision is whether {p}. For a match, {a}. For a miss, {b}.",
     "{B} except when {p}. In that exception, {a} instead."),
    ("{A} exactly when {p}. The alternative for a false result is to {b}.",
     "Before acting, decide whether {p}. For a negative answer, {b}. For a positive one, {a}."),
    ("If the starting readings show that {p}, your job is to {a}. If they do not, {b}.",
     "Treat the claim that {p} as a test. When it fails, {b}. When it holds, {a}."),
)
# Each family has four job sets. Indices are v8.spatial.JOBS. Alternatives
# are paired across the halves, so each option is used once per wording class.
OPTIONS = {
    "sample": ((0,4,5,1), (2,4,0,3), (1,3,4,5), (5,0,1,2)),
    "dispatch": ((6,7,8,9), (9,8,6,7), (7,6,9,8), (8,9,7,6)),
    "panel": ((12,22,17,19), (15,23,18,16), (13,12,22,21), (16,19,20,17)),
}


def instruction(job, rng):
    operation, direction = JOBS[job].split()
    where = rng.choice({
        "front": ("directly ahead","in front of you"),
        "right": ("on your right","to the right"),
        "back": ("behind you","to the rear"),
        "left": ("to your left","on the left"),
        "above": ("overhead","above you"),
        "below": ("below","underfoot"),
    }[direction])
    if operation == "dig":
        action = rng.choice(("mine the ore","dig the ore","extract one ore block"))
    elif operation == "move":
        action = rng.choice(("go one block","travel one step","move one square"))
    else:
        material = "glass" if operation == "glass" else "brick"
        action = rng.choice(("place ", "put ", "install ")) + material
    return action+" "+where


def plan(job):
    """Encode the four work options with primitive turtle calls, including stop."""
    operation, direction = JOBS[job].split()
    if operation == "move" and direction == "back":
        return ["back", "stop"]
    left, right = "turnLeft", "turnRight"
    turn = {"left":[left], "right":[right], "back":[left,left]}.get(direction, [])
    restore = [left if a == right else right for a in reversed(turn)]
    cmd = {"move":"forward", "dig":"dig"}.get(operation, "place")
    cmd += {"above":"Up", "below":"Down"}.get(direction, "")
    core = ["select2",cmd,"select1"] if operation == "glass" else [cmd]
    return turn + core + restore + ["stop"]


def room(family, heading, example):
    a,b,panel = example
    blocks = []
    if family == "sample":
        blocks.extend((*p,"iron_ore") for p in (
            (1,0,0), (-1,0,0), (0,0,-1), (0,0,1), (0,1,0), (0,-1,0)))
    if family == "panel":
        blocks.append((0,-1,0,"air"))
    for f, row in enumerate(panel.split(), 3):
        for r, name in enumerate(row, -(len(row)//2)):
            blocks.append((f,0,r,MATERIAL[name]))
    start = fixture(blocks, [(1,"bricks",a),(2,"glass",b)], facing=heading, fuel=52)
    return dict(start,budget=12)


def sites():
    rng = Random(876129)
    for i,(rule,(condition,yes,no)) in enumerate(SETTINGS.items()):
        group = ("simple","spatial","composed")[i//4]
        family = ("sample","dispatch","panel")[i%3]
        heading = HEADINGS[(i + i//4) % 4]
        jobs = list(OPTIONS[family][i//3])
        templates = FAMILIAR[i%4] + NOVEL[(i+1)%4]
        goals = []
        for j,form in enumerate(templates):
            first,second = jobs[j],jobs[(j+2)%4]
            a,b = (instruction(job,rng) for job in (first,second))
            text = form.format(p=condition,a=a,b=b,A=a.capitalize(),B=b.capitalize())
            text += " " + rng.choice(("Restore the starting heading and selected slot.",
                                     "End with the same orientation and slot."))
            goals.append((text, [first,second], j>=2))
        rng.shuffle(goals)
        twins = [(room(family,heading,item), goals, truth) for truth,item in ((True,yes),(False,no))]
        rng.shuffle(twins)
        yield rule,group,family,twins
