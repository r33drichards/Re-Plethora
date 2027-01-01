"""Seeded farm and woodland lessons, with several independent requests per start."""

from random import Random

from ..world import DIRECTIONS, HEADINGS, World, compact


# Action strings are private authoring shorthand. Only ordinary turtle commands
# are emitted. All coordinates passed to Plot are forward, right, height.
ACTIONS = {
    "F": "forward", "B": "back", "U": "up", "D": "down", "L": "turnLeft", "R": "turnRight",
    "x": "dig", "^": "digUp", "v": "digDown", "p": "place", "q": "placeDown",
    "d": "dropDown", "1": "select1", "2": "select2",
}
WOOD = ("oak", "birch", "mangrove", "spruce")


class Plot:
    def __init__(self, rng, family):
        self.rng, self.family = rng, family
        self.heading = rng.randrange(4)
        self.side = rng.choice((-1, 1))
        self.name, self.other = ("left", "right") if self.side < 0 else ("right", "left")
        self.turn, self.undo = ("L", "R") if self.side < 0 else ("R", "L")
        self.cells, self.items, self.choices = {}, [], []
        self.block(0, 0, -1, "chest")

    def block(self, f, r, y, name):
        front, right = DIRECTIONS[self.heading], DIRECTIONS[(self.heading + 1) % 4]
        pos = (f * front[0] + r * right[0], y, f * front[2] + r * right[2])
        if pos in self.cells or pos == (0, 0, 0):
            raise ValueError((pos, name))
        self.cells[pos] = name

    def bed(self, f, r, crop=None, age=7, level=0):
        for y in range(level - 1):
            self.block(f, r, y, "dirt")
        self.block(f, r, level - 1, "farmland[moisture=7]")
        if crop:
            self.block(f, r, level, f"{crop}[age={age}]")

    def tree(self, f, r, wood, height):
        for y in range(height):
            self.block(f, r, y, wood + "_log")
        self.leaf(f, r, height, wood)

    def leaf(self, f, r, y, wood):
        self.block(f, r, y, wood + "_leaves[persistent=true]")

    def stock(self, *stacks):
        self.items = [[n, kind, count] for n, (kind, count) in enumerate(stacks, 1)]

    def ask(self, moves, *variants, **values):
        text = self.rng.choice(variants).format(side=self.name, other=self.other, **values)
        self.choices.append((self.family, text, [ACTIONS[a] for a in moves] + ["stop"]))

    def checked(self):
        fixture = dict(facing=HEADINGS[self.heading], fuel=self.rng.randint(32, 85), items=self.items,
                       blocks=[[*p, v] for p, v in self.cells.items()], drops=[])
        states, first, prompts = set(), set(), set()
        for _, prompt, plan in self.choices:
            world = World(fixture)
            for action in plan:
                if not world.step(action):
                    raise ValueError((prompt, plan, world.errors))
            states.add(compact(world.state()))
            first.add(plan[0])
            prompts.add(prompt)
        if len(states) != len(self.choices) or len(prompts) != len(states) or len(first) < 2:
            raise ValueError(self.choices)
        return fixture, self.choices


def planting(p):
    """Bare soil on two bearings, protected growing plants on the others."""
    rng, s, t, u = p.rng, p.side, p.turn, p.undo
    p.stock(("wheat_seeds", rng.randint(2, 6)), ("carrot", rng.randint(2, 6)))
    p.bed(1, 0)
    p.bed(0, s)
    p.bed(0, -s, rng.choice(("wheat", "carrots")), rng.randint(1, 6))
    if rng.randrange(2):
        p.bed(-1, 0, "carrots", rng.randint(1, 6))
    else:
        p.block(-1, 0, 0, "barrel")
    p.block(1, s, 0, rng.choice(("bricks", "barrel", "oak_planks")))
    p.ask("p", "Start wheat on the bare patch under your nose. Leave the other bed for later.",
          "One wheat seed goes straight ahead. Keep your position and heading.")
    p.ask("2p", "Plant a carrot ahead of you and keep the carrots selected. No turning.",
          "Use the second stack to start a carrot crop directly in front. Stay on that stack here.")
    p.ask(t+"p"+u+"2p", "Give me wheat on the {side} and carrots in front. Finish as you started except for slot two.",
          "Split the beds between crops. Sow grain to your {side}, then plant straight ahead from slot two and leave it active.")
    p.ask("p"+t+"p", "Turn both empty plots into wheat fields. End here watching the {side} one.",
          "Use two seeds, one ahead and one on your {side}. Look {side} when you're through.")
    p.ask("2"+t+"pd"+u, "Plant only on your {side}. Use a carrot and put the spare carrots below. Face forward with slot two active.",
          "Carrots go on the {side} bed only. Store the rest of slot two downstairs and return to your first heading, slot two selected.")
    p.ask("d2d", "Cancel planting. Send both stacks into the chest below without changing pose. End on slot two.",
          "Stow all the seeds and carrots underfoot. Don't work the land. Stay put with the second slot active.")


