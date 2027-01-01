"""Procedural construction lessons. Coordinates are local until the fixture is exported."""

from random import Random

from ..world import DIRECTIONS, HEADINGS, World, compact

# First and second finishes. The stock order can vary independently of the request.
_FINISHES = (
    ("cobblestone", "oak_planks"),
    ("oak_planks", "stone"),
    ("stone", "spruce_planks"),
    ("bricks", "cobblestone"),
)
_F = "forward"
_B = "back"
_U = "up"
_D = "down"
_L = "turnLeft"
_R = "turnRight"
_P = "place"
_TOP = "placeUp"
_FOOT = "placeDown"
_ONE = "select1"
_TWO = "select2"


class _Site:
    def __init__(self, rng, variant):
        self.rng = rng
        self.face = rng.randrange(4)
        self.fuel = rng.choice((12, 19, 38, 64, 93))
        self.a, self.b = _FINISHES[variant % 4]
        self.items = [[1, self.a, rng.randint(5, 11)], [2, self.b, rng.randint(4, 9)]]
        self.flip = bool(variant & 4)
        self.length = 2 + variant // 8 % 3
        self.style = variant >= 16
        self.cells = {}
        self.choices = []
        # Irregular walkable shoulders, missing ground and short retaining walls.
        # The central lane and both cells directly to the sides stay available.
        for side in (-1, 1):
            for along in range(-2, rng.randint(2, 4)):
                edge = rng.choice((1, 2))
                ground = rng.choice(("air", "dirt", "stone", "air", "grass_block"))
                if ground != "grass_block":
                    self.put(along, -1, side, ground)
                if along == 0 or (edge == 1 and ground == "air"):
                    edge = 2
                for y in range(rng.randrange(3)):
                    self.put(along, y, edge * side, rng.choice(("stone", "bricks")))

    def put(self, along, height, right, block):
        self.cells[along, height, right] = block

    def lane(self, start, end, height=-1, material="air"):
        for i in range(start, end + 1):
            self.put(i, height, 0, material)

    def add(self, family, brief, detail, *actions):
        phrase = (detail if self.style else brief).format(
            a=self.a.replace("_", " "), b=self.b.replace("_", " "), n=self.length
        )
        self.choices.append((family, phrase, [*actions, "stop"]))

    def export(self):
        fx, _, fz = DIRECTIONS[self.face]
        rx, _, rz = DIRECTIONS[(self.face + 1) % 4]
        blocks = [[i * fx + j * rx, h, i * fz + j * rz, name] for (i, h, j), name in sorted(self.cells.items())]
        fixture = dict(facing=HEADINGS[self.face], fuel=self.fuel, blocks=blocks, items=self.items, drops=[])
        states = set()
        openings = set()
        prompts = set()
        for _, instruction, plan in self.choices:
            world = World(fixture)
            for action in plan:
                if not world.step(action):
                    raise ValueError((instruction, plan, world.errors, fixture))
            states.add(compact(world.state()))
            openings.add(plan[0])
            prompts.add(instruction)
        if len(openings) < 2 or len(states) != len(prompts) or len(states) != len(self.choices):
            raise ValueError(("ambiguous lesson", self.choices))
        return fixture, self.choices


def _alcove(s):
    s.lane(-1, 1)
    s.put(2, 0, 0, "bricks")
    s.add("placement", "Put {a} in front.", "Stay here and set one block of {a} directly ahead.", _P)
    s.add("placement", "Cap the cell above with {a}.", "I need one piece of {a} just over your head.", _TOP)
    s.add(
        "placement",
        "Patch the hole underfoot with {a}.",
        "Place {a} immediately below the turtle and stop.",
        _FOOT,
    )
    s.add(
        "placement",
        "Use slot 2 to plug the floor.",
        "Lay one {b} block under yourself. Leave slot two active.",
        _TWO,
        _FOOT,
    )
    s.add(
        "placement",
        "Fit a {b} ceiling from slot two.",
        "Choose the second stack and put one block overhead.",
        _TWO,
        _TOP,
    )
    s.add(
        "placement", "Put {b} ahead using slot 2.", "Switch to the {b} stack and wall off the front.", _TWO, _P
    )


