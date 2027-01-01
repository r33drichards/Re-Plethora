"""Verifiable training rules and two development splits, independent of benchmarks.

Each rule has a natural-language request, two equivalent variants, a witness,
and a state contract. The verifier never executes a witness or reads its text.
Arguments and predicates belong to the trainer only.
"""
from collections import Counter
import re
from random import Random

from ..world import DIRECTIONS, HEADINGS, World, add, block_id

TRAIN = {
    "extraction": ("cap", "leave", "seam", "sample"),
    "harvest": ("ripe", "sow", "first", "basket"),
    "construction": ("span", "edge", "panel", "equip"),
    "logistics": ("dispatch", "consign", "supply", "haul"),
    "navigation": ("clear", "steer", "align", "range"),
}
# All examples at a rule-development site use a held-out operator.
DEV = {
    "window": ("skip",), "nursery": ("vacancies",),
    "economy": ("reserve",), "survey": ("midpoint",),
}
SPLITS = dict(train=(7171, 360), layout=(7172, 48), rule=(7173, 50))
ORE = ["iron_ore", "coal_ore", "copper_ore", "gold_ore", "diamond_ore", "stone", "oak_log", "mangrove_log"]
MATS = ["bricks", "glass", "stone", "sandstone", "oak_planks", "cobblestone"]
LOOT = dict(zip(ORE, ["raw_iron", "coal", "raw_copper", "raw_gold", "diamond", "cobblestone", "oak_log", "mangrove_log"]))
SEEDS = {"carrots": "carrot", "wheat": "wheat_seeds"}
CALLS = dict(F="forward", B="back", U="up", D="down", L="turnLeft", R="turnRight",
             X="dig", Y="digUp", Z="digDown", P="place", T="placeUp", H="placeDown",
             G="suckDown", J="drop", K="dropDown", C="refuel")
CALLS.update({"1": "select1", "2": "select2"})


def label(material):
    return material.replace("_", " ")


def select(slot):
    return "2" if slot == 2 else ""


def groups(split):
    seed, per_domain = SPLITS[split]
    rng = Random(seed)
    rules = DEV if split == "rule" else TRAIN
    for family in rules:
        for i in range(per_domain):
            yield site(rng, family, f"{split}-{family}-{i:04d}", i)


