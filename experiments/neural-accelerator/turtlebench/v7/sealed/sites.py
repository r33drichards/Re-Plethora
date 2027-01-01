"""Author the test inputs and both possible responses, independently of training.

A pair changes just one observed item count or block material. Each room offers
four directions of work. All are executable for either outcome of the rule.
Predicates here use hand-written true/false examples. verifier.py computes each
predicate from an observation without knowing the example's designated label.
"""
from ...contrast.common import fixture
from ...world import ACTIONS, HEADINGS

SYMBOL = dict(zip("FBUDLRXAZPHVSTGJ12C", ACTIONS[:-1], strict=True))
MATERIAL = dict(G="gold_block", I="iron_block", D="diamond_block", S="stone")
LINE = [(3, 0, j) for j in range(-2, 3)]
GRID = [(i, 0, j) for i in range(3, 6) for j in range(-1, 2)]
RING = [(3, 0, -1), (3, 0, 0), (3, 0, 1), (4, 0, 1),
        (5, 0, 1), (5, 0, 0), (5, 0, -1), (4, 0, -1)]

# Each row holds two independent matched pairs. For each pair the first value
# satisfies the rule and the second violates it. Inventory pairs use slots 1,2.
RULES = {
    "equal-halves": (
        "the total item count in slots one and two is even",
        "the combined count of both stacks splits evenly in half",
        None, (((5, 3), (6, 3)), ((7, 7), (7, 6)))),
    "whole-batches": (
        "the slot one count is divisible by the slot two count",
        "slot one can be packed into whole groups the size of slot two with none left",
        None, (((9, 3), (8, 3)), ((12, 4), (12, 5)))),
    "mirror": (
        "the five-block row ahead reads the same in both directions",
        "the materials across the five blocks ahead form a mirror image",
        LINE, (("IGDGI", "IGDII"), ("DSISD", "DSISG"))),
    "majority": (
        "gold makes up more than half the five-block row ahead",
        "gold blocks are a strict majority in the row of five",
        LINE, (("GIGDG", "GIDDG"), ("SGGGS", "SSGGS"))),
    "lever": (
        "the gold blocks in the row balance about its center by distance",
        "the sums of gold block distances from the center tile are equal left and right",
        LINE, (("GISDG", "GISDS"), ("DGGGI", "GGGGI"))),
    "exclusive-or": (
        "exactly one end of the five-block row ahead is iron",
        "the row of five has iron on one end but not both",
        LINE, (("IGGDG", "IGGDI"), ("SGIDI", "SGIDS"))),
    "path": (
        "a side-connected path of gold crosses the 3 by 3 patch from its near to far edge",
        "gold links the near and far edges of the 3 by 3 patch without diagonal steps",
        GRID, (("GSSGGSIGS", "GSSGSSIGS"), ("SSGGGGGSS", "SSGGSGGSS"))),
    "palette": (
        "the row of five ahead uses exactly three distinct materials",
        "there are three and only three different block types in the row ahead",
        LINE, (("GIGDI", "GIGDS"), ("SSDGS", "SSDDS"))),
    "ring-alternation": (
        "gold and iron alternate all the way around the square ring ahead",
        "each gold tile in the eight-tile ring has iron neighbors and vice versa",
        RING, (("IGIGIGIG", "IGIGIGII"), ("GIGIGIGI", "GGGIGIGI"))),
    "longest-run": (
        "the longest unbroken line of iron in the five blocks ahead has length two",
        "the longest streak of adjacent iron blocks in the row ahead is exactly two",
        LINE, (("GIIDI", "GIIII"), ("IISIG", "IGSIG"))),
}


def activity(group, variant):
    """Return hardware, end-condition reminder and the four work alternatives."""
    if group == "industry":
        ore = "iron_ore" if variant == 0 else "coal_ore"
        blocks = [(1, 0, 0, ore), (0, 1, 0, ore), (0, -1, 0, ore), (0, 0, -1, ore)]
        return "sample", blocks, "Stay here and restore your heading.", [
            ("X", "mine the ore directly ahead"), ("A", "dig the ore overhead"),
            ("Z", "take the ore below you"), ("LXR", "mine the ore on your left")]
    if group == "building":
        return "panel", [(0, -1, 0, "air")], "End here with the original heading and slot.", [
            ("P", "place brick in front"), ("2H1", "put glass overhead"),
            ("V", "fill the hole below with brick"), ("R2P1L", "put glass on your right")]
    if group == "green":
        blocks = []
        for f, r in ((1, 0), (-1, 0), (0, -1), (0, 1)):
            blocks.extend([(f, -1, r, "farmland[moisture=7]"), (f, 0, r, "wheat[age=7]")])
        return "wheat", blocks, "Stay put, face forward again and leave the plot bare.", [
            ("X", "cut the wheat ahead"), ("LLXRR", "reap the wheat behind you"),
            ("LXR", "harvest the left wheat"), ("RXL", "cut the wheat to your right")]
    if group == "routes":
        return "dispatch", [], "Finish facing your original direction.", [
            ("F", "go one step forward"), ("B", "move back one step"),
            ("LFR", "move one square left"), ("RFL", "move one space right")]
    raise ValueError(group)


FORMS = (
    "If {p}, {a}. Otherwise {b}.",
    "Check whether {p}. If so, {a}. If not, {b}.",
    "{A} when {p}. In all other cases, {b}.",
    "Unless {p}, {b}. If it holds, {a}.",
    "When {p}, {a}. If that test fails, {b}.",
    "{B} unless {p}. If the condition holds, {a}.",
    "Decide from the starting state. If {p}, {a}. If not, {b}.",
    "Test whether {p}. On a failure, {b}. On a pass, {a}.",
)


def instruction(form, phrase, a, b, end):
    return FORMS[form].format(p=phrase, a=a, b=b, A=a.capitalize(), B=b.capitalize())+" "+end


def pairs():
    """No outcome appears in the fixture, including goal-independent variant tags."""
    groups = ("industry", "building", "green", "routes")
    from random import Random
    order = Random(70631)
    for i, (rule, (p, q, positions, examples)) in enumerate(RULES.items()):
        for j, (positive, negative) in enumerate(examples):
            group = groups[(i+2*j) % len(groups)]
            family, blocks, end, choices = activity(group, j)
            facing = HEADINGS[(3*i+j) % 4]
            mapping = [0,1,2,3]
            order.shuffle(mapping)
            forms = list(range(len(FORMS)))
            order.shuffle(forms)
            twins = []
            for truth, value in [(True, positive), (False, negative)]:
                counts = value if positions is None else ((4, 6) if j else (5, 3))
                hardware = list(blocks)
                if positions:
                    hardware.extend((*c, MATERIAL[m]) for c,m in zip(positions, value, strict=True))
                stock = [(1,"bricks",counts[0]), (2,"glass",counts[1])]
                f = fixture(hardware, stock, facing=facing, fuel=48)
                requests = []
                for n, yes in enumerate(mapping):
                    no = mapping[n ^ 1]
                    form = forms[n if truth else n+4]
                    phrase = (p, q)[(n+j) % 2]
                    goal = instruction(form, phrase, choices[yes][1], choices[no][1], end)
                    action = choices[yes if truth else no][0]
                    plan = [SYMBOL[c] for c in action] + ["stop"]
                    requests.append((goal, plan, yes, no))
                twins.append((dict(f, budget=12), requests, truth))
            order.shuffle(twins)
            yield rule, group, family, twins