def _clearance(s):
    if s.flip:
        s.put(1, 0, 0, "dirt")
    s.lane(0, 0)
    s.put(1, 1, 0, "stone")
    old = ["dig"] if s.flip else []
    s.add(
        "clearance",
        "Seal the front with {a} only if open.",
        "Check ahead. Fit one {a} block if vacant, otherwise do nothing.",
        *([] if old else [_P]),
    )
    if old:
        s.add(
            "repair",
            "Give me a fresh {a} face ahead.",
            "Remove dirt in front if present, then install {a} there.",
            *old,
            _P,
        )
    else:
        s.add(
            "clearance",
            "Clear dirt ahead if present.",
            "Open the doorway by removing any dirt at eye level. Leave a clear doorway alone.",
        )
    s.add(
        "repair",
        "Frame the front in {b}, taking out any dirt first.",
        "Replace any dirt ahead with {b} from slot 2. Fill it even if already open.",
        *old,
        _TWO,
        _P,
    )
    s.add(
        "clearance",
        "Use {a} overhead if the front is blocked, below otherwise.",
        "If dirt blocks the entrance, cap the ceiling with {a}. If clear, patch the floor instead.",
        _TOP if old else _FOOT,
    )
    s.add(
        "clearance",
        "Open the entrance if needed and step in.",
        "Move forward once, digging only if dirt bars the way.",
        *old,
        _F,
    )


def _sample_wall(s):
    if s.flip:
        s.items[0][1], s.items[1][1] = s.b, s.a
    pick = [_TWO] if s.flip else []
    other = [] if s.flip else [_TWO]
    s.lane(0, 0)
    s.lane(1, 2, -1, "stone")
    s.put(2, 0, 0, "gold_block")
    s.add(
        "materials", "Place {a} ahead.", "Find the stack of {a} and install one straight in front.", *pick, _P
    )
    s.add(
        "materials",
        "Face left and place {a}.",
        "Turn a quarter left. Put {a} on that side and keep facing it.",
        _L,
        *pick,
        _P,
    )
    s.add(
        "materials",
        "Turn right to put up a {b} sample.",
        "Face the right-hand bay and set one block of {b} there.",
        _R,
        *other,
        _P,
    )
    s.add(
        "materials",
        "Put {a} above, then {b} in front.",
        "Use {a} for the ceiling and finish with {b} on the front face.",
        *pick,
        _TOP,
        _ONE if s.flip else _TWO,
        _P,
    )
    s.add(
        "materials",
        "Select {b} without placing anything.",
        "Prepare the {b} stack for inspection. Stop once selected.",
        *other,
    )
    s.add(
        "materials",
        "Put one block from each slot ahead and below, in that order.",
        "Use slot one in front, switch to the second for the floor.",
        _P,
        _TWO,
        _FOOT,
    )


def _span(s):
    n = s.length
    s.lane(1 - n, n - 1)
    s.lane(n, n, -1, "gold_block")
    deck = [_FOOT] + [_F, _FOOT] * (n - 1)
    s.add(
        "bridge",
        "Lay a {n}-block {a} bridge starting beneath you and going forward.",
        "Cover {n} gaps with {a} from here toward the gold bank. Stay above the last patch.",
        *deck,
    )
    s.add(
        "bridge",
        "Bridge backwards for {n} tiles in {a}, including this one.",
        "Start with {a} underfoot, then extend behind to a total of {n} without turning. End above the last tile.",
        _FOOT,
        *([_B, _FOOT] * (n - 1)),
    )
    s.add(
        "bridge",
        "Cross to the gold bank, paving from here with {a}.",
        "Lay {a} below each gap from this one forward, then park over the gold.",
        *deck,
        _F,
    )
    s.add(
        "bridge",
        "Span the forward gap with {b} starting here and return.",
        "Use slot two to cover all {n} gaps from here toward gold. Back up to the start.",
        _TWO,
        *deck,
        *([_B] * (n - 1)),
    )
    s.add(
        "bridge",
        "Skip this hole and place {a} under the next spot.",
        "Go forward one cell. Put just one {a} block underneath there.",
        _F,
        _FOOT,
    )


