"""Generate mining work orders and validate them with the CC action subset."""

from random import Random

from ..world import DIRECTIONS, HEADINGS, World, compact

ORES = ("gold_ore", "diamond_ore", "coal_ore", "iron_ore")
ROCKS = ("stone", "cobblestone", "dirt", "sandstone")


def label(block):
    return block.replace("_", " ")


def drive(n):
    """Cut the row and stop one space short of entering the last cut."""
    return ["dig", "forward"] * (n - 1) + ["dig"]


class Mine:
    def __init__(self, rng):
        self.rng = rng
        self.face = rng.randrange(4)
        self.fuel = rng.randint(23, 86)
        self.items = []
        self.chest = None
        self.cells = {}
        self.jobs = []

    def point(self, d, h, r):
        dx, _, dz = DIRECTIONS[self.face]
        return (d * dx - r * dz, h, d * dz + r * dx)

    def put(self, d, h, r, block):
        p = self.point(d, h, r)
        assert p not in self.cells and p != (0, 0, 0)
        self.cells[p] = block

    def ribs(self, length, gap=2):
        """Rock along the flanks. Leave the working lanes untouched."""
        for side in (-1, 1):
            rock = self.rng.choice(ROCKS)
            for d in range(length + 1):
                height = self.rng.choice((0, 1, 1, 2, 3))
                for h in range(height):
                    material = rock if self.rng.random() < 0.7 else self.rng.choice(ORES)
                    self.put(d, h, side * gap, material)

    def job(self, family, actions, *requests):
        goal = self.rng.choice(requests)
        if self.rng.random() < 0.20 and actions:
            goal = (
                self.rng.choice(
                    (
                        f"Starting out facing {HEADINGS[self.face]}. ",
                        f"Initial heading is {HEADINGS[self.face]}. ",
                    )
                )
                + goal
            )
        self.jobs.append((family, goal, [*actions, "stop"]))

    def finish(self):
        fixture = dict(
            facing=HEADINGS[self.face],
            fuel=self.fuel,
            blocks=[[*p, block] for p, block in sorted(self.cells.items())],
            items=self.items,
            drops=[],
        )
        if self.chest:
            fixture["fuelChest"] = self.chest
        outcomes = set()
        for _, goal, plan in self.jobs:
            world = World(fixture)
            seen = set()
            for action in plan:
                frame = compact(world.observe())
                if frame in seen or not world.step(action):
                    raise ValueError((goal, action, world.errors))
                seen.add(frame)
            outcomes.add(compact(world.state()))
        if (
            len(outcomes) != len(self.jobs)
            or len(outcomes) < 4
            or len({t for _, t, _ in self.jobs}) != len(self.jobs)
            or len({p[0] for _, _, p in self.jobs}) < 2
        ):
            raise ValueError(self.jobs)
        return fixture, self.jobs


def samples(m):
    rng = m.rng
    ore = rng.choice(ORES)
    pieces = [ore, *rng.sample(ROCKS, 2)]
    rng.shuffle(pieces)
    for pos, block in zip([(1, 0, 0), (0, 1, 0), (0, -1, 0)], pieces, strict=True):
        m.put(*pos, block)
    m.put(0, 0, 1, "gold_block")
    m.ribs(2)
    for i, (action, where) in enumerate(
        zip(("dig", "digUp", "digDown"), ("ahead", "above", "below"), strict=True)
    ):
        m.job(
            "sample",
            [action],
            f"Cut out the {label(pieces[i])} directly {where}. Stay put.",
            f"I need one specimen from the block immediately {where} you. Keep your bearing.",
            f"From here, take only the block {where} and keep it on board.",
        )
    m.job(
        "sample-pair",
        ["digDown", "digUp"],
        "Take a floor sample and a ceiling sample from this spot. Keep the wall intact.",
        "Open both ends of the vertical line through you. Remain centered in it.",
    )
    m.job(
        "sample-all",
        ["dig", "digUp", "digDown"],
        "Remove the blocks touching your nose, top and bottom. Hold position.",
        "Three samples needed here. Take the face, roof and floor directly beside you.",
    )
    wanted = rng.choice((ore, rng.choice([x for x in ORES if x != ore])))
    cut = ["dig", "digUp", "digDown"][pieces.index(ore)]
    m.job(
        "assay",
        [cut, "turnRight"] if wanted == ore else [],
        f"Check ahead, above and below for {label(wanted)}. If found, mine it and turn right. Otherwise hold still.",
        f"Only take {label(wanted)} in reach without moving or turning. Face the gold marker on success. Do nothing if absent.",
    )


