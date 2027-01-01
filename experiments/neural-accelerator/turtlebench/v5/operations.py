"""New depot, inspection, route and dispatch examples. All coordinates start in the turtle frame."""

from random import Random

from ..beacon.train import Practice, demonstrate
from ..world import DIRECTIONS, HEADINGS, World


def groups(seed):
    r = Random(seed)
    pick = r.choice
    F, L, R, B = (1, 0, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0)
    D, U = (0, -1, 0), (0, 1, 0)
    cargo = ["diamond", "clay_ball", "iron_ingot", "quartz", "redstone", "sand", "apple"]
    fuel_types = ["coal", "charcoal"]
    directions = [("left", "turnLeft"), ("right", "turnRight")]
    subject = ["station", "loading bay", "dock", "work cell", "depot", "dispatch point"]
    codes = dict(F="forward", B="back", L="turnLeft", R="turnRight", U="up", D="down",
                 P="place", H="placeDown", X="dig", Z="digUp", S="suck", T="suckDown",
                 J="drop", K="dropDown", C="refuel")
    codes.update({"1": "select1", "2": "select2"})

    for i in range(720):
        facing = pick(HEADINGS)
        k = HEADINGS.index(facing)
        front, right = DIRECTIONS[k], DIRECTIONS[(k + 1) % 4]

        def absolute(p):
            a, y, b = p
            return [front[0]*a + right[0]*b, y, front[2]*a + right[2]*b]

        blocks, drops, items, choices = {}, [], [], []
        depot = None
        fuel = pick([0, 1, 2, 4, 19, 40, 70, 98, 212])
        a, b = r.sample(cargo, 2)
        stock = pick(fuel_types)
        here = pick(subject)

        def ask(kind, goal, seq=""):
            choices.append((kind, goal, [codes[c] for c in seq] + ["stop"]))

        def fixture():
            f = dict(facing=facing, fuel=fuel, items=items, drops=drops,
                     blocks=[absolute(p) + [v] for p,v in blocks.items()])
            if depot:
                f["fuelChest"] = depot
            return f

        # Equipment stands, access rails and a few sunken utilities vary independently
        # of the instructions. Keep them outside the travel lanes.
        for j in range(r.randint(3, 7)):
            p = (r.randint(-2, 4), pick([-1, 0, 1, 2]), pick([-3, -2, 2, 3]))
            blocks[p] = pick(["bricks", "iron_block", "glass", "stone"])
        for j in (1, -1):
            if r.random() < .65:
                blocks[(pick([-1, 0, 1]), -1, j)] = pick(["bricks", "iron_block", "stone"])
        kind = i % 10

        if kind == 0:
            blocks[F] = blocks[D] = "chest"
            items = [[1, a, r.randint(1, 8)], [2, stock, 2]]
            label = a.replace("_", " ")
            ask("ship", f"Unload the {label} into the container facing you. Keep the fuel and current slot.", "J")
            ask("ship", f"At the {here}, send slot two down the chute. Remain on that slot.", "2K")
            ask("ship", f"Sort by material at the {here}. Put {stock} ahead and everything else below. Finish on slot one.", "2J1K")
            ask("ship", f"Slot one goes forward and the spare stack goes beneath you. Leave slot two selected at the {here}.", "J2K")
            ask("use-fuel", f"Burn one {stock} here using the other slot and keep that slot active.", "2C")
            ask("use-fuel", f"Try to refuel once only if the currently selected {label} is fuel. Otherwise leave everything as it is.")
            ask("inspect", f"Prepare the {stock} for inspection at this {here}. Select it without using or moving anything.", "2")

        elif kind == 1:
            stocked = (i // 10) % 3
            items = [[1, stock if stocked == 1 else a, 1], [2, stock if stocked == 2 else b, 1]]
            blocks[D] = "chest"
            blocked = r.random() < .4
            if blocked:
                blocks[F] = "obsidian"
            attempt = "C" if stocked == 1 else "2C" if stocked else ""
            ask("fuel-check", f"At this {here}, consume one coal or charcoal from either slot. Keep the used slot selected. If none, wait.", attempt)
            ask("fuel-check", f"Use one piece of fuel from the selected stack only if it burns. Do nothing else at the {here}.", "C" if stocked == 1 else "")
            ask("safe-move", f"Leave the {here} one step forward if you have fuel and the way is clear. Don't modify the cargo.", "F" if fuel and not blocked else "")
            ask("travel", f"To leave this {here}, move one step forward. Burn fuel from either slot only if needed. If blocked or impossible, wait.",
                "" if blocked else "F" if fuel else attempt+"F" if stocked else "")
            ask("ship", f"Hand the complete first stack down to the {here} below.", "K")
            ask("turn", f"Rotate right once at this {here} and wait without leaving the pad.", "R")
            ask("inspect", f"Switch to the second slot and wait at the {here}. No consumption.", "2")

        elif kind == 2:
            blocks[D] = "chest"
            depot = absolute(D) + [stock, 2]
            items = [[1, a, 1]]
            blocks[F] = "chest"
            ask("supply", f"Get the {stock} from underneath into slot two for later. Stay on slot two.", "2T")
            ask("supply", f"Take both fuel pieces from under the {here}. Burn one in slot two then return to slot one.", "2TC1")
            ask("transfer", f"Move the entire fuel supply from the chest below the {here} to the one in front via slot two. Leave slot two active.", "2TJ")
            ask("ship", f"Deposit the original payload into the chest ahead at this {here}. End there without picking anything up.", "J")
            ask("supply", f"Load two pieces of {stock} from below into slot two and burn both before lifting one block. Stay on slot two.", "2TCCU")
            ask("inspect", f"Only select your empty second slot at the {here}. Do not transfer supplies.", "2")

        elif kind == 3:
            blocks[D] = "air"
            blocks[L] = "chest"
            side = (i//10)%3
            if side != 0:
                drops.append(absolute(F)+[a, r.randint(1, 4)])
            if side != 1:
                drops.append(absolute(D)+[b, r.randint(1, 4)])
            ask("intake", f"Pick up the loose stack directly in front of this {here}, if present. No other work.", "S" if side else "")
            ask("intake", f"Collect the items under you at this {here}, if there are any. Don't travel.", "T" if side!=1 else "")
            one = "S" if side else "T"
            place = "ahead" if side else "underneath"
            ask("intake", f"Reserve the second slot for the pickup {place}. Collect that stack only and leave it selected.", "2"+one)
            ask("intake", f"At this {here}, take the stack {place} and unload it to your left. Turn back afterward.", one+"LJR")
            ask("turn", f"Point at the left-hand chest of the {here} without doing anything to its contents.", "L")
            if side==2:
                ask("intake", f"At the {here}, pull in both item piles, front into one, lower into two. End on two.", "S2T")

        elif kind == 4:
            fuel = pick([1, 2, 3, 30, 64, 80])
            length = pick([2, 3, 4])
            blocks[(length, 0, 0)] = "gold_block"
            blocks[L] = "obsidian"
            blocks[D] = pick(["stone","iron_block"])
            items = [[1, stock, 1]]
            ask("approach", f"Park just short of the gold marker {length} squares forward from the {here}. Burn one piece first only if needed.", ("C" if fuel < length-1 else "")+"F"*(length-1))
            ask("travel", f"Reverse one block away from the {here} with the same heading. Preserve your {stock}.", "B")
            ask("travel", f"Move one cell closer to the marker from this {here}, then wait.", "F")
            ask("turn", f"Inspect the obsidian to the left of this {here} by turning in place. Leave all blocks alone.", "L")
            ask("use-fuel", f"Use the selected {stock} to top up your range here and stay in place.", "C")
            ask("travel", f"Rise one block over this {here}. Keep your inventory and heading.", "U")

        elif kind == 5:
            fuel = pick([2,3,15,90])
            blocks[D] = "chest"
            blocks[F] = "bedrock"
            side, _ = pick(directions)
            s = -1 if side=="left" else 1
            t, u = ("L", "R") if s==-1 else ("R", "L")
            blocks[(0,0,s)] = "gold_block"
            items = [[1, a, 2]]
            ask("bypass", f"Fly over the barrier in front of the {here} and hover above it, still facing forward.", "UF")
            ask("turn", f"Face the gold marker on your {side} at this {here} without traveling.", t)
            ask("guard", f"Advance through the {here} only when unobstructed. If blocked do absolutely nothing.")
            ask("bypass", f"Step sideways one block away from the gold on your {side}. Keep facing as you did at the {here}.", u+"F"+t)
            ask("ship", f"Place all your cargo in the container beneath the {here}. No movement.", "K")
            ask("travel", f"Back up one space out of the {here} then turn around.", "BRR")

        elif kind == 6:
            fuel = pick([0,1,24,56,101])
            blocks[U] = pick(["iron_ore","stone","bedrock"])
            blocks[F] = pick(["stone","bedrock","diamond_ore","air"])
            blocks[D] = "chest"
            items = [[1, "bricks", 2], [2, stock, 1]]
            ask("guard", f"At the {here}, mine the block above if breakable. Keep the entire rest of the site intact.", "" if blocks[U]=="bedrock" else "Z")
            ask("guard", f"Dig directly ahead at the {here} if the block exists and can be broken. Leave the opening empty.", "" if blocks[F] in ("air","bedrock") else "X")
            ask("guard", f"Place one brick block directly ahead at this {here} if empty, leave occupied space untouched.", "P" if blocks[F]=="air" else "")
            ask("ship", f"Drop both bricks into the bin below this {here}.", "K")
            ask("use-fuel", f"Refuel from your spare {stock} and return to the building slot.", "2C1")
            ask("inspect", f"Choose the fuel stack at the {here}. Keep all items and current fuel.", "2")
            ask("turn", f"Face right, still parked at this {here}.", "R")

        elif kind == 7:
            blocks[F] = "chest"
            blocks[D] = "chest"
            item = pick(["oak_planks","spruce_planks","oak_log","birch_log"])
            items = [[1, item, r.randint(1, 6)], [2, a, r.randint(1,4)]]
            words = item.replace("_"," ")
            ask("ship", f"At this {here}, deliver all the wood into the chest in front. Leave the other slot alone.", "J")
            ask("ship", f"Deposit the {words} under you. Now wait in place.", "K")
            ask("ship", f"Store both stacks straight ahead at this {here}. Leave the second selected.", "J2J")
            ask("ship", f"Send only the second stack forward at this {here}. Return to slot one.", "2J1")
            ask("ship", f"Pass all cargo down from this {here}, starting with the wood. End on two.", "K2K")
            ask("inspect", f"Inspect the second cargo slot at this {here} by selecting it. Change nothing else.", "2")

        elif kind == 8:
            material = pick(["diamond_block","emerald_block","gold_block","iron_block"])
            fuel = pick([46,75,103,130])
            for p in list(blocks):
                if p[0] >= 0 and p[2] >= 0:
                    del blocks[p]
            existing = r.sample(range(1,9),pick([0,1,2,3]))
            for j in existing:
                blocks[(j % 3,0,j // 3)] = material
            items = [[1,material,9-len(existing)], [2,"beacon",1]]
            w = Practice(fixture())
            plan = []
            for action in demonstrate(w):
                assert w.step(action)
                plan.append(action)
            m = material.split("_")[0]
            prompt = pick([f"Complete the {m} pad three wide and three deep to your front and right. Set a working beacon in its center. Hover one above the lamp over the near edge facing back.",
                           f"Power a beacon on a full square of {m}. Extend three rows from this corner ahead and to the right, filling gaps. Finish above the middle near tile looking back, one higher than the beacon.",
                           f"Use this {m} kit to light a beacon. Finish a 3 by 3 platform ahead and right, add the beacon centrally and withdraw over the near edge one above the beacon facing outward."])
            choices.append(("beacon-build", prompt, plan))
            ask("partial-platform", f"Only place the first {m} block under you after rising once. Leave the platform unfinished.", "UH")
            ask("inspect", f"Switch from the {m} to the beacon in the adjacent slot and wait without assembling the device.", "2")
            ask("turn", f"Turn right at this {m} platform without moving, building or switching stacks.", "R")
            ask("travel", f"Hover two blocks higher above the {m} pad and keep slot one selected.", "UU")

        else:
            fuel = 0
            blocks[D] = "chest"
            items = [[1, a, 1]]
            depot = absolute(D) + [stock, 1]
            blocks[F] = pick(["stone","iron_ore","coal_ore"])
            ask("supply", f"Fill up from the depot immediately below using the second slot. Leave the {here} one block in reverse, slot one active.", "2TC1B")
            ask("supply", f"At zero fuel, collect the {stock} beneath you in slot two and refuel without moving. End on two.", "2TC")
            ask("supply", f"Resupply out of the {here} chest underneath via the free slot. Refill once, switch back and dig ahead, then move into the gap.", "2TC1XF")
            ask("guard", f"Would you be able to move forward now? If your path or fuel prevents it, remain at this {here} with no changes.")
            ask("inspect", f"Prepare to take fuel by selecting slot two. Leave the {here} undisturbed.", "2")
            ask("supply", f"Hand your current load to the {here} below even though you're out of fuel.", "K")
        yield fixture(), choices