def site(rng, domain, name, i):
    def absolute(a, h=0, side=0):
        x, _, z = add(tuple(u*a for u in ahead), right, side)
        return [x, h, z]

    def block(material, *p):
        blocks[tuple(absolute(*p))] = material

    def ask(rule, code, lines, **args):
        assert len(lines) == 3 and len(set(lines)) == 3
        # Wording choice is independent of the hardware, slot and requested endpoint.
        def normalize(line):
            line = re.sub(r"\b1 blocks remain\b", "1 block remains", line)
            line = re.sub(r"\b1 (blocks|cuts|gaps|pieces|spaces|squares|plots|steps|tiles|holes|plants)\b",
                          lambda m: "1 "+m[1][:-1], line)
            # Shared, task-neutral prompt variation. Do not encode a site ID.
            prefix = pick(["", "", "", "At this site, ", "For this task, ", "On this job, "])
            return prefix+line[0].lower()+line[1:] if prefix and not prefix.endswith(". ") else prefix+line
        lines = [normalize(line) for line in lines]
        rng.shuffle(lines)
        choices.append(dict(family=domain, rule=rule, args=args, goal=lines[0],
                            rewrites=lines[1:], plan=[CALLS[c] for c in code] + ["stop"]))

    pick = rng.choice
    nrand = rng.randint
    face = rng.randrange(4)
    ahead, right = DIRECTIONS[face], DIRECTIONS[(face + 1) % 4]
    blocks, choices = {}, []
    initial = pick([16, 20, 30, 50, 79, 80, 128, 220])
    f = dict(facing=HEADINGS[face], fuel=initial, items=[], drops=[], budget=64)

    # Side walls and floor variation. Never encode a target or change the work lane.
    for _ in range(nrand(4, 8)):
        block(pick(MATS), nrand(-4, 5), nrand(-1, 2), pick([-4, -3, 3, 4]))
    for a in (-1, 0, 1):
        for side in (-1, 1):
            if rng.random() < .55:
                block(pick(MATS + ["iron_block"]), a, -1, side)
    if rng.random() < .4:
        f["drops"].append(absolute(-2, 0, pick([-2, 2])) + [pick(["stick", "flint"]), 1])

    if domain == "extraction":
        n = nrand(3, 7)
        run = nrand(2, n-1)
        mat, after, top = rng.sample(ORE, 3)
        for a in range(1, n+1):
            block(mat if a <= run else after, a)
        block("bedrock", n+1)
        block(top, 0, 1)
        block("chest", 0, -1)
        cap = nrand(1, 7)
        k = min(n, cap)
        ask("cap", "XF"*k, [
            f"Mine straight ahead up to {cap} blocks. Stop sooner at bedrock and enter the last cleared space.",
            f"Tunnel forward, one cut and one step per block. Stop at the bedrock face or after {cap} cuts.",
            f"Excavate the first {cap} blocks in the lane, or all if shorter. Finish at the far end of the cut.",
        ], cap=cap)
        keep = nrand(1, 2)
        k = n-keep
        ask("leave", "XF"*k+"B"*k+"K"+("2K1" if k > run else ""), [
            f"Mine the lane except the last {keep} blocks before bedrock. Come back, unload everything below and select slot one.",
            f"Leave {keep} blocks intact at the bedrock end. Dig the rest in front, return and empty the haul into the lower chest. End on slot 1.",
            f"Cut straight towards bedrock until {keep} blocks remain. Return home with the original heading, deposit all below, finish on one.",
        ], keep=keep)
        ask("seam", "XF"*run+"B"*run, [
            "Mine the first continuous run of matching blocks ahead. Return to the start with the haul.",
            "Dig forward until the material changes. Keep the new material untouched, then backtrack to the starting pose.",
            "Clear only the leading group made of the same material as the front block. Come straight back without unloading.",
        ])
        # An unconditional roof sample and a conditional front sample employ one predicate.
        for above in (False, True):
            required = top if above else pick([mat, after])
            where = "overhead" if above else "in front"
            item = label(required)
            ok = required == (top if above else mat)
            ask("sample", ("Y" if above else "X") if ok else "", [
                f"While stationary, take the block {where} only if it is {item}. Otherwise wait.",
                f"Sample {item} {where} without moving. If it isn't there, do nothing.",
                f"Check the block {where} for {item}. Mine just that match from here, or leave things unchanged.",
            ], above=above, required=required)

    elif domain == "harvest":
        crop = pick(["wheat", "carrots"])
        n = nrand(3, 6)
        ripe = nrand(2, n-1)
        f["items"] = [[1, SEEDS[crop], nrand(6, 12)]]
        for a in range(1, n+1):
            age = 7 if a <= ripe else nrand(0, 6) if a == ripe+1 else pick([7, 4, 0])
            block(f"{crop}[age={age}]", a)
            block("farmland", a, -1)
        ask("ripe", "U"+"FZ"*ripe, [
            f"Harvest the ripe {crop} in front up to the first young plant. Leave empty plots and hover above the last harvest.",
            f"Fly above this row of {crop}, collecting the leading mature plants. Halt over the last one before an unripe plant. No sowing.",
            f"Take only the first uninterrupted run of fully grown {crop}. Do not replant. Finish over the last cleared square.",
        ])
        limit = nrand(1, 5)
        k = min(limit, ripe)
        ask("sow", "U"+"FZH"*k, [
            f"Reap and replant up to {limit} ripe {crop} in order. Stop before the first immature plant, above the last plot worked.",
            f"Harvest the leading mature {crop}, sowing each plot again. Cap the job at {limit} plots and remain over the last.",
            f"Renew the nearest run of ripe {crop} from above. Tend at most {limit}, never cross a young plant. Stay over the last crop renewed.",
        ], limit=limit)
        for replant in (False, True):
            action = "and replant it" if replant else "and leave the plot empty"
            ask("first", "XP" if replant else "X", [
                f"Harvest only the front {crop} {action}. Work from here.",
                f"From your current spot, reap one mature plant directly ahead {action}.",
                f"Pick the nearest {crop} {action}. Do not move or turn.",
            ], replant=replant)
        k = nrand(2, ripe)
        ask("basket", "U"+"FZ"*k+"B"*k+"D", [
            f"Gather the first {k} ripe {crop} from overhead and return to your starting pose. No replanting.",
            f"Harvest exactly {k} plants in front from above, leaving bare plots. Come back to ground level at home.",
            f"Fly out, reap {k} plots starting at the near end and retrace your route to launch. Keep the harvest without sowing.",
        ], count=k)

    elif domain == "construction":
        n = nrand(3, 6)
        for a in range(n):
            block("air", a, -1)
        block("gold_block", n)
        materials = rng.sample(MATS, 2)
        f["items"] = [[s, m, nrand(n, 14)] for s,m in enumerate(materials, 1)]
        slot = nrand(1, 2)
        item = label(materials[slot-1])
        k = nrand(1, n-1)
        ask("span", select(slot)+"H"+"FH"*(k-1), [
            f"Cover the first {k} gaps with {item} starting below you. Stay over the final tile with that slot selected.",
            f"Bridge {k} holes towards the marker using {item}, beginning underfoot. End on the last block you placed, still on that slot.",
            f"Lay {k} blocks of {item} beneath the lane from here forward. Keep that slot active and stop over the last placement.",
        ], count=k, material=materials[slot-1])
        slot = 3-slot
        ask("edge", select(slot)+"H"+"FH"*(n-1), [
            f"Using slot {slot}, fill every hole from beneath you to the gold marker. Stop facing it with that slot active.",
            f"Pave the whole strip up to gold with slot {slot}. Begin underfoot and stay on the last tile without changing slots again.",
            f"Select slot {slot} for a complete bridge, starting directly below. Finish just short of the gold block and leave the slot selected.",
        ], slot=slot)
        for above in (False, True):
            slot = nrand(1, 2) if not above else 3-slot
            item = label(materials[slot-1])
            where = "directly above" if above else "immediately ahead"
            ask("panel", select(slot)+("T" if above else "P"), [
                f"Place a block of {item} {where} from here and leave its slot active.",
                f"Install one {item} panel {where}. Remain stationary with that material selected.",
                f"Build just one block {where} using {item}. Stay in place and keep the used slot selected.",
            ], above=above, material=materials[slot-1])
        item = pick(materials)
        ask("equip", select(materials.index(item)+1), [
            f"Select the {label(item)} stack only. Keep the entire structure unchanged.",
            f"Prepare {label(item)} without placing anything or moving.",
            f"Switch to the slot holding {label(item)} and wait. Do nothing else.",
        ], material=item)

    elif domain == "logistics":
        block("chest", 1)
        block("chest", 0, -1)
        stock = pick(["coal", "charcoal"])
        f["fuelChest"] = absolute(0, -1)+[stock, nrand(2, 5)]
        f["items"] = [[1, pick(["iron_ingot", "clay_ball", "apple", "quartz", "diamond"]), nrand(1, 12)]]
        f["fuel"] = pick([0, 1, 2, 3, 4, 5, 10, 60, 100])
        ask("dispatch", "J", [
            "Unload all cargo into the front chest without touching the lower supply or moving.",
            "Send the current stack forward and stay here. Leave the fuel below.",
            "Empty slot one into the container ahead, leaving everything else alone.",
        ])
        ask("consign", "2GJ1", [
            "Transfer the entire lower supply to the front chest without burning anything. Keep your cargo and finish on slot one.",
            "Ship all fuel from below to the box ahead via slot two. Do not move or use any fuel. Reselect slot one.",
            "Move only the contents of the chest below into the chest in front. Stay here with the original slot selected.",
        ])
        need = nrand(1, 6)
        low = f["fuel"] < need
        ask("supply", "2GC1" if low else "", [
            f"If fuel is below {need}, pick up the full supply from beneath into slot two, burn one and return to slot one. Otherwise wait.",
            f"At less than {need} fuel, take all {stock} from below into the spare slot and consume one. End on one. If you have enough, change nothing.",
            f"Stay still. Only if short of {need} fuel, fetch everything from below in slot two, refuel once and restore slot one.",
        ], need=need)
        ask("haul", "J2G", [
            f"Deposit your cargo ahead. Load all {stock} from below in slot two and leave it selected. No fuel use.",
            "Ship slot one forward, then fill the second slot with the supply underneath. Remain on two without refueling.",
            "Unload the original stack into the front chest. Take the lower stock in slot two and keep that selection. Stay here.",
        ])
        ask("haul", "2G", [
            "Fetch all the fuel below into slot two and keep the original cargo. Do not consume anything. Leave slot two active.",
            "Load everything from the lower chest into your second slot. Keep both stacks here with the second selected.",
            "Restock from below, putting the entire supply into slot two without touching slot one. Finish on two without burning fuel.",
        ], keep=True)

    elif domain == "navigation":
        fuel = f["fuel"] = pick([1, 2, 3, 5, 8, 10, 80])
        stock = pick(["coal", "charcoal"])
        slot = nrand(1, 2)
        f["items"] = sorted([[slot, stock, nrand(1, 5)], [3-slot, pick(MATS), nrand(1, 5)]])
        clear = nrand(0, min(fuel, 4))
        block("obsidian", clear+1)
        side = pick([-1, 1])
        block("bedrock", 0, 0, side)
        block("bedrock", clear, 0, side)
        mark_side = bool(clear and rng.randrange(2))
        if mark_side:
            block("gold_block", 0, 0, -side*2)
        else:
            block("gold_block", -nrand(6, 8))
        cap = nrand(2, 5)
        k = min(fuel, cap, clear)
        ask("clear", "F"*k, [
            f"Go forward up to {cap} spaces without refueling. Stop at an obstacle or at zero fuel, whichever comes first.",
            f"Walk at most {cap} steps straight ahead on existing fuel. Go as far as possible without hitting the wall.",
            f"Advance in the open lane for up to {cap} squares. Do not dig or top up. Halt sooner if blocked or out of fuel.",
        ], cap=cap)
        turn = "L" if side == 1 else "R"
        ask("steer", "F"*min(clear, fuel)+(turn if clear <= fuel else ""), [
            "Advance to the obstacle ahead and turn to face the open side at launch. Keep that heading. Stop early without turning if fuel runs out before the obstacle.",
            "Approach the wall on current fuel. Once directly in front of it, turn towards whichever side was clear at the starting point. Otherwise just stop.",
            "Walk straight until blocked or out of fuel. If blocked, point towards the originally unobstructed side. No digging or refueling.",
        ])
        ask("align", turn if mark_side else "LL", [
            "Face the gold marker. Turn on the spot and change nothing else.",
            "Rotate in place to look straight down the lane at the gold block.",
            "Without traveling, line up your heading with the gold block.",
        ])
        for k in rng.sample([1, 2, 3, 4, 5], 2):
            burn = select(slot)+"C"+("1" if slot == 2 else "")
            ask("range", (burn if fuel < k else "")+"B"*k, [
                f"Back up exactly {k} spaces. Burn one piece of fuel first only if necessary. Finish on slot one.",
                f"Move backwards by {k} blocks without turning. If your fuel is short, consume one {stock} before moving. End with the first slot selected.",
                f"Retreat {k} squares with your original heading. Top up once before leaving only if required. Reselect slot one.",
            ], distance=k)

    elif domain == "window":
        # The first skipped block is one step away. The starting cell does not count.
        for a in range(-4, 5):
            block(pick(ORE), a, 1)
        for sign, direction in [(1, "forward"), (-1, "backward")]:
            for skip in rng.sample([1, 2, 3], 2):
                call = "F" if sign == 1 else "B"
                ask("skip", call*(skip+1)+"Y", [
                    f"Walk {direction} past {skip} ceiling blocks and mine the next one above. Count from your first step, then stay there.",
                    f"Move {direction}. Skip the first {skip} roof tiles after launch. Take just the one after those and stay beneath it.",
                    f"Travel {direction} without turning. Ignore {skip} overhead blocks beyond the starting cell. Mine the following one and stop there.",
                ], sign=sign, skip=skip)

    elif domain == "nursery":
        n = nrand(3, 6)
        slots = rng.sample(list(SEEDS.values()), 2)
        f["items"] = [[slot, mat, nrand(7, 15)] for slot, mat in enumerate(slots, 1)]
        gaps = sorted(rng.sample(range(1, n+1), nrand(2, n-1)))
        for a in range(1, n+1):
            block("farmland", a, -1)
            if a not in gaps:
                block(pick(["carrots[age=1]", "wheat[age=5]"]), a)
        block("gold_block", n+1)
        for slot in (1, 2):
            mat = "wheat" if slots[slot-1] == "wheat_seeds" else "carrots"
            for all_empty in (False, True):
                take = gaps if all_empty else gaps[:1]
                code = select(slot)+"U"+"".join("FH" if a in take else "F" for a in range(1, max(take)+1))
                which = "all vacant plots" if all_empty else "only the nearest empty plot"
                ask("vacancies", code, [
                    f"Plant {mat} in {which} before gold. Leave existing crops alone. Finish above the last new plant on the sowing slot.",
                    f"Fly over the row. Sow {mat} in {which}, disturbing no plants. End over the last plot you sow, seed slot active.",
                    f"Grow {mat} on {which} ahead. Skip occupied beds. Stay over your last planting with the used slot selected.",
                ], crop=mat, all_empty=all_empty)

    elif domain == "economy":
        fuel = f["fuel"] = nrand(4, 9)
        for sign, direction in [(1, "forward"), (-1, "backward")]:
            for reserve in rng.sample(range(1, fuel), 2):
                call = "F" if sign == 1 else "B"
                ask("reserve", call*(fuel-reserve), [
                    f"Travel {direction} until exactly {reserve} fuel remains. Keep the original heading.",
                    f"Hold back {reserve} units of fuel. Spend the rest moving {direction} without turning.",
                    f"Go {direction} as far as possible with a minimum reserve of {reserve}. No turns.",
                ], sign=sign, reserve=reserve)

    elif domain == "survey":
        for j in (-4, -3, 3, 4):
            blocks.pop(tuple(absolute(0, 0, j)), None)
        for side, (word, turns) in enumerate([("front", ""), ("right", "R"), ("rear", "LL"), ("left", "L")]):
            length = pick([2, 4, 6, 8])
            position = add((0, 0, 0), DIRECTIONS[(face+side)%4], length)
            blocks[position] = "obsidian"
            ask("midpoint", turns+"F"*(length//2), [
                f"Face the {word} lane and stop midway between this cell and that lane's obsidian wall.",
                f"Move halfway to the wall on the {word} side. Finish pointing towards that wall.",
                f"Park in the middle open square strictly between launch and the {word} barrier. Look at the barrier.",
            ], side=side)
    else:
        raise ValueError(domain)

    f["blocks"] = [[*p, value] for p, value in blocks.items()]
    return dict(site=name, domain=domain, fixture=f, choices=choices)