def drift(m):
    n = m.rng.randint(2, 5)
    seam = m.rng.choice(ORES)
    for d in range(1, n + 1):
        m.put(d, 0, 0, seam)
    m.put(n + 1, 0, 0, "bedrock")
    m.put(0, -1, 0, "chest")
    m.put(0, 1, 0, m.rng.choice(ROCKS))
    m.ribs(n, 1)
    retreat = drive(n) + ["back"] * (n - 1)
    m.job(
        "face",
        ["dig"],
        f"Take the nearest {label(seam)} and stay at the entrance.",
        "Punch one hole straight ahead. No travel, keep the sample.",
    )
    m.job(
        "ore-strip",
        drive(n) + ["forward"],
        f"Mine through all {n} blocks in front. End inside the final opening.",
        f"Hollow out the {label(seam)} row all the way to bedrock. Park against bedrock.",
    )
    m.job(
        "retreat",
        retreat,
        f"Collect the {n} ore blocks along your line of sight, then reverse to the start. Keep the load.",
        "Bore straight to bedrock and bring the entire haul back above the chest without unloading.",
    )
    m.job(
        "ore-unload",
        retreat + ["dropDown"],
        f"Mine the {n} blocks ahead and unload the whole stack into the chest beneath this starting square. Finish here facing forward.",
        f"Send all {label(seam)} from the straight seam to the chest under you. Return along the cut without turning.",
    )
    m.job(
        "sample-unload",
        ["dig", "dropDown"],
        "Test the seam. Mine just its first block and put the result in the chest below.",
        "Drop one sample from the wall ahead into storage underfoot. Stay on station.",
    )
    m.job(
        "roof",
        ["digUp"],
        "Trim the roof above your starting point only.",
        "Leave the seam unworked. Break the block touching your top and hold position.",
    )


def gallery(m):
    n = m.rng.randint(2, 4)
    top, base = m.rng.sample(ORES, 2)
    vein = set(m.rng.sample(range(n), m.rng.randint(1, n - 1)))
    for d in range(n):
        m.put(d, 1, 0, top if d in vein else m.rng.choice(ROCKS))
        m.put(d, -1, 0, base)
    m.put(n, 0, 0, "obsidian")
    m.ribs(n, 1)

    def strip(up, down):
        out = []
        for d in range(n):
            if d:
                out.append("forward")
            if up and (up == "all" or d in vein):
                out.append("digUp")
            if down:
                out.append("digDown")
        return out

    m.job(
        "trench",
        strip(None, True),
        f"Dig a trench under all {n} spaces from here up to the black wall. Hover above the last hole.",
        f"Take the {label(base)} floor all the way to obsidian, beginning right beneath you. Stay at the far end.",
    )
    m.job(
        "roof-strip",
        strip("all", False),
        f"Raise the ceiling by a block over this {n} space aisle including your spot. End facing obsidian.",
        "Clear everything immediately overhead in this corridor. Start here and finish at the wall.",
    )
    m.job(
        "double-strip",
        strip("all", True),
        f"Enlarge all {n} spaces along the corridor by cutting both above and below. Stop at the wall at your current height.",
        "Strip both floor and ceiling along the entire passage, including this square. Stay at the far end.",
    )
    m.job(
        "pick-ore",
        strip("ore", False),
        f"Take only {label(top)} from the ceiling, including any over this square. Keep going until you face the wall.",
        "Scan the roof from here to obsidian. Mine just the ore overhead and leave all ordinary rock. End against the wall.",
    )
    m.job(
        "mixed-strip",
        strip("ore", True),
        "Collect every ore in the floor and roof along this lane, beginning here. Leave other blocks alone. Park at obsidian.",
        f"Pull the entire floor and only {label(top)} overhead. Work straight from here to the wall without changing height.",
    )
    m.job(
        "far-sample",
        ["forward"] * (n - 1) + ["digDown"],
        "Go to the obsidian wall first and mine only the floor directly under your arrival point.",
        f"Fly straight {n - 1} spaces. Cut one block below you there and wait.",
    )


