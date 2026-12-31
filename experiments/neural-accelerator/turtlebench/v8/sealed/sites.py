"""Author matched Minecraft scenarios using explicit positive and negative examples.

Coordinates are forward, up, right from the starting pose. Stocks are bricks,
glass in slots 1 and 2. Each pair differs in a single symbol or quantity. No
branch label or action is placed in the sensor fixture.
"""
from random import Random

from ...contrast.common import fixture
from ...v7.sealed.sites import MATERIAL, SYMBOL
from ...world import HEADINGS

ROW = [(4, 0, r) for r in range(-2, 3)]
GRID = [(f, 0, r) for f in (3, 4, 5) for r in (-1, 0, 1)]
ROWS = [(f, 0, r) for f in (3, 5) for r in (-2, -1, 0, 1)]

# Each contract occurs once with a changed stack and once with a changed panel.
# The independent reader in verifier.py uses only the opening observation.
CONTRACTS = {
    "indexed-gold": (ROW, (
        ("the slot one count points to gold when numbering the five blocks ahead from the left starting at one",
         (2,4,"IGSDI"), (3,4,"IGSDI")),
        ("you land on gold by counting across the five blocks from the left, one block per brick in slot one",
         (4,7,"SIDGS"), (4,7,"SIDIS")))),
    "net-stock": (ROW, (
        ("bricks minus glass equals gold minus iron in the five-block row ahead",
         (3,2,"GGDIS"), (3,2,"GSDIS")),
        ("subtracting slot two from slot one gives the number of gold blocks minus iron blocks across the row of five",
         (6,7,"IGIDS"), (5,7,"IGIDS")))),
    "diagonal-count": (GRID, (
        ("the four corners and center of the three-by-three patch contain as many gold blocks as the glass count",
         (8,3,"GIDSGIDIG"), (8,4,"GIDSGIDIG")),
        ("the number of gold tiles on either diagonal of the three-by-three patch matches slot two, counting the center once",
         (3,2,"IGGSDSGIS"), (3,2,"IGGSDSIIS")))),
    "boundary-count": (ROW, (
        ("the number of material changes walking along the five-block row equals your brick count",
         (3,5,"GIIDS"), (3,5,"GIISS")),
        ("the five tiles ahead have one boundary between unlike neighbors for every item in slot one",
         (2,3,"DDGGI"), (3,3,"DDGGI")))),
    "row-shift": (ROWS, (
        ("sliding the near four-block row right by the slot two count with wraparound yields the far row",
         (5,2,"GIDSDSGI"), (5,3,"GIDSDSGI")),
        ("moving each of the four near tiles right one place per glass item, wrapping around, would reproduce the far row",
         (4,3,"DISGISGD"), (4,3,"DISGISID")))),
    "edge-load": (GRID, (
        ("you have exactly two bricks per iron edge midpoint in the three-by-three patch, ignoring corners and center",
         (6,5,"GIDISGGIS"), (6,5,"GIDISGGGS")),
        ("twice the number of iron neighbors sharing an edge with the center tile in the three-by-three patch equals slot one",
         (6,4,"DISGIISIG"), (5,4,"DISGIISIG")))),
    "open-window": (ROW, (
        ("exactly one diamond lies strictly between positions given by the two stack counts in the five-block row, numbered from one on the left",
         (1,4,"GDISG"), (2,4,"GDISG")),
        ("the five-block row has a single diamond strictly inside the range from the brick count to the glass count, with the left tile numbered one",
         (2,5,"SGDIG"), (2,5,"SGDDG")))),
    "column-matches": (ROWS, (
        ("the two rows of four have as many matching positions as there are items in slot two",
         (7,2,"GDSIGSII"), (7,2,"GDSIGDII")),
        ("the glass count equals the number of columns where the near and far tiles are the same material across the two rows of four",
         (5,3,"DIGSDIDS"), (5,2,"DIGSDIDS")))),
}


def workspace(group, variant):
    if group == "routes":
        return "dispatch", [], "Keep the starting heading at the end.", [
            ("FF", "advance two blocks"), ("BB", "reverse two blocks"),
            ("LFFR", "travel two squares to the left"), ("RFFL", "travel two squares to the right")]
    if group == "building":
        return "panel", [(0,-1,0,"air")], "Stay here and restore your slot and heading.", [
            ("P", "lay one brick block ahead"), ("2H1", "install glass directly above"),
            ("V", "set a brick block beneath you"), ("R2P1L", "install glass immediately to your right")]
    if group == "industry":
        ore = ("coal_ore", "iron_ore")[variant]
        cells = [(1,0,0,ore), (0,1,0,ore), (0,-1,0,ore), (0,0,-1,ore)]
        return "sample", cells, "Keep all drops. Stay put and restore your heading.", [
            ("X", "extract the ore in front"), ("A", "remove the ore above you"),
            ("Z", "dig the ore underfoot"), ("LXR", "take the ore to your left")]
    if group == "green":
        cells = []
        for f,r in [(1,0),(-1,0),(0,-1),(0,1)]:
            cells.extend([(f,-1,r,"farmland[moisture=7]"), (f,0,r,"wheat[age=7]")])
        return "wheat", cells, "Keep the yield without replanting. Finish in your original pose.", [
            ("X", "reap the wheat in front"), ("LLXRR", "cut the wheat at your back"),
            ("LXR", "gather the wheat on your left"), ("RXL", "harvest the wheat on your right")]
    raise ValueError(group)


FORMS = (
    "Use the initial readings. If {p}, {a}. Otherwise {b}.",
    "Before acting, check whether {p}. If true, {a}. If false, {b}.",
    "{A} if {p}. For any other result, {b}.",
    "{B} unless {p}. If the condition is true, {a}.",
    "Check the starting scene. When {p}, {a}. In every other case, {b}.",
    "Start by testing whether {p}. For a negative answer, {b}. For a positive answer, {a}.",
    "If {p}, your job is to {a}. If that condition fails, {b}.",
    "Determine whether {p}. On a match, {a}. On a mismatch, {b}.",
)


def pairs():
    groups = ("routes","industry","green","building")
    rng = Random(813209)
    for i,(rule,(positions,settings)) in enumerate(CONTRACTS.items()):
        for j,(condition,positive,negative) in enumerate(settings):
            group = groups[(i+2*j) % 4]
            family, work, end, choices = workspace(group, j)
            facing = HEADINGS[(i+3*j) % 4]
            order = rng.sample(range(4), 4)
            forms = rng.sample(FORMS, 4)
            requests = []
            # Separate the two wheat actions sharing their initial left turn.
            swap = rng.choice((1,2))
            for yes, form in zip(order, forms, strict=True):
                no = yes ^ swap
                a,b = choices[yes][1], choices[no][1]
                text = form.format(p=condition, a=a, b=b, A=a.capitalize(), B=b.capitalize())
                requests.append((text+" "+end, yes, no))
            twins = []
            for truth,(a,b,pattern) in ((True,positive),(False,negative)):
                panel = [(*pos,MATERIAL[m]) for pos,m in zip(positions, pattern, strict=True)]
                stock = [(1,"bricks",a),(2,"glass",b)]
                f = fixture([*work,*panel], stock, facing=facing, fuel=54)
                lessons = []
                for text,yes,no in requests:
                    code = choices[yes if truth else no][0]
                    lessons.append((text,[SYMBOL[c] for c in code]+["stop"],yes,no))
                twins.append((dict(f, budget=14), lessons, truth))
            rng.shuffle(twins)
            yield rule,group,family,twins