def _steps(s):
    n = s.length
    s.lane(-n, n, -1, "stone")
    s.put(n + 1, n - 1, 0, "gold_block")
    s.add(
        "stairs",
        "Build {n} rising {a} steps ahead, stepping up before each placement.",
        "Rise and advance for each of {n} steps, laying {a} underfoot each time. Finish on top.",
        *([_U, _F, _FOOT] * n),
    )
    s.add(
        "stairs",
        "Climb backwards on {n} new {a} stairs.",
        "Go up then back for every step, placing {a} underneath. Do that {n} times without turning.",
        *([_U, _B, _FOOT] * n),
    )
    s.add(
        "column",
        "Tower straight up {n} blocks with {a}.",
        "Build a pillar under yourself by rising and placing {a} below {n} times.",
        *([_U, _FOOT] * n),
    )
    s.add(
        "stairs",
        "Place one {a} step ahead. Stay at the foot.",
        "Start the staircase with just a single {a} block directly in front of you.",
        _P,
    )
    s.add(
        "stairs",
        "Make a two-step {b} stair ahead and stand on its top.",
        "Switch to slot 2. Put down two ascending {b} steps forward, ending over the second.",
        _TWO,
        *([_U, _F, _FOOT] * 2),
    )


def _facade(s):
    n = s.length
    s.lane(1, 1, -1, "bricks")
    for y in range(n):
        s.put(1, y, 0, "dirt")
    s.add(
        "repair",
        "Replace only the bottom dirt block with {a}.",
        "Swap the dirt directly ahead for {a} without touching the upper levels.",
        "dig",
        _P,
    )
    s.add(
        "repair",
        "Put {b} in place of the top dirt block.",
        "Rise to the top of the {n}-high dirt post. Replace its cap with {b} from slot 2 and stay there.",
        *([_U] * (n - 1)),
        "dig",
        _TWO,
        _P,
    )
    s.add(
        "repair",
        "Resurface all {n} dirt levels in {a}, ending at the top.",
        "Work upward, swapping every dirt block in the front column for {a}. Stop facing the last repair.",
        "dig",
        _P,
        *([_U, "dig", _P] * (n - 1)),
    )
    s.add(
        "demolition",
        "Strip the dirt post and descend to your starting point.",
        "Remove all {n} dirt blocks ahead from bottom to top, then come straight down.",
        "dig",
        *([_U, "dig"] * (n - 1)),
        *([_D] * (n - 1)),
    )
    s.add(
        "column",
        "Extend the dirt post upward by one {a} block.",
        "Keep the {n}-high dirt column intact. Add {a} on top and stay level with the new cap.",
        *([_U] * n),
        _P,
    )


def _pavers(s):
    # Every other tile is missing. Each phase requires a different response
    # to the same repair request, including the very first action.
    holes = [s.flip, not s.flip, s.flip, not s.flip]
    for i, empty in enumerate(holes):
        s.put(i, -1, 0, "air" if empty else "bricks")
    s.put(4, 0, 0, "gold_block")
    route = []
    for i, empty in enumerate(holes):
        if i:
            route.append(_F)
        if empty:
            route.append(_FOOT)
    closest = [] if holes[0] else [_F]
    s.add(
        "paving",
        "Fill the missing tiles with {a} up to the gold wall.",
        "Follow the four-cell path from here, laying {a} only in holes. Stop facing the gold at close range.",
        *route,
    )
    s.add(
        "paving",
        "Repair this path in {b} and come back.",
        "Use the second stack on both holes along the four tiles starting here. Return by backing up.",
        _TWO,
        *route,
        _B,
        _B,
        _B,
    )
    s.add(
        "paving",
        "Patch only the first gap with {a}, checking here first.",
        "Find the nearest hole starting underfoot and going forward. Put one {a} in it and stay there.",
        *closest,
        _FOOT,
    )
    s.add(
        "paving",
        "Stand over the first hole without fixing it.",
        "Check here before moving. If already over a gap, stay still. Otherwise go one forward.",
        *closest,
    )
    s.add(
        "paving",
        "Travel to the gold wall without making repairs.",
        "Ignore the gaps. Move forward three cells to the gold barrier.",
        _F,
        _F,
        _F,
    )