def terrace(m):
    n = m.rng.randint(2, 4)
    cap = m.rng.choice(ORES)
    for d in range(1, n + 1):
        for h in range(d):
            m.put(d, h, 0, cap if h == d - 1 else m.rng.choice(ROCKS))
    m.put(0, -1, 0, m.rng.choice(ROCKS))
    m.ribs(n)
    m.job(
        "rising-cut",
        ["dig", "forward", "up"] * n,
        f"Shave the top off each of the {n} steps. Finish one level above the old summit, looking forward.",
        f"Take the rising diagonal of {label(cap)}. For each cut enter its space and rise one level, including the last.",
    )
    m.job(
        "base-cut",
        drive(n) + ["forward"],
        f"Tunnel horizontally through the bottom of all {n} steps. Stay in the last opening.",
        "Remove the lowest block of every step and park in the hole under the tallest one.",
    )
    m.job(
        "summit",
        ["up"] * (n - 1) + ["forward"] * (n - 1) + ["dig"],
        f"Get above the penultimate step, then mine only the top of the highest step from the side. Stay over step {n - 1}.",
        f"Rise {n - 1} and fly {n - 1} straight. Quarry the single block at nose height there, then stop.",
    )
    m.job(
        "stair-entry",
        ["dig", "forward"],
        "Take the bottom stair and move into its old space. Keep the other steps.",
        f"Chip out the first {label(cap)} at ground level. Park in that gap.",
    )
    m.job(
        "foundation",
        ["digDown"],
        "Take a soil or rock sample from right under the starting point. Spare the staircase.",
        "Break the floor here and stay. The steps are outside the dig area.",
    )


def raise_shaft(m):
    n = m.rng.randint(2, 5)
    vein, side = m.rng.sample(ORES, 2)
    for h in range(1, n + 1):
        m.put(0, h, 0, vein)
    m.put(0, n, 1, side)
    m.put(1, 0, 0, "chest")
    m.put(0, -1, 0, m.rng.choice(ROCKS))
    m.ribs(1)
    ascent = ["digUp", "up"] * n
    m.job(
        "vertical",
        ascent,
        f"Bore straight up {n} levels through the seam. Finish in the topmost cut without turning.",
        f"Extract the overhead stack of {label(vein)}. Rise into the space you free after each cut.",
    )
    m.job(
        "shaft-pocket",
        ascent + ["turnRight", "dig"],
        f"Climb through the {n} ore blocks overhead. At the last opening turn right, mine the side pocket and stay facing it.",
        f"Mine upwards into the top of the column, then turn right and take the {label(side)} from there.",
    )
    m.job(
        "shaft-delivery",
        ["digUp", "up"] * (n - 1) + ["digUp"] + ["down"] * (n - 1) + ["drop"],
        f"Work the whole vertical seam above you. Bring all {n} drops down to your starting spot and unload ahead.",
        f"Empty the column of {label(vein)} into the chest you face now. Be back here facing it at the end.",
    )
    m.job(
        "shaft-test",
        ["digUp", "drop"],
        "Test the shaft by removing its lowest overhead block only. Deliver the sample straight ahead.",
        "Take a single chip from the roof here and feed the chest in front of you without moving.",
    )
    m.job(
        "floor-test",
        ["digDown", "drop"],
        "Sample the floor right here. Unload this one item ahead without touching the roof.",
        "Give the chest a single specimen from under you. Do not move.",
    )