def ripeness(p):
    """The protected bed and the ready bed swap places across examples."""
    rng, crop, s, t, u = p.rng, p.family, p.side, p.turn, p.undo
    mature = rng.randrange(2)
    young = rng.randint(0, 6)
    p.bed(1, 0, crop, 7 if mature else young)
    p.bed(0, s, crop, young if mature else 7)
    p.bed(0, -s)
    p.stock(("wheat_seeds" if crop == "wheat" else "carrot", rng.randint(2, 4)))
    if rng.randrange(2):
        p.tree(1, -s, rng.choice(WOOD), rng.randint(1, 3))
    aim, reset = ("", "") if mature else (t, u)
    p.ask(aim+"x"+reset, "Only the ripe {crop} is ready. Gather it from here and face forward again.",
          "Harvest whichever {crop} has reached age seven. Don't reseed. Restore the starting view.", crop=crop)
    p.ask(aim+"xp"+reset, "Renew the mature {crop} in place. Replant as soon as you pick it and face ahead again.",
          "Bring in the full-grown {crop} and start the next crop there. Return to your original heading.", crop=crop)
    p.ask(u+"p", "Plant {crop} on the vacant soil to your {other}. Remain looking at it.",
          "No harvesting. Turn {other} and start {crop} in the unoccupied bed. Hold that direction.", crop=crop)
    p.ask(aim+"xp"+reset+u+"p"+t, "Get {crop} growing everywhere. Pick and replace the mature crop and sow the unused bed. Finish facing forward.",
          "Take ripe {crop}, replant, and fill the spare plot too. Keep the young plants intact and resume your old heading.", crop=crop)
    if mature:
        p.ask(t, "Just turn toward the young {crop} on your {side}. Do no field work.", crop=crop)
    else:
        p.ask("", "Check only what's straight ahead. If the {crop} is ripe, take it without replanting. Otherwise do nothing.",
              "Stay facing this way. Harvest the front {crop} only at age seven. Leave younger crops alone.", crop=crop)
    p.ask(aim+"x"+reset+u+"p"+t, "Clear the ripe {crop}, then plant the empty {other} bed instead. Face ahead when done.",
          "Move production to your {other}. Take the mature {crop}, leave its bed bare and seed the unused soil. Restore your heading.", crop=crop)