def _border(s):
    s.lane(0, 3)
    s.put(4, -1, 0, "stone")
    s.add(
        "pattern",
        "Lay {a} here and {b} one tile forward.",
        "Start with slot one underfoot. Advance and set the second material below, remaining there.",
        _FOOT,
        _F,
        _TWO,
        _FOOT,
    )
    s.add(
        "pattern",
        "Pave here in {b} and one step ahead in {a}.",
        "Use slot two below, move forward, then switch back to slot one and fill that gap.",
        _TWO,
        _FOOT,
        _F,
        _ONE,
        _FOOT,
    )
    s.add(
        "pattern",
        "Make a three-tile {a} strip with a {b} center.",
        "Pave from here forward. Use slot one on both ends and slot two in the middle, ending over tile three.",
        _FOOT,
        _F,
        _TWO,
        _FOOT,
        _F,
        _ONE,
        _FOOT,
    )
    s.add(
        "pattern",
        "Pave the middle pair of this four-tile trench with {a}.",
        "Leave both ends of the trench open. Use {a} under cells one and two ahead, finishing over the second.",
        _F,
        _FOOT,
        _F,
        _FOOT,
    )
    s.add(
        "pattern",
        "Stripe four gaps with alternating {b} and {a}, starting here.",
        "Starting below you, alternate slots two and one twice going forward. Stay on the fourth tile.",
        _TWO,
        _FOOT,
        _F,
        _ONE,
        _FOOT,
        _F,
        _TWO,
        _FOOT,
        _F,
        _ONE,
        _FOOT,
    )


def _power(s):
    s.fuel = 0 if s.flip else s.rng.randint(2, 8)
    s.items[1] = [2, "coal", 1]
    s.lane(0, 2)
    burn = [_TWO, "refuel", _ONE] if not s.fuel else []
    s.add(
        "fuel",
        "Refuel only on empty, restoring slot one.",
        "If the tank is dry, burn one coal and reselect the first stack. Otherwise do nothing.",
        *burn,
    )
    s.add(
        "fuel",
        "Build a two-tile {a} deck from here, refueling only if stranded.",
        "Pave here and one forward with {a}. If the tank starts empty, use coal before building and return to slot 1.",
        *burn,
        _FOOT,
        _F,
        _FOOT,
    )
    s.add(
        "fuel",
        "Only patch the gap here with {a}. Save the coal.",
        "No need to move or refuel. Put a single {a} block underneath.",
        _FOOT,
    )
    s.add(
        "fuel",
        "Lay {a} one cell ahead if you can move. Otherwise stay and lay it here. Face right to finish.",
        "Without consuming coal, move forward once if fueled and place {a} underneath wherever you end up. Then face right.",
        *([_F] if s.fuel else []),
        _FOOT,
        _R,
    )
    s.add(
        "fuel",
        "Use the coal, switch back to slot one, and mount {a} overhead.",
        "Burn the spare coal even with fuel remaining. Reselect {a} and fit one ceiling block.",
        _TWO,
        "refuel",
        _ONE,
        _TOP,
    )
    s.add(
        "fuel",
        "Set {a} ahead without burning coal.",
        "Keep the spare coal and put a single block in front from slot one.",
        _P,
    )


def _liner(s):
    n = s.length
    s.lane(0, n - 1, 1, "dirt")
    s.lane(0, n - 1, -1, "dirt")
    s.put(n, 0, 0, "stone")
    s.add(
        "renovation",
        "Renew the ceiling immediately overhead with {a}.",
        "Remove just the dirt above you and fit {a} in its place.",
        "digUp",
        _TOP,
    )
    s.add(
        "renovation",
        "Retile the floor here with {a}.",
        "Change the dirt directly under the turtle to {a} and stop.",
        "digDown",
        _FOOT,
    )
    s.add(
        "renovation",
        "Give this cell a {b} floor and a {b} ceiling.",
        "Take out the dirt below and overhead. Select slot two and fill both openings.",
        "digDown",
        "digUp",
        _TWO,
        _FOOT,
        _TOP,
    )
    s.add(
        "renovation",
        "Refit all {n} ceiling panels with {a}.",
        "Replace the dirt overhead with {a} along the passage starting here. Stop facing the end wall.",
        "digUp",
        _TOP,
        *([_F, "digUp", _TOP] * (n - 1)),
    )
    s.add(
        "renovation",
        "Replace the floor one ahead with {b} and come back.",
        "Skip this floor tile. Step forward, change the dirt underneath to {b} using slot 2, then reverse one pace.",
        _F,
        "digDown",
        _TWO,
        _FOOT,
        _B,
    )