def repairs(m):
    cap, sole = m.rng.sample(("bricks", "spruce_planks", "glass", "sandstone"), 2)
    m.items = [[1, cap, 3], [2, sole, 3]]
    for pos, ore in zip([(1, 0, 0), (0, 1, 0), (0, -1, 0)], m.rng.sample(ORES, 3), strict=True):
        m.put(*pos, ore)
    m.ribs(2)
    m.job(
        "fill-face",
        ["dig", "place"],
        f"Exchange the ore ahead for {label(cap)} from slot one. Stay put.",
        "Mine the face in front, then plug its hole from your current stack. Hold position.",
    )
    m.job(
        "fill-floor",
        ["select2", "digDown", "placeDown"],
        f"Replace the ore under you with {label(sole)}. Leave slot two active.",
        "Harvest the floor here and seal that cut from slot two. Keep it selected.",
    )
    m.job(
        "fill-roof",
        ["digUp", "placeUp"],
        f"Take the roof ore right above you and fit {label(cap)} in its place. Remain here.",
        "Exchange the overhead block for one from the first slot without moving.",
    )
    m.job(
        "seal-pair",
        ["digUp", "placeUp", "select2", "digDown", "placeDown"],
        f"Remove the ores directly above and below. Patch the roof with {label(cap)} and the floor with {label(sole)}. Finish on slot two.",
        "Swap your ceiling for a slot one block and your floor for a slot two block. Stay in place with slot two selected.",
    )
    m.job(
        "seal-all",
        ["dig", "place", "digUp", "placeUp", "digDown", "placeDown"],
        "Extract the three ores ahead, above and below from here. Fill each vacancy with the first building material.",
        f"Substitute {label(cap)} for each ore immediately ahead, overhead and underfoot. No movement or slot changes.",
    )
    m.job(
        "expose",
        ["digUp", "digDown"],
        "Mine just above and below yourself without filling the holes. Keep slot one and your current position.",
        "Expose the shaft by cutting both vertical neighbors. Stay, save all building supplies and retain slot one.",
    )


def detour(m):
    n = m.rng.randint(1, 3)
    d = m.rng.randint(n + 1, n + 2)
    ore = m.rng.choice(ORES)
    m.fuel = n
    m.put(-n, -1, 0, "chest")
    m.chest = [*m.point(-n, -1, 0), "charcoal", 1]
    m.put(d + 1, 0, 0, ore)
    m.put(0, 1, 0, m.rng.choice(ROCKS))
    m.ribs(d, 1)
    charge = ["back"] * n + ["suckDown", "refuel"]
    mine = charge + ["forward"] * (n + d) + ["dig"]
    m.job(
        "refuel-mine",
        mine,
        f"Back up {n} to the fuel chest below. Burn its charcoal, then go straight to the {label(ore)} ahead and mine it. Stop outside the hole.",
        "Get fuel from the buried chest behind you before mining the lone block across the far end of the lane. Wait at the face.",
    )
    m.job(
        "refuel-return",
        mine + ["back"] * d,
        f"Use the fuel chest under the lane behind you. Mine the {label(ore)} on the forward axis and bring it back to the start with the original heading.",
        "Back up for charcoal from below, burn it and cut the ore blocking this lane ahead. Return to this spot without turning. Retain the ore.",
    )
    m.job(
        "refuel-unload",
        mine + ["back"] * (d + n) + ["dropDown"],
        f"Refuel from the chest {n} behind and one below. Extract the block at the forward end and deliver it to that chest. Stay over storage facing your original direction.",
        "Fuel up at the sunken supply chest behind you. Bring the ore from the end of the passage ahead to that same chest, unload and stay above it. Never turn.",
    )
    m.job(
        "refuel",
        charge,
        f"Defer the dig. Reverse {n} spaces to the chest, take the charcoal below and refuel there.",
        "Find the fuel chest behind and below. Burn one charcoal and remain above the chest facing forward.",
    )
    m.job(
        "range-limit",
        [],
        "Without refueling, only attempt the ore at the far end ahead if the current fuel reaches it. Otherwise stay still.",
        f"Do not leave unless you can already travel {d} spaces. If you can, mine the wall ahead at that distance. No refuel.",
    )
    m.job(
        "local-cut",
        ["digUp"],
        "Save every unit of fuel. Just take the ceiling right here.",
        "Leave the fuel chest alone and break the block above without moving.",
    )