def grain_row(p):
    rng, s = p.rng, p.side
    length = rng.randint(3, 5)
    p.stock(("wheat_seeds", length + rng.randrange(4)))
    mature = {1, length}
    for i in range(1, length + 1):
        if 1 < i < length and rng.randrange(3) == 0:
            mature.add(i)
        p.bed(i, 0, "wheat", 7 if i in mature else rng.randint(0, 6))
    p.block(rng.randint(1, length), s, 0, "barrel")
    p.bed(rng.randint(1, length), -s, "carrots", rng.randint(1, 7))
    sweep = lambda cut: "U" + "".join("F" + (cut if i in mature else "") for i in range(1, length + 1))
    home = "B" * length + "D"
    p.ask("x", "Take one wheat sample from the nearest stalk. Stay on the chest and don't replant.",
          "Reap the first wheat plant only. Hold your starting pose and leave its plot empty.")
    p.ask("xp", "Start a fresh wheat crop in the first bed after harvesting that bed alone. Stay here.",
          "Cut and reseed just the grain at arm's reach without leaving your station.")
    p.ask(sweep("v"), "Fly the {n}-plant wheat row. Cut ripe wheat only and hover above the far end.",
          "Reap mature grain along the line ahead, skipping green shoots. Hold over plant {n}, facing along the row.", n=length)
    p.ask(sweep("vq")+home, "Bring in every ripe head of wheat and reseed those plots. Fly back to this chest in your original pose.",
          "Do a round trip over the grain. Replant each mature wheat patch you harvest. Bypass young shoots and return home.")
    p.ask("U"+"F"*length+"v"+home, "Only reap the last wheat plant, {n} blocks out. Leave it unplanted and return to the chest facing forward.",
          "Sample the far tip of this {n}-bed wheat row. Don't sow or disturb any closer plants. Come back as you started.", n=length)
    p.ask(sweep("vq"), "Replant every ripe wheat plot after cutting. Stay over the final bed looking down the row.",
          "Make one pass overhead to harvest and reseed mature wheat. Stop one level above the far end, heading unchanged.")


def carrot_walk(p):
    """An aisle with independent growth patterns on either bank."""
    rng, s, t, u = p.rng, p.side, p.turn, p.undo
    length = rng.randint(2, 4)
    visits = renew = ""
    for i in range(1, length + 1):
        visits += "F"
        renew += "F"
        for sign, face, back in ((s, t, u), (-s, u, t)):
            ripe = i == 1 or (sign == s and i == length) or rng.randrange(2)
            p.bed(i, sign, "carrots", 7 if ripe else rng.randint(0, 6))
            if ripe:
                visits += face+"x"+back
                if sign == s:
                    renew += face+"xp"+back
    p.block(length+1, 0, 0, rng.choice(("bricks", "barrel", "oak_planks")))
    p.ask("F"+t+"x", "One step into the aisle, take the carrots on the {side}. Stay facing that bed.",
          "Sample the first {side} plot only. Pull its carrots and remain beside it, looking {side}.")
    p.ask("2F"+u+"xp"+t+"B", "Harvest and renew the first {other} carrot bed. Back out to the chest facing into the lane with the extra carrots selected in slot two.",
          "Use slot two to pick and replant just the nearest carrots on your {other}. Resume the starting pose with that slot active.")
    p.ask("FLxRRxL", "Clear the first pair of carrot beds across from one another. Wait between them facing onward.",
          "Step between the near plots, pull both crops and look down the path. Don't replant.")
    p.ask(visits, "Work both sides of the lane for ripe carrots. Keep them all and stop facing the barrier at the end.",
          "Gather mature carrots from both rows, skipping young roots. Finish in the aisle next to its end wall, looking at it.")
    p.ask(renew, "Lift and replace ripe carrots along the {side} bank only. Finish looking squarely at the far barrier.",
          "Tend the {side} row, picking and replanting as each ready bed comes alongside. End one block before the wall facing it.")
    p.ask(visits+"B"*length+"d", "Gather all the mature carrots on both banks and return to unload them beneath your start. Face down the aisle again.",
          "Walk to the far wall harvesting ripe carrots on both sides. Backtrack and put the entire haul below you at home, still facing forward.")


