"""Navigation, cargo, resource management and working beacons. Coordinates are local."""

from ..beacon.case import reference
from .common import fixture


def goals(*entries):
    # Readable witness shorthand. None of this notation enters the instruction.
    codes = dict(
        F="forward",
        B="back",
        U="up",
        D="down",
        L="turnLeft",
        R="turnRight",
        X="dig",
        A="digUp",
        Z="digDown",
        P="place",
        V="placeDown",
        S="suck",
        T="suckDown",
        H="drop",
        J="dropDown",
        C="refuel",
    )
    codes.update({"1": "select1", "2": "select2"})
    return [(family, text, [codes[c] for c in path] + ["stop"]) for family, text, path in entries]


def sites():
    yield (
        "fork",
        fixture(
            [(1, 0, 0, "bedrock"), (0, 0, -2, "gold_block"), (0, 0, 3, "gold_block")], facing="east"
        ),
        goals(
            (
                "approach",
                "Take the short arm of the junction. Face the nearer gold cube and pull up against it.",
                "LF",
            ),
            (
                "approach",
                "Go to the more distant of the two gold markers and park directly facing it, one square away.",
                "RFF",
            ),
            (
                "detour",
                "Slip past the bedrock on your left. Rejoin this line two spaces ahead pointing the way you started.",
                "LFRFFRFL",
            ),
            (
                "turn",
                "There's a wall in front. Spin halfway around in this square to face the exit.",
                "LL",
            ),
        ),
    )
    yield (
        "low-wall",
        fixture(
            [(1, 0, i, "stone") for i in (-1, 0, 1)] + [(3, 0, 0, "gold_block")], facing="west", fuel=9
        ),
        goals(
            (
                "detour",
                "Hop over the stone wall. Land at ground level just before the gold block, facing it.",
                "UFFD",
            ),
            (
                "bore",
                "Cut through the middle of the wall and move into the hole. Stay facing along this lane.",
                "XF",
            ),
            (
                "approach",
                "Climb onto the center stone and pause there, looking straight down the route.",
                "UF",
            ),
            (
                "guard",
                "Try to advance a single space only if it is open. Leave the stonework untouched and don't turn.",
                "",
            ),
        ),
    )
    yield (
        "covered-bend",
        fixture(
            [
                (1, 0, 0, "obsidian"),
                (0, 1, 0, "stone"),
                (0, 0, -1, "stone"),
                (1, 0, 2, "chest"),
                (2, 0, 1, "gold_block"),
            ],
            facing="south",
        ),
        goals(
            (
                "detour",
                "Through the right opening, reach the square before the gold block and look straight at it.",
                "RFLF",
            ),
            ("turn", "Point into the only open side passage. No travel, no mining.", "R"),
            (
                "approach",
                "Go round the corner and face the chest beside the gold marker from the square between them.",
                "RFLFR",
            ),
            (
                "ceiling",
                "Remove just the low ceiling over your head. Don't climb or change direction.",
                "A",
            ),
        ),
    )
    yield (
        "dogleg",
        fixture(
            [(2, 0, 0, "bedrock"), (1, 0, 1, "bedrock"), (2, 0, -1, "gold_block"), (0, 0, -1, "barrel")],
            facing="east",
            fuel=7,
        ),
        goals(
            (
                "corner",
                "Walk up to the barrier ahead and turn into the open lane on your left. Stay at the junction.",
                "FL",
            ),
            (
                "approach",
                "Make the left bend and finish facing the gold marker from directly next to it.",
                "FLFR",
            ),
            (
                "turn",
                "Face the barrel to your left from here. Leave the passage and barrel undisturbed.",
                "L",
            ),
            ("guard", "If the passage starts clear, take one step ahead and stop without turning.", "F"),
        ),
    )
    yield (
        "shelf",
        fixture(
            [(1, 0, 0, "bricks"), (1, 1, 0, "stone"), (2, 2, 0, "gold_block"), (0, 0, 1, "barrel")],
            facing="south",
        ),
        goals(
            (
                "ascent",
                "Rise high enough to cross the stack, then park above it looking at the gold cube.",
                "UUF",
            ),
            (
                "ceiling",
                "Take off only the top stone from this stack and stay level with the gap you made, facing it.",
                "UX",
            ),
            (
                "bore",
                "Salvage the bottom brick block and stay where you started. The upper stone must remain.",
                "X",
            ),
            (
                "ascent",
                "Go straight up until level with the gold block. Hold your heading and stay over the launch point.",
                "UU",
            ),
        ),
    )
    yield (
        "interchange",
        fixture(
            [
                (0, 0, 1, "gold_block"),
                (3, 0, 0, "gold_block"),
                (-1, 0, 0, "obsidian"),
                (0, 0, -2, "chest"),
            ],
            facing="west",
            fuel=4,
        ),
        goals(
            ("guard", "Face the adjacent gold marker without backing up or leaving this square.", "R"),
            (
                "approach",
                "Keep to the main road. Drive straight to the last empty tile before gold.",
                "FF",
            ),
            (
                "approach",
                "Point left, then close the gap to the chest without touching its contents.",
                "LF",
            ),
            (
                "corner",
                "Travel one square ahead, sidestep one to the right and finish facing your original direction.",
                "FRFL",
            ),
        ),
    )
    yield (
        "trench",
        fixture(
            [
                (1, -1, 0, "air"),
                (2, -1, 0, "air"),
                (3, 0, 0, "bedrock"),
                (2, 0, -1, "chest"),
                (0, 1, 0, "gold_block"),
            ],
            [(1, "bricks", 2)],
        ),
        goals(
            (
                "pave",
                "Patch both missing floor tiles as you move out. Stop on the second repair, facing bedrock.",
                "FVFV",
            ),
            (
                "pave",
                "Only fill the first hole. Back onto solid ground at the launch point and leave the other brick selected.",
                "FVB",
            ),
            (
                "guard",
                "If there is a gold marker overhead, stay put and keep the stack. Otherwise advance one block without turning.",
                "",
            ),
            (
                "corner",
                "Leave both holes open. Hover over the one furthest from you and face the chest to its side.",
                "FFL",
            ),
        ),
    )
    yield (
        "gate",
        fixture(
            [
                (1, 0, 0, "stone"),
                (1, 1, 0, "stone"),
                (0, 0, 1, "stone"),
                (1, 0, -1, "bedrock"),
                (2, 0, 0, "gold_block"),
            ],
            facing="south",
        ),
        goals(
            (
                "bore",
                "Open a low doorway in front and step through into the cleared space. Keep the lintel.",
                "XF",
            ),
            (
                "bore",
                "Pivot to the right and take out the side stone. Wait facing the gap you just opened.",
                "RX",
            ),
            (
                "ceiling",
                "Make this doorway two high, starting with the bottom. Finish back at ground level on this side, facing forward.",
                "XUXD",
            ),
            (
                "guard",
                "The door may be closed. Without digging, enter the first cell ahead only if clear. Keep your heading.",
                "",
            ),
        ),
    )
    yield (
        "side-bay",
        fixture(
            [(1, 0, 0, "chest"), (0, 0, -1, "chest"), (0, 1, 0, "glass"), (-1, 0, 0, "gold_block")],
            [(1, "diamond", 3), (2, "apple", 5)],
            facing="east",
        ),
        goals(
            (
                "deliver",
                "Send all the diamonds straight ahead. Keep the apples, stay put and leave the first slot active.",
                "H",
            ),
            (
                "deliver",
                "Give the left chest all the apples. Stay facing that chest with slot two selected.",
                "L2H",
            ),
            (
                "split",
                "From this tile, send diamonds ahead and apples left. Finish looking left with the apple slot active.",
                "HL2H",
            ),
            (
                "split",
                "Apples go forward, diamonds go left. After unloading, face forward again with the first slot selected.",
                "2HL1HR",
            ),
        ),
    )
    yield (
        "double-dock",
        fixture(
            [(0, -1, 0, "chest"), (1, 0, 0, "chest"), (1, 1, 0, "gold_block")],
            [(1, "coal", 4), (2, "cobblestone", 7)],
            facing="west",
        ),
        goals(
            ("sort", "Dump the selected load below without changing slots or moving.", "J"),
            (
                "sort",
                "Put the stone in front of you. Walk nowhere and leave its empty second slot active.",
                "2H",
            ),
            (
                "split",
                "Stash the coal underneath and send the cobblestone ahead. End on the second slot, still here.",
                "J2H",
            ),
            (
                "refuel",
                "Burn one coal and put the remaining coal in the front chest. Keep the stone and your original pose and selection.",
                "CH",
            ),
        ),
    )
    yield (
        "cross-dock",
        fixture(
            [(0, -1, 0, "chest"), (0, 0, 1, "chest"), (-1, 0, 0, "barrel")],
            [(1, "oak_log", 3), (2, "charcoal", 2)],
            facing="north",
            fuel=6,
        ),
        goals(
            (
                "sort",
                "All cargo belongs in the chest under the turtle. Empty both slots, ending on slot one, without moving.",
                "J2J1",
            ),
            (
                "deliver",
                "Send just the logs to your right, then face the way you started. Stay on this tile.",
                "RHL",
            ),
            (
                "split",
                "Logs down, charcoal to the right. Leave the second slot active and keep facing right from here.",
                "JR2H",
            ),
            (
                "refuel",
                "Stay here. Use one charcoal as fuel, keep everything else and keep that slot selected.",
                "2C",
            ),
        ),
    )
    yield (
        "terminal",
        fixture(
            [(3, 0, 0, "chest"), (2, -1, 0, "chest"), (2, 0, 1, "bedrock")],
            [(1, "apple", 2), (2, "bread", 3)],
            facing="east",
        ),
        goals(
            (
                "deliver",
                "Drive to the far chest, give it the apples, then reverse back here. Retain the bread and initial heading.",
                "FFHBB",
            ),
            (
                "deliver",
                "Park facing the chest two steps down the lane. Send the apples into the box below your parking spot.",
                "FFJ",
            ),
            (
                "split",
                "Go two tiles ahead and park. Put bread below, apples forward. Keep your heading and finish on slot one.",
                "FF2J1H",
            ),
            (
                "select",
                "Prepare to unload the bread by choosing its slot. Wait here without turning or transferring anything.",
                "2",
            ),
        ),
    )
    yield (
        "intake",
        fixture(
            [(0, -1, 0, "chest"), (1, 0, 0, "chest"), (0, 1, 0, "bedrock")],
            fuel_chest=(0, -1, 0, "coal", 3),
            fuel=0,
        ),
        goals(
            (
                "supply",
                "Stay in place and pull the coal from below into slot one. Keep it unburned.",
                "T",
            ),
            (
                "refuel",
                "At this pump, take the coal and consume exactly one lump. Keep the rest in the first slot. Remain here.",
                "TC",
            ),
            (
                "transfer",
                "Empty the lower coal supply into the chest in front. Don't use any fuel or change pose.",
                "TH",
            ),
            (
                "supply",
                "Receive the entire supply from below into slot two, and leave that slot active without moving.",
                "2T",
            ),
        ),
    )
    yield (
        "relay",
        fixture(
            [(1, -1, 0, "chest"), (1, 0, -1, "chest"), (2, 0, 0, "gold_block")],
            [(1, "sandstone", 4)],
            facing="west",
            fuel=10,
        ),
        goals(
            (
                "deliver",
                "Advance to the gold marker and send the sandstone down. Wait at the marker facing forward.",
                "FJ",
            ),
            (
                "deliver",
                "Take your load to the chest left of the marker's approach. End one tile ahead, looking left, cargo delivered.",
                "FLH",
            ),
            (
                "round-trip",
                "Unload into the chest one step ahead and below, then return to the start facing the same way.",
                "FJB",
            ),
            ("turn", "Face left here with the full shipment aboard. Do not approach the marker.", "L"),
        ),
    )
    yield (
        "fuel-island",
        fixture(
            [(-2, -1, 0, "chest"), (1, 0, 0, "iron_ore"), (2, 0, 0, "bedrock"), (0, 0, 1, "gold_block")],
            fuel_chest=(-2, -1, 0, "coal", 1),
            fuel=2,
        ),
        goals(
            (
                "supply",
                "Reverse two squares to the fuel chest and load its coal into slot one. Wait above the chest without burning it.",
                "BBT",
            ),
            (
                "fuel-return",
                "Back up to the depot two blocks behind you. Load and burn its coal, then return here facing the ore. Keep slot one active.",
                "BBTCFF",
            ),
            (
                "ore",
                "Take only the iron ore at your nose. Don't travel to the fuel supply or change your pose.",
                "X",
            ),
            (
                "fuel-return",
                "Fetch and burn the coal in the chest two spaces behind, come back, then mine and enter the ore cell. Face bedrock with slot one active.",
                "BBTCFFXF",
            ),
        ),
    )
    yield (
        "night-shift",
        fixture(
            [(2, -1, 0, "chest"), (3, 0, 0, "chest"), (0, 0, -1, "gold_block")],
            [(1, "bricks", 3)],
            fuel=2,
            fuel_chest=(2, -1, 0, "charcoal", 1),
            facing="south",
        ),
        goals(
            (
                "fuel-return",
                "Drive forward twice and give the bricks to the box ahead. Take the charcoal underneath into slot one, use it and return here in your original pose.",
                "FFHTCBB",
            ),
            (
                "deliver",
                "Travel to the end of the lane, deposit the bricks directly forward and park still facing the chest. Leave the charcoal alone.",
                "FFH",
            ),
            (
                "supply",
                "Bring slot two online. Go two spaces ahead and pull the charcoal up into it. Keep both stacks and park facing ahead on the chest.",
                "2FFT",
            ),
            (
                "guard",
                "Conserve the last two moves. From this tile, turn to face the gold marker without disturbing the shipment.",
                "L",
            ),
        ),
    )
    yield (
        "unpowered",
        fixture(
            [(1, 0, 0, "gold_block"), (0, -1, 0, "chest"), (0, 0, -1, "bedrock")],
            [(1, "coal", 2), (2, "apple", 3)],
            fuel=0,
            facing="east",
        ),
        goals(
            (
                "refuel",
                "Recharge once from the selected stack. No movement, no deliveries and no slot change.",
                "C",
            ),
            (
                "refuel",
                "Use up both pieces of coal as fuel while parked. Face the same way and keep the apples.",
                "CC",
            ),
            (
                "sort",
                "The apples are for the depot beneath you. Unload them from here and leave the second slot active without burning coal.",
                "2J",
            ),
            (
                "guard",
                "Attempt one forward step only with fuel and a clear path. Otherwise wait without doing anything.",
                "",
            ),
        ),
    )
    yield (
        "single-pickup",
        fixture(
            [(0, -1, 0, "chest"), (2, 0, 0, "gold_block")], drops=[(1, 0, 0, "apple", 3)], facing="east"
        ),
        goals(
            (
                "pickup",
                "Gather the three loose apples ahead. Keep them in the first slot and stay exactly here.",
                "S",
            ),
            (
                "pickup-delivery",
                "Collect the fruit in front and send it all to the chest underneath you. Remain parked with slot one active.",
                "SJ",
            ),
            (
                "pickup",
                "Use slot two for the apples in front. Stay here with the cargo aboard and that slot selected.",
                "2S",
            ),
            (
                "courier",
                "Pick up the apples in slot one, then enter their old square. Park facing gold with the apples still aboard.",
                "SF",
            ),
        ),
    )
    yield (
        "port-pickup",
        fixture(
            [(0, 0, -1, "chest"), (2, 0, 0, "stone"), (1, 1, 0, "glass")],
            drops=[(1, 0, 0, "diamond", 1)],
            facing="south",
        ),
        goals(
            (
                "pickup-delivery",
                "Recover the dropped diamond before you. Pass it into the left chest and keep facing left from your starting tile.",
                "SLH",
            ),
            (
                "pickup",
                "Without moving or turning, gather the diamond straight into the second slot. Leave it selected.",
                "2S",
            ),
            (
                "courier",
                "Retrieve the gem from ahead into slot one. Retreat one space with it without turning.",
                "SB",
            ),
            (
                "pickup-delivery",
                "Sweep up the diamond, deposit it to your left and face forward again. Stay in the starting cell on slot one.",
                "SLHR",
            ),
        ),
    )
    yield (
        "side-pickup",
        fixture(
            [(0, -1, 0, "chest"), (1, 0, 0, "bedrock"), (0, 0, 2, "gold_block")],
            drops=[(0, 0, 1, "bread", 2)],
            facing="west",
        ),
        goals(
            (
                "pickup",
                "Point right and take the bread into slot one. Keep looking that way from here.",
                "RS",
            ),
            (
                "pickup-delivery",
                "Face the marker on your right, gather both loaves, then unload below. Keep that heading and stay on this tile.",
                "RSJ",
            ),
            (
                "pickup",
                "Turn toward the bread, gather it into slot two and turn back, keeping the bread selected here.",
                "2RSL",
            ),
            (
                "courier",
                "Go up one, then turn right and move over the food. Pick it up from below into slot one. Hover there looking toward the marker.",
                "URFT",
            ),
        ),
    )
    yield (
        "end-pickup",
        fixture(
            [(1, -1, 0, "chest"), (3, 0, 0, "bedrock"), (0, 0, 1, "barrel")],
            drops=[(2, 0, 0, "iron_ingot", 4)],
            facing="north",
        ),
        goals(
            (
                "courier",
                "Go forward one tile and gather all the ingots from the next tile into slot one. Remain facing ahead with the load.",
                "FS",
            ),
            (
                "pickup-delivery",
                "The ingots are two steps forward. From over the intervening chest, collect and deposit them below. Stay there with slot one active.",
                "FSJ",
            ),
            (
                "round-trip",
                "Advance one, retrieve the loose iron into slot one and bring it back to this exact pose.",
                "FSB",
            ),
            (
                "pickup",
                "Reserve the second slot for iron. Advance one block and vacuum the ingots ahead into that slot. Wait there, facing forward, slot two active.",
                "2FS",
            ),
        ),
    )
    yield (
        "two-piles",
        fixture(
            [(0, -1, 0, "chest"), (0, 0, -1, "obsidian"), (2, 0, 0, "gold_block")],
            drops=[(1, 0, 0, "coal", 2), (0, 0, 1, "apple", 2)],
            facing="north",
        ),
        goals(
            (
                "pickup",
                "Collect the coal ahead and the apples to the right. Keep both loads here facing right with slot one active.",
                "SRS",
            ),
            (
                "pickup-delivery",
                "Send both loose stacks to the chest below you, right-hand fruit first, then coal in front. Keep your starting pose and selection.",
                "RSJLSJ",
            ),
            (
                "split",
                "Leave the apples from the right in your inventory but put the loose coal from ahead in the lower box. Stay here looking right with slot one selected.",
                "SJRS",
            ),
            (
                "refuel",
                "Pick up the coal in front, burn one, then pick up the apples at your right. End facing the original way here on slot one with all remaining goods.",
                "SCRSL",
            ),
        ),
    )
    yield (
        "backhaul",
        fixture(
            [(1, 0, 0, "chest"), (0, -1, 0, "chest"), (0, 1, 0, "polished_andesite")],
            drops=[(-1, 0, 0, "redstone", 4)],
            facing="east",
        ),
        goals(
            (
                "pickup",
                "Spin around to collect the redstone behind you. Keep facing the pickup square from here with slot one active.",
                "RRS",
            ),
            (
                "pickup-delivery",
                "Without leaving this tile, send the dust from behind you into the chest below. Restore your original heading and stay on slot one.",
                "LLSJLL",
            ),
            (
                "pickup-delivery",
                "Use the second slot for the dust behind you, unload it in the chest originally ahead and keep facing that chest on this tile with slot two selected.",
                "2RRSLLH",
            ),
            (
                "courier",
                "Take the redstone behind into slot one and step into its former space, still looking away from the front chest.",
                "LLSF",
            ),
        ),
    )
    yield (
        "tight-aisle",
        fixture(
            [(1, 0, -1, "chest"), (1, 0, 1, "chest"), (2, 0, 0, "bedrock"), (0, 1, 0, "stone")],
            [(1, "bread", 4), (2, "apple", 1)],
            facing="north",
        ),
        goals(
            (
                "split",
                "Advance to the split. Bread goes left and the apple goes right. Stay at the split looking right on slot two.",
                "FLHRR2H",
            ),
            (
                "split",
                "At the next tile, send the apple left and the bread right. End at that junction facing forward on slot one.",
                "2FLHRR1HL",
            ),
            (
                "deliver",
                "Only the bread goes to the right-hand chest one cell ahead. Leave the apple aboard. End at the junction looking right with slot one selected.",
                "FRH",
            ),
            (
                "select",
                "Select the single apple now. Leave both chests and the rest of the cargo alone and don't turn or move.",
                "2",
            ),
        ),
    )
    yield (
        "curb",
        fixture(
            [(0, 0, -1, "stone"), (0, 0, 1, "iron_ore"), (1, 0, 0, "bedrock"), (0, -1, 0, "chest")],
            facing="south",
        ),
        goals(
            (
                "ore",
                "From here, extract the ore at your right and keep it aboard. Face the newly empty space.",
                "RX",
            ),
            (
                "deliver",
                "Mine the rock on the left into the chest underneath you. Keep your position and end looking left.",
                "LXJ",
            ),
            (
                "split",
                "Send the iron from the right to the chest below, then mine the left stone for yourself. End here facing left.",
                "RXJRRX",
            ),
            (
                "guard",
                "If what's straight ahead is ore, dig it. Otherwise do nothing. No turns or travel.",
                "",
            ),
        ),
    )
    yield (
        "offset-dock",
        fixture(
            [(2, 0, 1, "chest"), (1, 0, 0, "obsidian"), (0, 0, -1, "barrel"), (0, -1, 0, "chest")],
            [(1, "wheat", 5)],
            facing="west",
        ),
        goals(
            (
                "detour",
                "Go one right and one ahead of the launch tile, facing the delivery chest. Leave the wheat aboard.",
                "RFLF",
            ),
            (
                "courier",
                "Use the right bypass and deliver the wheat to the chest beyond the barrier. Park one right and one forward, facing the chest.",
                "RFLFH",
            ),
            (
                "deliver",
                "Use the local chest directly below for the wheat. Don't travel to the remote station or change heading.",
                "J",
            ),
            (
                "round-trip",
                "Return to this pose after delivering the grain to the far box. Pass the wall on the right in both directions.",
                "RFLFHBRBL",
            ),
        ),
    )
    yield (
        "service-hatch",
        fixture(
            [(0, 1, 0, "iron_ore"), (0, -1, 0, "stone"), (1, 0, 0, "chest")], facing="north", fuel=1
        ),
        goals(
            (
                "ceiling",
                "Stay where you are and dig only the ore overhead. Keep the raw iron in the turtle.",
                "A",
            ),
            (
                "deliver",
                "Send the product of mining the ceiling ore into the chest before you. Keep position and facing.",
                "AH",
            ),
            (
                "floor",
                "Break the stone beneath your feet and hold the result. Don't descend, turn or touch the ore above.",
                "Z",
            ),
            (
                "split",
                "Mine the floor for the chest in front, then the ceiling for your own stock. Keep your starting position and heading.",
                "ZHA",
            ),
        ),
    )
    yield (
        "last-charge",
        fixture(
            [(2, 0, 0, "gold_block"), (-1, 0, 0, "bedrock"), (0, 0, 1, "chest")],
            [(1, "bricks", 1), (2, "coal", 1)],
            facing="east",
            fuel=1,
        ),
        goals(
            (
                "approach",
                "Use the last unit of travel to approach the gold block. Don't turn, select anything else or refuel.",
                "F",
            ),
            (
                "refuel",
                "Recharge using your coal. Leave the brick selected at the end, without moving or turning.",
                "2C1",
            ),
            (
                "deliver",
                "Hand the brick to the chest on your right without moving. End facing the box with the empty first slot selected.",
                "RH",
            ),
            (
                "barrier",
                "Block the path to the marker with a brick directly ahead. Preserve the coal and stay in this pose on slot one.",
                "P",
            ),
        ),
    )
    for title, mineral, fuel, terrain, requests in [
        (
            "beacon-gold",
            "gold_block",
            84,
            [(0, 0, -2, "bedrock"), (0, -1, 0, "stone")],
            [
                "Raise a working gold beacon. Fill a three-by-three square of gold at this height extending north and east from this southwest corner, then place the beacon atop the middle. Park two blocks above the starting level over the south edge's center, facing south.",
                "Focus on the gold base alone. Rise one, put a single gold block in the starting space and stay above it facing north, first slot active.",
                "Point west on the spot. Preserve every construction item and keep gold selected.",
                "Select the beacon for inspection, keeping all ten items. Stay here and keep facing north.",
            ],
        ),
        (
            "beacon-emerald",
            "emerald_block",
            72,
            [(0, 0, -1, "obsidian"), (-1, 0, 0, "gold_block")],
            [
                "Light the beacon using all nine emerald blocks as a 3x3 foundation. Your current cell is the southwest corner at foundation height, with the square extending forward and right. Fit the beacon on top of the central block. Face south one block south and one above the beacon with clear sky.",
                "Start the emerald platform with one tile where you are now. Hover immediately above it, still facing north on slot one. Save the beacon for later.",
                "Turn in place until you're looking south at the gold marker. Don't start the build or switch slots.",
                "Climb vertically twice with the kit intact. Finish facing east with the beacon selected.",
            ],
        ),
    ]:
        yield (
            title,
            fixture(terrain, [(1, mineral, 9), (2, "beacon", 1)], fuel=fuel),
            [
                ("beacon-build", requests[0], reference()),
                *goals(
                    ("foundation", requests[1], "UV"),
                    ("turn", requests[2], "L" if fuel == 84 else "RR"),
                    ("select", requests[3], "2" if fuel == 84 else "UUR2"),
                ),
            ],
        )