def crosscut(m):
    d = m.rng.randint(1, 3)
    m.put(d + 1, 0, 0, "gold_block")
    m.put(0, -1, 0, m.rng.choice(ROCKS))
    m.ribs(d - 1, 1)
    for side, word, ore in zip((-1, 1), ("left", "right"), m.rng.sample(ORES, 2), strict=True):
        n = m.rng.randint(2, 4)
        for k in range(1, n + 1):
            m.put(d, 0, side * k, ore)
        turn = "turn" + word.title()
        approach = ["forward"] * d + [turn]
        m.job(
            "cross-sample",
            approach + ["dig"],
            f"At the gold marker ahead turn {word} and take the nearest ore only. Remain at that junction facing the cut.",
            f"Go forward {d} spaces. Turn {word} and break the block ahead. Hold there.",
        )
        m.job(
            "cross-strip",
            approach + drive(n) + ["forward"],
            f"Go straight to the gold marker and turn {word}. Mine into all {n} ore blocks on that branch. End inside the final cut.",
            f"From the junction before gold, work through the branch made of {label(ore)}. Enter each mined space and stay at the end facing outward.",
        )
    m.job(
        "core-start",
        ["digDown"],
        "Test the rock under your starting point, leaving both branches alone. Stay here.",
        "Before the junction take just the floor beneath you. Hold position.",
    )


def dispatch(m):
    top, low, front = m.rng.sample(ORES, 3)
    side = m.rng.choice((-1, 1))
    direction = "right" if side == 1 else "left"
    handoff = ["turn" + direction.title(), "drop"]
    m.put(0, 1, 0, top)
    m.put(0, -1, 0, low)
    m.put(1, 0, 0, front)
    m.put(0, 0, side, "chest")
    m.ribs(2)
    for action, ore, source in (
        ("digUp", top, "roof"),
        ("digDown", low, "floor"),
        ("dig", front, "front wall"),
    ):
        m.job(
            "dispatch",
            [action] + handoff,
            f"Mine just the {label(ore)} immediately next to you. Turn {direction} and transfer it to storage. Finish facing the chest.",
            f"Ship one sample from the {source} here to the chest on your {direction}. Turn toward it to unload and stay facing it.",
        )
    m.job(
        "split-shipment",
        ["digUp", "digDown", "select2"] + handoff,
        f"Mine the roof first and the floor second from here. Keep the roof sample. Turn {direction} and unload the floor sample. Stay on slot two facing the chest.",
        f"Take {label(top)} from above into slot one and {label(low)} from below into slot two. Deliver only slot two and end facing storage with it selected.",
    )
    m.job(
        "ship-pair",
        ["dig", "digUp"] + handoff + ["select2", "drop"],
        f"Take the front wall and the roof block here. Turn {direction} and send both stacks into the chest. Leave slot two active.",
        "Collect one ore ahead and one overhead, then face the chest to deposit both. End there with slot two selected.",
    )
    m.job(
        "retain",
        ["digDown", "dig"],
        "Keep a sample from the floor in slot one and a sample from ahead in slot two. Stay here facing forward with slot one selected.",
        "Take the floor under you first and the face ahead second. Keep both and do not turn or change slots.",
    )