def terrace(p):
    """Raised plots force a choice of working height and crop type."""
    rng, t, u, s = p.rng, p.turn, p.undo, p.side
    level = rng.choice((1, 2, 3))
    p.stock(("wheat_seeds", rng.randint(2, 5)), ("carrot", rng.randint(2, 5)))
    p.bed(1, 0, level=level)
    p.bed(0, s, level=0)
    p.bed(0, -s, rng.choice(("wheat", "carrots")), rng.randint(0, 6), rng.randint(0, 2))
    p.block(1, -s, 0, rng.choice(("dirt", "barrel")))
    rise, sink = "U"*level, "D"*level
    p.ask(rise+"p", "Plant wheat on the high shelf {n} levels up ahead. Hold at planting height facing the wheat.",
          "Rise {n} to the raised bed and sow one wheat seed straight ahead. Remain there.", n=level)
    p.ask("2"+rise+"p"+sink, "Put a carrot on the elevated plot in front. Come down to the chest with slot two active.",
          "Use slot two to plant the upper terrace ahead. Return to this pose without switching back.")
    p.ask(t+"p"+u+rise+"2p", "Sow wheat to your {side} below and a carrot on the high front bed. Stay by the upper plot facing forward with slot two selected.",
          "The lower {side} plot gets a seed. Above that level plant a carrot straight ahead. Remain at its height facing ahead on slot two.")
    p.ask("2"+t+"p"+u+"1"+rise+"p"+sink, "Carrots belong on the low {side} plot, wheat on the front terrace. Come home facing ahead on slot one.",
          "Use both seed stocks. A carrot goes to your {side} at this level and wheat goes in front up high. Restore your starting pose and slot.")
    p.ask(t+"p", "Use just the bare bed on your {side}. Sow wheat and keep facing that way.",
          "Leave the upper terrace empty. Plant a seed at this level on your {side}. Watch the new wheat.")
    p.ask("2"+t+"p"+u+rise+"p"+sink, "Grow carrots on both empty levels. Return to the same view and height with a carrot selected.",
          "Plant two carrots, one beside you on the {side} and one high in front. Finish at home facing forward on slot two.")


def crown(p):
    rng, t, u, s = p.rng, p.turn, p.undo, p.side
    wood, h = rng.choice(WOOD), rng.randint(2, 5)
    p.tree(1, 0, wood, h)
    p.block(1, s, h-1, wood+"_log")
    p.leaf(1, s, h, wood)
    p.leaf(1, -s, h-1, wood)
    if rng.randrange(2):
        p.leaf(2, 0, h, wood)
    rise, sink = "U"*(h-1), "D"*(h-1)
    trunk = "x"+"Ux"*(h-1)
    p.ask("x", "Take one {w} log from the foot of the tree. Stay at the chest.",
          "Cut the lowest {w} block ahead and leave the entire upper tree. Don't move.", w=wood)
    p.ask(rise+"x", "Remove the highest log in the main {w} stem only. Hover opposite the cut facing forward.",
          "Go up beside the trunk to cut its top log. Keep the {w} limb and hold there.", w=wood)
    p.ask(trunk, "Collect the {n} vertical {w} logs directly ahead. Leave the side branch. Wait opposite the highest cut.",
          "Take the center column of {w} right up to the leaves. Keep facing ahead beside the top gap.", w=wood, n=h)
    p.ask(trunk+sink+"d", "Bring the entire upright {w} trunk back to the chest. Spare the limb and unload below from the starting pose.",
          "Clear the central stack of {w}, then come straight down to bank the logs underfoot. Keep your heading.", w=wood)
    p.ask(t+"F"+u+rise+"x", "Prune the single {side} branch of this {w} without cutting the stem. Stay opposite the cut facing forward.",
          "Shift one {side} and climb to the {w} limb. Cut only that log ahead and stay put there.", w=wood)
    p.ask(trunk+"F"+t+"x"+u+"B"+sink+"d", "Collect the {w} stem and its {side} arm. Leave foliage alone. Return to your first pose and deposit all wood below.",
          "Strip this tree of every {w} log, including the branch. Deliver everything into the chest at home and face ahead.", w=wood)