def _partition(s):
    n = s.length
    # The wall can run along either shoulder.
    for i in range(1, n):
        for side in (-1, 1):
            s.cells.pop((i, 0, side), None)
    s.lane(0, n - 1, -1, "cobblestone")
    s.lane(n, n, 0, "bricks")
    on_left = [_L, _P]
    on_right = [_R, _P]
    s.add(
        "wall",
        "Run a {n}-block wall of {a} along the left.",
        "Wall the left edge of the path from here with {n} blocks of {a}. Stay at the far end facing the wall you made.",
        *on_left,
        *([_R, _F, *on_left] * (n - 1)),
    )
    s.add(
        "wall",
        "Line the right side with {n} blocks of {a}.",
        "From this cell onward, put {a} to the right for {n} cells. Remain at the end looking right.",
        *on_right,
        *([_L, _F, *on_right] * (n - 1)),
    )
    s.add(
        "wall",
        "Add {a} on both sides here and face forward again.",
        "Set one matching {a} block left and right of this spot. Restore your heading.",
        _L,
        _P,
        _R,
        _R,
        _P,
        _L,
    )
    s.add(
        "wall",
        "Hang a {b} lintel overhead at the far wall.",
        "Go to the brick end of the path and fit a single {b} block overhead from slot two.",
        *([_F] * (n - 1)),
        _TWO,
        _TOP,
    )
    s.add(
        "wall",
        "Block off the cell behind with {a}. Keep facing back.",
        "Turn around in place. Fit {a} directly behind your starting spot and stop.",
        _R,
        _R,
        _P,
    )


def _supplies(s):
    s.items[0][2] = 1 if s.flip else 2
    s.lane(0, 1)
    secondary = [_TWO] if s.flip else []
    s.add(
        "supplies",
        "Plug both gaps with slot one, falling back to slot two if needed. Back up to the start.",
        "Pave here and one ahead with {a}. Switch to {b} for the second only if the first stack runs out. Return by reversing one pace.",
        _FOOT,
        _F,
        *secondary,
        _FOOT,
        _B,
    )
    s.add(
        "supplies",
        "Make a two-block {a} post ahead only if you have enough.",
        "A complete {a} post needs two blocks in slot one. If short, do nothing. Otherwise build ahead from the bottom and finish level with the top.",
        *([] if s.flip else [_P, _U, _P]),
    )
    s.add(
        "supplies",
        "Use all the {a} as paving, starting here.",
        "Lay the entire first stack underfoot, moving forward between tiles. End on the last one.",
        _FOOT,
        *([] if s.flip else [_F, _FOOT]),
    )
    s.add(
        "supplies",
        "Save slot one and bridge both holes with {b}.",
        "Choose the second stack. Cover the gap here and the next one ahead, staying over that one.",
        _TWO,
        _FOOT,
        _F,
        _FOOT,
    )
    s.add(
        "supplies",
        "Use the second stack overhead and return to slot 1.",
        "Fit a {b} ceiling here without spending any {a}. Select the first stack again.",
        _TWO,
        _TOP,
        _ONE,
    )


def groups(seed):
    """Yield 32 layouts per exercise, each with several outcomes from the same start."""
    rng = Random(seed)
    for exercise in (
        _alcove,
        _clearance,
        _sample_wall,
        _span,
        _steps,
        _facade,
        _pavers,
        _border,
        _power,
        _liner,
        _partition,
        _supplies,
    ):
        for variant in range(32):
            site = _Site(rng, variant)
            exercise(site)
            yield site.export()