def bypass(m):
    n = m.rng.randint(1, 3)
    wall = m.rng.choice(("bedrock", "stone", "dirt", "obsidian"))
    for d in range(1, n + 1):
        m.put(d, 0, 0, wall)
    ore = m.rng.choice(ORES)
    m.put(n + 2, 0, 0, ore)
    m.put(n + 2, 1, 0, m.rng.choice(ROCKS))
    m.put(0, -1, 0, m.rng.choice(ROCKS))
    m.ribs(n + 2)
    over = ["up"] + ["forward"] * (n + 1)
    m.job(
        "overfly",
        over + ["down", "dig"],
        f"Go over the {label(wall)} barrier without damaging it. Land in the gap beyond, mine the lower block ahead and stay in the gap.",
        f"Rise once, fly forward {n + 1}, then descend and extract the ore ahead. Hold there.",
    )
    m.job(
        "overhang",
        over + ["dig"],
        f"Fly up one and forward {n + 1}. Take only the rock above the ore ahead and stay aloft.",
        f"Clear the cap over the {label(ore)} beyond the barrier by mining straight ahead from one level up. Remain above the gap.",
    )
    for side, turn, undo in (("left", "turnLeft", "turnRight"), ("right", "turnRight", "turnLeft")):
        around = [turn, "forward", undo] + ["forward"] * (n + 1) + [undo, "forward", turn, "dig", turn]
        m.job(
            "sidestep",
            around,
            f"Skirt the barrier on the {side}, keeping level. Rejoin the centerline in the gap and remove the {label(ore)} straight ahead. Finish by turning {side}.",
            f"Detour one lane {side} of the obstruction at ground level. Return to the original line just past it, face forward and mine the ore without entering. Turn {side} to finish.",
        )
    m.job(
        "safe-cut",
        drive(n) + ["forward"] if wall in ("stone", "dirt") else [],
        "If the barrier directly ahead is stone or dirt, tunnel through its full length and stay in the last cut. Otherwise do nothing.",
        f"Only for soft rock or dirt, bore into all {n} barrier spaces ahead. Leave bedrock and obsidian untouched and stay still if either blocks you.",
    )
    m.job(
        "local-floor",
        ["digDown"],
        "Do not cross the obstruction. Collect the ground under your current position only.",
        "Stay at the near side and dig below you once.",
    )


def pocket_fuel(m):
    slot = m.rng.randint(1, 2)
    fuel = m.rng.choice(("coal", "charcoal"))
    m.items = [[1, fuel, 1]] if slot == 1 else [[1, "bricks", 1], [2, fuel, 1]]
    m.fuel = 0
    n = m.rng.randint(1, 4)
    m.put(0, -1, 0, "chest")
    m.put(n + 1, 0, 0, m.rng.choice(ORES))
    m.put(0, 1, 0, m.rng.choice(ROCKS))
    m.ribs(n, 1)
    charge = (["select2"] if slot == 2 else []) + ["refuel"]
    mine = charge + ["forward"] * n + ["dig"]
    m.job(
        "pocket-fuel",
        charge,
        f"Refuel once from slot {slot} and leave it selected. No digging or travel.",
        f"Burn your {fuel} and wait at the start with its slot selected.",
    )
    m.job(
        "pocket-mine",
        mine,
        f"Burn the {fuel}, then approach and mine the block across the passage ahead. Stay outside the cut with the fuel slot active.",
        f"Refuel from slot {slot}, fly straight {n} and dig forward. End there on that slot.",
    )
    m.job(
        "pocket-ship",
        mine + ["back"] * n + ["dropDown"],
        f"Burn your {fuel}. Work the ore at the end of this lane and deliver it to the chest below the start. Return without turning and leave the fuel slot selected.",
        f"Use slot {slot} for fuel and then cargo. Extract the single block {n + 1} ahead, reverse to the start and unload beneath you. Keep the same slot.",
    )
    m.job(
        "no-reserve",
        [],
        "Only travel to the ore if the tank is already above zero. Save all inventory and stay put on an empty tank.",
        "Mine ahead only if you already have movement fuel. Otherwise halt immediately without changing slots.",
    )
    m.job(
        "roof",
        ["digUp"],
        "Ignore the empty tank. Harvest just the block directly overhead. Remain here on slot one.",
        "Save the carried fuel and take a roof sample here. No other actions.",
    )


def groups(seed):
    """Yield 352 independent starts, each paired with five or six requests."""
    rng = Random(seed)
    for _ in range(32):
        for build in (
            samples,
            drift,
            gallery,
            terrace,
            raise_shaft,
            repairs,
            detour,
            crosscut,
            dispatch,
            bypass,
            pocket_fuel,
        ):
            m = Mine(rng)
            build(m)
            yield m.finish()