def expectation(fixture, choice):
    """Construct the satisfying endpoint from initial facts and declared rule arguments.

    Endpoint inventory arithmetic uses the simulator's item routines. This path
    neither steps the world nor reads a command, trajectory or cached target.
    Counts of required edits also forbid destructive detours and duplicate edits.
    """
    w = World(fixture)
    args, rule = choice["args"], choice["rule"]
    origin = w.pos
    direction = DIRECTIONS[w.face]
    down = (0, -1, 0)

    def cell(a, y=0):
        return add((0, y, 0), direction, a)

    def carve(p):
        name = block_id(w.block(p))
        w.blocks[p] = "air"
        w.edits.append(("dig", p))
        if name in SEEDS:
            w.receive("wheat" if name == "wheat" else "carrot", 1 if name == "wheat" else 2)
        else:
            w.receive(LOOT[name])

    def place(p):
        item = w.items[w.slot][0]
        to = {"wheat_seeds": "wheat[age=0]", "carrot": "carrots[age=0]"}.get(item, item)
        w.blocks[p] = to
        w.consume()
        w.edits.append(("place", p))

    def burn():
        w.consume()
        w.fuel += 80

    def unload(slot, p):
        item, count = w.items.pop(slot)
        w.cargo.setdefault(p, Counter())[item] += count

    def slot_for(item):
        return next(s for s, stack in w.items.items() if stack[0] == item)

    if rule in ("cap", "leave", "seam"):
        length = next(a for a in range(1, 10) if w.block(cell(a)) == "bedrock") - 1
        if rule == "cap":
            n = min(length, args["cap"])
        elif rule == "leave":
            n = length - args["keep"]
        else:
            first = w.block(cell(1))
            n = next(a for a in range(1, length+2) if w.block(cell(a)) != first) - 1
        for a in range(1, n+1):
            carve(cell(a))
        w.pos = cell(n) if rule == "cap" else origin
        w.fuel -= n if rule == "cap" else 2*n
        if rule == "leave":
            for slot in list(w.items):
                unload(slot, down)
    elif rule == "sample":
        p = cell(0, 1) if args["above"] else cell(1)
        if w.block(p) == args["required"]:
            carve(p)
    elif rule in ("ripe", "sow", "first", "basket"):
        prefix = next(a for a in range(1, 9) if "age=7" not in w.block(cell(a))) - 1
        if rule == "first":
            n = 1
        elif rule == "basket":
            n = args["count"]
        else:
            n = min(prefix, args.get("limit", prefix))
        for a in range(1, n+1):
            carve(cell(a))
            if rule == "sow" or args.get("replant"):
                place(cell(a))
        if rule == "basket":
            w.fuel -= 2*(n+1)
        elif rule != "first":
            w.pos = cell(n, 1)
            w.fuel -= n+1
    elif rule in ("span", "edge", "panel", "equip"):
        w.slot = args["slot"] if rule == "edge" else slot_for(args["material"])
        if rule == "panel":
            place(cell(0, 1) if args["above"] else cell(1))
        elif rule != "equip":
            n = next(a for a in range(1, 8) if w.block(cell(a)) == "gold_block") if rule == "edge" else args["count"]
            for a in range(n):
                place(cell(a, -1))
            w.pos = cell(n-1)
            w.fuel -= n-1
    elif rule in ("dispatch", "consign", "supply", "haul"):
        if rule == "dispatch" or rule == "haul" and not args.get("keep"):
            unload(1, cell(1))
        if rule in ("haul", "consign") or rule == "supply" and w.fuel < args["need"]:
            item, count = w.cargo[down].popitem()
            w.slot = 2
            w.receive(item, count)
            if rule == "consign":
                unload(2, cell(1))
            elif rule == "supply":
                burn()
            if rule != "haul":
                w.slot = 1
    elif rule in ("clear", "steer"):
        available = next(a for a in range(1, 8) if w.block(cell(a)) != "air") - 1
        n = min(available, w.fuel, args.get("cap", available))
        w.pos = cell(n)
        w.fuel -= n
        if rule == "steer" and n == available:
            w.face = next(side for side in ((w.face+1)%4, (w.face-1)%4)
                          if w.block(DIRECTIONS[side]) == "air")
    elif rule == "align":
        w.face = next(k for k, d in enumerate(DIRECTIONS)
                      if any(w.block(add(origin, d, a)) == "gold_block" for a in range(1, 10)))
    elif rule == "range":
        n = args["distance"]
        if w.fuel < n:
            w.slot = next(slot for slot, (item, _) in w.items.items() if item in ("charcoal", "coal"))
            burn()
            w.slot = 1
        w.pos = cell(-n)
        w.fuel -= n
    elif rule == "skip":
        n = args["skip"]+1
        carve(cell(n*args["sign"], 1))
        w.pos = cell(n*args["sign"])
        w.fuel -= n
    elif rule == "vacancies":
        w.slot = slot_for(SEEDS[args["crop"]])
        last = next(a for a in range(1, 9) if w.block(cell(a)) == "gold_block")
        empty = [a for a in range(1, last) if w.block(cell(a)) == "air"]
        for a in empty if args["all_empty"] else empty[:1]:
            place(cell(a))
        endpoint = empty[-1] if args["all_empty"] else empty[0]
        w.pos = cell(endpoint, 1)
        w.fuel -= endpoint+1
    elif rule == "reserve":
        w.pos = cell((w.fuel - args["reserve"])*args["sign"])
        w.fuel = args["reserve"]
    elif rule == "midpoint":
        w.face = (w.face + args["side"]) % 4
        direction = DIRECTIONS[w.face]
        wall = next(a for a in range(1, 10) if w.block(cell(a)) == "obsidian")
        w.pos = cell(wall//2)
        w.fuel -= wall//2
    else:
        raise ValueError(rule)
    return w


def verify(fixture, choice, world):
    if not world.stopped or world.errors:
        return False
    wanted = expectation(fixture, choice)
    return world.state() == wanted.state() and Counter(world.edits) == Counter(wanted.edits)