def avenue(p):
    rng, t, u, s = p.rng, p.turn, p.undo, p.side
    wood, other = rng.sample(WOOD, 2)
    a, b = rng.randint(2, 4), rng.randint(1, 4)
    p.tree(1, s, wood, a)
    p.tree(1, -s, other, b)
    p.block(1, 0, 1, wood+"_log")
    p.tree(2, s, wood, rng.randint(1, 3))
    if rng.randrange(2):
        p.leaf(2, 0, 2, wood)
    p.ask("F^", "Step into the grove. Cut the low {w} limb overhead and remain under it facing straight on.",
          "Gain headroom one pace ahead by removing the overhanging {w} log. Stay at that spot looking ahead.", w=wood)
    p.ask("F^Bd", "Send the single overhead branch one step ahead to storage under your launch point. End in your launch pose.",
          "Fetch just the low hanging log between the trunks. Back home, place the haul in the chest beneath you without turning.")
    p.ask("F"+t+"x"+u, "Notch the nearest {w} stem on your {side} at ground level. Stay in the lane one step in, facing onward.",
          "Enter the gap and take just the bottom {w} log to your {side}. Look along the lane again from there.", w=wood)
    p.ask("2F"+u+"x", "Cut the base of the {w} on your {other} into slot two. Wait facing that trunk between the trees with the log selected.",
          "Select slot two. Walk into the gap, face {other} and remove only the lowest {w} log. Hold there on slot two.", w=other)
    p.ask("F"+t+"x"+u+"F"+t+"x"+u+"BBd", "Take the feet of both {w} trees along your {side}. Return facing ahead to deposit both logs below.",
          "Make two low cuts on the {side} side of the path. Unload the {w} at the chest back home in the original pose.", w=wood)
    p.ask("F^"+t+"x"+"Ux"*(a-1), "Remove the overhead limb in the gap and the entire near {w} trunk to your {side}. Stay facing {side} alongside the highest cut.",
          "Clear the low branch above the path, then fell the first {w} on your {side}. End in the lane looking at the top trunk gap.", w=wood)


def windfall(p):
    rng, t, u, s = p.rng, p.turn, p.undo, p.side
    wood, length = rng.choice(WOOD), rng.randint(2, 5)
    joint = rng.randint(1, length)
    for i in range(1, length+1):
        p.block(i, 0, 0, wood+"_log")
    p.block(joint, s, 0, wood+"_log")
    p.leaf(joint, 2*s, 0, wood)
    p.leaf(length+1, 0, 0, wood)
    p.block(rng.randint(1, length), -s, 0, rng.choice(("barrel", "dirt", "stone")))
    run = "xF"*length
    home = "B"*length
    whole = "xF"*joint+t+"x"+u+"xF"*(length-joint)
    p.ask("xd", "Store only the closest fallen {w} log in the chest beneath you. Don't travel.",
          "From here cut one {w} section and put it straight into storage underfoot. Stay facing ahead.", w=wood)
    p.ask(run, "Clear the {n} fallen {w} sections straight ahead and occupy the last gap facing the leaves. Preserve the side piece.",
          "Follow the downed {w} to its leafy tip. Collect the center line only and finish against the leaves.", w=wood, n=length)
    p.ask(whole+home+"d", "Salvage the whole fallen {w}, side piece included. Get all the timber back into the chest underneath and face along the old trunk.",
          "Recover every {w} block from this windfall. Leave the leaves, return to your launch pose and unload below.", w=wood)
    p.ask("U"+"F"*length+"v", "Take just the furthest center log of the fallen {w} from above. Hover there facing onward.",
          "Fly above the {w} trunk and cut only its tip {n} spaces ahead. Wait over that opening looking forward.", w=wood, n=length)
    p.ask("U"+"F"*joint+t+"Fv", "Lift out just the {side} spur {n} spaces along the log. Hover above the cut facing {side}.",
          "Leave the straight trunk where it is. Fly to its {side} branch, {n} ahead and one {side}. Collect it from above and stay facing {side}.", n=joint)
    p.ask(run+home+"d", "Salvage only the long straight run of {w}. Bring those logs home and unload below in your original pose.",
          "Bank all {n} center logs below the launch point. Leave the {side} branch intact and resume your initial view.", w=wood, n=length)


def orchard(p):
    rng, t, u, s = p.rng, p.turn, p.undo, p.side
    wood, h = rng.choice(WOOD), rng.randint(2, 4)
    p.tree(0, s, wood, h)
    p.bed(1, 0, "carrots")
    p.bed(1, -s, "wheat", rng.randint(0, 6))
    age = rng.choice((rng.randint(0, 6), 7))
    p.bed(0, -s, "carrots", age)
    p.leaf(-1, s, h-1, wood)
    if rng.randrange(2):
        p.leaf(1, s, h, wood)
    logs = t+"x"+"Ux"*(h-1)+"D"*(h-1)+u
    p.ask("xpd", "Replant the carrots straight ahead after picking them. Send all spare carrots below from here.",
          "Harvest only the ripe bed in front, renew it and store the surplus carrots underfoot. Keep this pose.")
    p.ask(logs+"d", "Harvest the {w} on your {side} and send all its logs below at home. Finish facing the carrots.",
          "Leave all crops alone. Clear the {side} tree of timber and bank it in the chest. Restore your initial heading and height.", w=wood)
    p.ask("xp"+logs+"2d1", "Pick and replant the carrots in front, then harvest the entire {w}. Store only wood below. Return home facing the crop on slot one.",
          "Gather carrots ahead and replant. Collect the {side} trunk for storage below. Keep the extra carrots selected at your starting pose.", w=wood)
    p.ask(logs+"x", "Collect the {side} trunk first, then take the front carrots. Keep both aboard, logs selected. Finish here facing ahead.",
          "Clear the {w} and the bed straight ahead. No planting or unloading. Keep timber in slot one and active at home facing forward.", w=wood)
    p.ask(t+"x", "Face the {w} to your {side}. Take a single log at this height and stay looking at the cut.",
          "Take one sample from the bottom of the {side} tree. Keep that bearing and don't work the beds.", w=wood)
    p.ask(u+"x"+t if age == 7 else "", "Only pick carrots on your {other} if they're mature. Restore your heading. Otherwise stay idle.",
          "Check the {other} carrot bed. At age seven harvest it and face forward again. At any younger age do nothing.")


def understory(p):
    """Recover wood or stabilize a passage without breaking its leafy cover."""
    rng, t, u, s = p.rng, p.turn, p.undo, p.side
    wood = rng.choice(WOOD)
    height = rng.randint(2, 4)
    p.stock(("oak_planks", height+rng.randrange(3)))
    p.tree(1, 0, wood, height)
    p.tree(1, s, wood, rng.randint(1, height))
    p.leaf(1, -s, height, wood)
    p.leaf(0, 0, height, wood)
    if rng.randrange(2):
        p.block(0, -s, 0, "barrel")
    climb = "U"*(height-1)
    replace = "xp"+"Uxp"*(height-1)
    p.ask("xp", "Replace only the bottom {w} log in front with an oak plank. Stay over the chest.",
          "Reinforce the nearest trunk at ground level using a board in place of one log. Keep your pose.", w=wood)
    p.ask(climb+"xp", "Swap the highest log ahead for a board without cutting lower wood. Hover beside your repair facing forward.",
          "Rise beneath the canopy to repair only the top {w} block ahead. Put oak planks there and stay beside them.", w=wood)
    p.ask(replace, "Convert the full {n}-high trunk straight ahead into a post of oak planks. Hold beside its top facing onward.",
          "Rebuild just the nearer vertical {w} stack with boards up to the leaves. End facing the upper board.", n=height, w=wood)
    p.ask(replace+"D"*(height-1)+"2d1", "Replace all {n} logs ahead with oak planks and deposit the reclaimed timber below at home. Face forward and select slot one.",
          "Refit the straight {w} post with boards from bottom to top. Bank the recovered logs downstairs and return to your original pose and slot.", n=height, w=wood)
    p.ask(t+"F"+u+"xp", "Shift one {side} and replace only the base of the second tree with a plank. Stay there facing forward.",
          "Repair the lowest log diagonally ahead on your {side}. Use an oak board and wait one step {side} of home facing the repair.")
    p.ask("xUx", "Make a two-block opening in the nearest {w} by removing its lowest two logs. Keep your planks and wait one level higher facing ahead.",
          "Open a doorway beneath the canopy in front. Take two logs starting at ground level. Don't rebuild. End beside the upper gap.", w=wood)


def groups(seed):
    """Generate 36 independently sampled starts for each recipe."""
    rng = Random(seed)
    recipes = [
        ("plant", planting), ("wheat", ripeness), ("carrots", ripeness), ("wheat", grain_row),
        ("carrots", carrot_walk), ("plant", terrace), ("forestry", crown), ("forestry", avenue),
        ("forestry", windfall), ("carrots", orchard), ("forestry", understory),
    ]
    for _ in range(36):
        for family, make in recipes:
            plot = Plot(rng, family)
            make(plot)
            yield plot.checked()
