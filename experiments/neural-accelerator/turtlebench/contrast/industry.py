"""Contrast sites for selective mining and underground operations.

Each query describes a separate fresh start. The explicit action sequences
are solutions for fixture validation and target construction only.
"""

from .common import fixture


def task(family, prompt, actions=""):
    return family, prompt, [*actions.split(), "stop"]


def sites():
    # One-cell bores with competing ore faces.
    yield (
        "crosscut",
        fixture(
            [
                (1, 0, 0, "iron_ore"),
                (2, 0, 0, "stone"),
                (3, 0, 0, "coal_ore"),
                (4, 0, 0, "bedrock"),
                (0, 1, 0, "gold_ore"),
                (1, 1, 0, "stone"),
                (0, 0, 1, "bedrock"),
            ]
        ),
        [
            task(
                "ore",
                "Take a single ore sample straight ahead. Leave the tunnel unoccupied and stay here.",
                "dig",
            ),
            task(
                "tunnel",
                "Excavate straight ahead until bedrock bars the way. Move into the last opening and keep the roof intact.",
                "dig forward dig forward dig forward",
            ),
            task("shaft", "I only want gold. Chip it out of the ceiling without flying up.", "digUp"),
            task(
                "quarry",
                "At this position pick out both visible ore faces directly above and ahead. No travel.",
                "dig digUp",
            ),
        ],
    )

    yield (
        "barren-face",
        fixture(
            [
                (1, 0, 0, "stone"),
                (2, 0, 0, "diamond_ore"),
                (3, 0, 0, "bedrock"),
                (0, 0, -1, "coal_ore"),
                (0, 1, 0, "bedrock"),
                (1, 0, 1, "iron_ore"),
            ],
            facing="west",
        ),
        [
            task(
                "ore",
                "Sample the rock touching your nose only if it is an ore. If it's plain stone, leave everything as is.",
            ),
            task(
                "tunnel",
                "Break the stone in front and enter its space. Mine the diamond from there without another step.",
                "dig forward dig",
            ),
            task(
                "ore",
                "We need coal from the left wall. Pivot to it, collect the coal and keep looking left.",
                "turnLeft dig",
            ),
            task(
                "quarry",
                "Cut two blocks straight ahead, including the diamond. Enter the first space only, then reverse to the starting position after the second cut.",
                "dig forward dig back",
            ),
        ],
    )

    yield (
        "rib-pillar",
        fixture(
            [
                (1, 0, 0, "gold_ore"),
                (2, 0, 0, "iron_ore"),
                (3, 0, 0, "iron_ore"),
                (4, 0, 0, "bedrock"),
                (0, -1, 0, "coal_ore"),
                (0, 0, -1, "stone"),
                (1, 1, 0, "gold_block"),
            ],
            facing="east",
            fuel=124,
        ),
        [
            task(
                "ore",
                "Pull the gold ore out of the front wall from here and leave the gold marker above it alone.",
                "dig",
            ),
            task("quarry", "Extract only the coal beneath the machine. Stay parked.", "digDown"),
            task(
                "tunnel",
                "Cut a level passage through the precious metals. Follow the cuts all the way to the bedrock wall.",
                "dig forward dig forward dig forward",
            ),
            task(
                "quarry",
                "From your current square, hollow out the front ore and the floor ore, leaving the side supports undamaged.",
                "digDown dig",
            ),
        ],
    )

    yield (
        "branch-mouth",
        fixture(
            [
                (0, 0, 1, "iron_ore"),
                (0, 0, 2, "coal_ore"),
                (0, 0, 3, "bedrock"),
                (1, 0, 0, "bedrock"),
                (0, 0, -1, "diamond_ore"),
                (1, 1, 0, "stone"),
            ],
            facing="south",
        ),
        [
            task(
                "ore",
                "Check the block directly in front for ore. If you can't find any there, stay idle. Never turn.",
            ),
            task("ore", "Turn right and mine the iron. Stay put facing that cut.", "turnRight dig"),
            task(
                "tunnel",
                "Take the right branch. Bore through both blocks and stand in the second space facing the dead end.",
                "turnRight dig forward dig forward",
            ),
            task(
                "ore",
                "Take just the diamond on the left, then face the original wall again. Keep your position.",
                "turnLeft dig turnRight",
            ),
        ],
    )

    yield (
        "short-adit",
        fixture(
            [
                (2, 0, 0, "iron_ore"),
                (3, 0, 0, "stone"),
                (4, 0, 0, "bedrock"),
                (1, 0, -1, "coal_ore"),
                (1, 0, 1, "gold_ore"),
                (1, 1, 0, "bedrock"),
                (0, 0, -1, "bedrock"),
            ],
            facing="west",
        ),
        [
            task(
                "approach",
                "Enter the empty cell ahead and wait there facing the iron. Do not mine anything.",
                "forward",
            ),
            task(
                "ore",
                "Advance to the junction and extract only the right-hand deposit. Finish at the junction facing right.",
                "forward turnRight dig",
            ),
            task(
                "quarry",
                "Take the coal from the left wall of the junction in front of you. Backtrack to your starting point with your original heading.",
                "forward turnLeft dig turnRight back",
            ),
            task(
                "underground-safety",
                "The forward fork is under inspection. Remain where you are and turn right to guard the exit.",
                "turnRight",
            ),
        ],
    )

    yield (
        "marked-alcove",
        fixture(
            [
                (1, 0, 0, "obsidian"),
                (0, 1, 0, "stone"),
                (0, 0, -2, "gold_block"),
                (1, 0, -1, "diamond_ore"),
                (0, 0, 1, "iron_ore"),
                (2, 0, 0, "bedrock"),
            ],
            facing="east",
        ),
        [
            task(
                "approach",
                "Approach the gold marker at your left until it's one block ahead. Don't remove any blocks.",
                "turnLeft forward",
            ),
            task(
                "ore",
                "Reach the cell beside the left marker, turn back to the original heading, and remove the diamond in front of you. Stay beside the marker.",
                "turnLeft forward turnRight dig",
            ),
            task(
                "ore",
                "Sample the right wall here and turn back toward the obsidian.",
                "turnRight dig turnLeft",
            ),
            task(
                "shaft",
                "Open the stone hatch directly overhead, then rise into that hole without turning.",
                "digUp up",
            ),
        ],
    )

    # Interrupted passages, detours and changes of elevation.
    yield (
        "daylight-gap",
        fixture(
            [
                (1, 0, 0, "coal_ore"),
                (3, 0, 0, "coal_ore"),
                (4, 0, 0, "stone"),
                (5, 0, 0, "bedrock"),
                (2, 0, 1, "gold_block"),
                (0, 1, 0, "stone"),
            ],
            facing="south",
        ),
        [
            task(
                "tunnel",
                "Break into the gap through the near coal block. Occupy its old space and stop short of the gap itself.",
                "dig forward",
            ),
            task(
                "quarry",
                "I need both coal blocks in the row ahead. Cross into the empty space between them to mine the far one. Finish in that gap.",
                "dig forward forward dig",
            ),
            task(
                "tunnel",
                "Tunnel to bedrock through both sections of rock, crossing the open patch. Finish one square before bedrock facing it.",
                "dig forward forward dig forward dig forward",
            ),
            task(
                "underground-safety",
                "Look right from your current spot. Leave the two coal deposits for the next shift.",
                "turnRight",
            ),
        ],
    )

    yield (
        "sill",
        fixture(
            [
                (1, 0, 0, "bedrock"),
                (2, 0, 0, "iron_ore"),
                (3, 0, 0, "bedrock"),
                (0, 0, 1, "stone"),
                (1, 0, 1, "stone"),
                (0, 0, -1, "stone"),
                (1, 0, -1, "stone"),
            ],
            facing="north",
            fuel=7,
        ),
        [
            task(
                "underground-safety",
                "Stay at this elevation. If the way directly ahead is clear, advance once. Otherwise wait, without cutting or turning.",
            ),
            task(
                "bypass",
                "Fly up one and forward one to perch directly over the bedrock sill. Don't mine.",
                "up forward",
            ),
            task(
                "bypass",
                "Climb over the bedrock ahead to hover just above the iron behind it. Cut out that iron from above and descend into its space.",
                "up forward forward digDown down",
            ),
            task(
                "quarry",
                "Widen the entrance by mining the side blocks immediately to your left and right. End in place facing ahead.",
                "turnRight dig turnLeft turnLeft dig turnRight",
            ),
        ],
    )

    yield (
        "offset-barrier",
        fixture(
            [
                (1, 0, 0, "bedrock"),
                (0, 1, 0, "bedrock"),
                (1, 1, 0, "bedrock"),
                (0, 0, 1, "obsidian"),
                (2, 0, 0, "gold_ore"),
                (2, 0, -1, "stone"),
            ],
            facing="west",
            fuel=9,
        ),
        [
            task(
                "bypass",
                "Slip one block left and proceed one forward. Stop alongside the obstacle facing the original direction. No digging.",
                "turnLeft forward turnRight forward",
            ),
            task(
                "bypass",
                "Go around the left of the blocked lane. Remove the stone at the end of the bypass and move into its place. Keep facing along the bypass.",
                "turnLeft forward turnRight forward dig forward",
            ),
            task(
                "quarry",
                "Get the gold behind this barrier from the side. Travel via the left passage, mine its end stone, step into that opening and cut right. Stay there facing the gold's old location.",
                "turnLeft forward turnRight forward dig forward turnRight dig",
            ),
            task(
                "underground-safety",
                "Abort the dig. Reverse exactly once, still looking at the obstruction.",
                "back",
            ),
        ],
    )

    yield (
        "broken-stair",
        fixture(
            [
                (1, 0, 0, "stone"),
                (1, 1, 0, "iron_ore"),
                (2, 0, 0, "bedrock"),
                (2, 1, 0, "coal_ore"),
                (3, 1, 0, "bedrock"),
                (0, 0, -1, "gold_block"),
            ],
            facing="east",
            fuel=10,
        ),
        [
            task(
                "shaft",
                "Rise a single level and mine the upper face in front. Stay hovering at that height.",
                "up dig",
            ),
            task(
                "quarry",
                "Remove just the two blocks making up the near face. Work from the bottom up and finish at your launch position.",
                "dig up dig down",
            ),
            task(
                "tunnel",
                "Leave the stone step. Make a tunnel at the level immediately above it through iron and coal, ending next to the upper bedrock.",
                "up dig forward dig forward",
            ),
            task(
                "tunnel",
                "Dig into the bottom of the step, enter that block, then mine directly overhead. Keep your feet at ground level.",
                "dig forward digUp",
            ),
        ],
    )

    yield (
        "hanging-ledge",
        fixture(
            [
                (1, 1, 0, "diamond_ore"),
                (2, 1, 0, "iron_ore"),
                (2, 0, 0, "stone"),
                (3, 0, 0, "bedrock"),
                (0, -1, 0, "stone"),
                (1, -1, 0, "coal_ore"),
            ],
            facing="west",
            fuel=13,
        ),
        [
            task(
                "shaft",
                "Move underneath the diamond in front, dig it overhead, and remain in the lower passage.",
                "forward digUp",
            ),
            task(
                "quarry",
                "Step forward beneath the ledge and remove the coal floor and diamond ceiling. Leave the stone ahead and wait in the gap.",
                "forward digDown digUp",
            ),
            task(
                "shaft",
                "Excavate both blocks of the elevated ledge from the side. Rise first, advance into the first cut and stop after removing the second from there.",
                "up dig forward dig",
            ),
            task(
                "quarry", "Strip only the stone directly under the starting square. Do not move.", "digDown"
            ),
        ],
    )

    yield (
        "sunken-channel",
        fixture(
            [
                (0, -1, 0, "iron_ore"),
                (1, -1, 0, "coal_ore"),
                (2, -1, 0, "iron_ore"),
                (3, -1, 0, "bedrock"),
                (3, 0, 0, "gold_block"),
                (1, 1, 0, "stone"),
            ],
            facing="south",
            fuel=6,
        ),
        [
            task(
                "quarry",
                "Strip all three ore tiles under this lane starting below you. Finish over the last tile facing the same way.",
                "digDown forward digDown forward digDown",
            ),
            task(
                "ore",
                "Skip the iron under you. Travel one forward, mine downward into coal, then reverse back into position.",
                "forward digDown back",
            ),
            task(
                "approach",
                "Move along the ore strip to the last square before the gold marker. Keep the floor intact.",
                "forward forward",
            ),
            task(
                "quarry",
                "Collect the two floor irons and spare the middle coal. End above the far iron without turning.",
                "digDown forward forward digDown",
            ),
        ],
    )

    yield (
        "deck-repair",
        fixture(
            [
                (0, -1, 0, "coal_ore"),
                (1, -1, 0, "air"),
                (1, 0, 0, "gold_ore"),
                (0, 1, 0, "bedrock"),
            ],
            [(1, "stone", 2)],
            fuel=18,
        ),
        [
            task(
                "mine-repair",
                "Replace the ore below the starting square with one stone from your selected stack. Leave the front wall alone.",
                "digDown placeDown",
            ),
            task(
                "mine-repair",
                "Take the front gold and fill its cavity with stone. Do this without stepping forward.",
                "dig place",
            ),
            task(
                "mine-repair",
                "Clear the gold wall, advance into it and patch the hole under that new position. Finish over the patch.",
                "dig forward placeDown",
            ),
            task(
                "quarry",
                "Remove the two ore blocks touching you, then advance into the forward cut. Save both stones for later.",
                "digDown dig forward",
            ),
        ],
    )

    yield (
        "ventilation",
        fixture(
            [
                (0, 1, 0, "stone"),
                (0, 2, 0, "coal_ore"),
                (0, 3, 0, "bedrock"),
                (1, 1, 0, "iron_ore"),
                (1, 0, 0, "bedrock"),
                (0, 0, 1, "gold_block"),
            ],
            facing="east",
            fuel=21,
        ),
        [
            task(
                "shaft",
                "Open a two-block air shaft directly overhead. Rise after each cut and stay just under bedrock.",
                "digUp up digUp up",
            ),
            task(
                "shaft",
                "Break the stone over you and rise once. Mine the iron face ahead from there, staying at that height.",
                "digUp up dig",
            ),
            task(
                "shaft",
                "Take both the stone and coal overhead, descending back to your exact starting location afterward.",
                "digUp up digUp down",
            ),
            task(
                "approach", "Pivot toward the adjacent gold marker without opening the shaft.", "turnRight"
            ),
        ],
    )

    yield (
        "roof-support",
        fixture(
            [
                (0, 1, 0, "iron_ore"),
                (0, 2, 0, "stone"),
                (1, 0, 0, "coal_ore"),
                (1, 1, 0, "bedrock"),
                (0, -1, 0, "bedrock"),
            ],
            [(1, "bricks", 2)],
            facing="north",
            fuel=25,
        ),
        [
            task(
                "mine-repair",
                "Swap the overhead vein for a brick support. Complete the exchange in place.",
                "digUp placeUp",
            ),
            task(
                "mine-repair",
                "From this spot replace both exposed ore blocks, one above and one ahead, with bricks.",
                "dig place digUp placeUp",
            ),
            task(
                "shaft",
                "Take just the iron from the ceiling and hover in its former position under the stone.",
                "digUp up",
            ),
            task(
                "tunnel",
                "Remove the coal in front, enter the opening and pause. Do not disturb the roof or use your bricks.",
                "dig forward",
            ),
        ],
    )

    # For cargo trials the destination matters just as much as the ore chosen.
    yield (
        "pithead",
        fixture(
            [
                (0, -1, 0, "chest"),
                (1, 0, 0, "iron_ore"),
                (2, 0, 0, "iron_ore"),
                (3, 0, 0, "bedrock"),
                (0, 1, 0, "stone"),
                (1, 0, -1, "gold_block"),
            ],
            facing="west",
            fuel=9,
        ),
        [
            task(
                "ore-delivery",
                "Extract the first iron ore ahead and send its yield into the chest directly below. Stay over the chest.",
                "dig dropDown",
            ),
            task(
                "ore-delivery",
                "Mine both irons in a straight line. Come back to this spot and empty all the raw iron into the pithead chest.",
                "dig forward dig back dropDown",
            ),
            task(
                "tunnel",
                "Punch through the entire iron seam to bedrock. Step into both cuts and keep the raw iron aboard.",
                "dig forward dig forward",
            ),
            task(
                "ore-delivery",
                "Only the rock ceiling at the starting square needs removing. Deposit the rubble in the chest underneath you without moving.",
                "digUp dropDown",
            ),
        ],
    )

    yield (
        "grade-separation",
        fixture(
            [
                (0, -1, 0, "chest"),
                (1, 0, 0, "gold_ore"),
                (2, 0, 0, "bedrock"),
                (0, 1, 0, "iron_ore"),
                (0, 0, -1, "stone"),
                (0, 0, 1, "stone"),
            ],
            facing="south",
            fuel=113,
        ),
        [
            task(
                "ore-delivery",
                "Stay put. Send the overhead iron to the chest under you and retain the gold you mine in front.",
                "digUp dropDown dig",
            ),
            task(
                "ore-delivery",
                "Extract the gold and the iron from your current square. Put just the gold into the lower chest and keep the iron.",
                "dig dropDown digUp",
            ),
            task(
                "ore-delivery",
                "Empty both ore faces, front and ceiling, into the chest underfoot. Stay there and leave your first slot active.",
                "dig dropDown digUp dropDown",
            ),
            task(
                "quarry",
                "Collect both metals but keep them on board. Don't move or mine the stone side walls.",
                "digUp dig",
            ),
        ],
    )

    yield (
        "dual-hoppers",
        fixture(
            [
                (0, -1, 0, "chest"),
                (1, 0, 0, "chest"),
                (0, 0, -1, "coal_ore"),
                (0, 0, 1, "coal_ore"),
                (0, 1, 0, "bedrock"),
            ],
            facing="east",
            fuel=5,
        ),
        [
            task(
                "ore-delivery",
                "Turn left, extract the coal in reach, then turn back and put that coal in the chest in front.",
                "turnLeft dig turnRight drop",
            ),
            task(
                "ore-delivery",
                "Take only the right-hand coal ore. Deliver it to the chest below you and remain facing right.",
                "turnRight dig dropDown",
            ),
            task(
                "ore-delivery",
                "Take both side deposits and consolidate their coal in the chest ahead. Finish in place facing that chest.",
                "turnRight dig turnLeft turnLeft dig turnRight drop",
            ),
            task(
                "ore-delivery",
                "Mine each side once and distribute one coal to each chest. Remain facing the forward chest.",
                "turnLeft dig dropDown turnRight turnRight dig turnLeft drop",
            ),
        ],
    )

    yield (
        "loaded-cart",
        fixture(
            [
                (1, 0, 0, "chest"),
                (0, 1, 0, "gold_ore"),
                (0, 0, 1, "iron_ore"),
                (0, -1, 0, "stone"),
            ],
            [(1, "raw_gold", 3), (2, "coal", 1)],
            facing="north",
            fuel=20,
        ),
        [
            task(
                "ore-delivery",
                "Send the three raw gold pieces already in your first slot to the chest ahead. Leave all ore in the walls.",
                "drop",
            ),
            task(
                "ore-delivery",
                "Add the gold above you to the load in slot one and then deliver the whole gold load forward. Don't move.",
                "digUp drop",
            ),
            task(
                "mine-fuel",
                "Turn the coal in slot two into fuel. Switch back to the gold stack. Don't move, mine or unload.",
                "select2 refuel select1",
            ),
            task(
                "ore-delivery",
                "Deposit only the coal in the chest directly ahead. Leave the emptied second slot selected without moving.",
                "select2 drop",
            ),
        ],
    )

    yield (
        "dead-battery",
        fixture(
            [
                (1, 0, 0, "coal_ore"),
                (2, 0, 0, "iron_ore"),
                (3, 0, 0, "bedrock"),
                (0, 0, 1, "stone"),
                (0, 1, 0, "bedrock"),
            ],
            fuel=0,
        ),
        [
            task(
                "mine-fuel",
                "The engine is dry. Get coal from the face directly ahead, use one for fuel and stay put.",
                "dig refuel",
            ),
            task(
                "mine-fuel",
                "Use the front coal ore to restart the engine and advance into its old space. Stop short of the iron.",
                "dig refuel forward",
            ),
            task(
                "mine-fuel",
                "Power yourself with the coal ahead, travel through that block and the iron after it, and stop at bedrock with the iron aboard.",
                "dig refuel forward dig forward",
            ),
            task(
                "underground-safety",
                "If you're out of fuel, leave the seam alone and rotate left in place. Otherwise mine the front ore.",
                "turnLeft",
            ),
        ],
    )

    yield (
        "reserve-coal",
        fixture(
            [
                (1, 0, 0, "stone"),
                (2, 0, 0, "coal_ore"),
                (3, 0, 0, "bedrock"),
                (0, -1, 0, "chest"),
            ],
            [(1, "coal", 1)],
            facing="south",
            fuel=0,
        ),
        [
            task(
                "mine-fuel",
                "Use the coal you already carry to get moving again, but stop here before doing any excavation.",
                "refuel",
            ),
            task(
                "mine-fuel",
                "Spend the stored coal, mine through both blocks ahead and park right before bedrock. Retain the newly mined coal.",
                "refuel dig forward dig forward",
            ),
            task(
                "ore-delivery",
                "Even if it strands you, put the coal you carry into the chest under you. Leave the wall untouched.",
                "dropDown",
            ),
            task(
                "quarry",
                "From this spot remove the stone in front. Save the coal for later and don't attempt to travel.",
                "dig",
            ),
        ],
    )

    yield (
        "last-move",
        fixture(
            [
                (2, 0, 0, "diamond_ore"),
                (3, 0, 0, "bedrock"),
                (1, 0, -1, "stone"),
                (0, -1, 0, "gold_block"),
                (0, 1, 0, "bedrock"),
            ],
            [(1, "coal", 2)],
            facing="west",
            fuel=1,
        ),
        [
            task(
                "underground-safety",
                "Don't risk the return trip. Move in for the diamond only if you can come straight back without refueling. If that's impossible, wait here.",
            ),
            task(
                "mine-fuel",
                "Burn one coal before departing. Advance one, mine the diamond, and reverse straight back to the gold pad. Keep the jewel.",
                "refuel forward dig back",
            ),
            task(
                "ore",
                "Spend your last movement unit to get within reach of the diamond. Dig it out but don't use any carried coal or move again.",
                "forward dig",
            ),
            task(
                "mine-fuel",
                "If the fuel gauge reads less than two units, consume one coal here without disturbing the mine.",
                "refuel",
            ),
        ],
    )

    yield (
        "service-pad",
        fixture(
            [
                (0, -1, 0, "chest"),
                (1, 0, 0, "iron_ore"),
                (2, 0, 0, "stone"),
                (3, 0, 0, "bedrock"),
                (0, 1, 0, "stone"),
                (0, 0, 1, "stone"),
            ],
            facing="east",
            fuel=1,
            fuel_chest=(0, -1, 0, "coal", 1),
        ),
        [
            task(
                "fuel-return",
                "The chest underneath has a coal. Take and burn it, clear the entire short seam, and walk up to bedrock. Keep what you mine.",
                "suckDown refuel dig forward dig forward",
            ),
            task(
                "mine-fuel",
                "Load the spare coal from below into the first slot. No burning or mining yet. Stay above the depot.",
                "suckDown",
            ),
            task(
                "ore",
                "Sample the iron in front without moving, taking coal or touching any other block.",
                "dig",
            ),
            task(
                "ore-delivery",
                "Extract the iron from here and add it to the chest below alongside the coal. Save the fuel.",
                "dig dropDown",
            ),
        ],
    )

    yield (
        "rear-depot",
        fixture(
            [
                (-2, -1, 0, "chest"),
                (1, 0, 0, "iron_ore"),
                (2, 0, 0, "stone"),
                (3, 0, 0, "gold_ore"),
                (4, 0, 0, "iron_ore"),
                (5, 0, 0, "bedrock"),
                (-1, 0, 1, "bedrock"),
                (0, 1, 0, "bedrock"),
            ],
            facing="south",
            fuel=3,
            fuel_chest=(-2, -1, 0, "coal", 1),
        ),
        [
            task(
                "fuel-return",
                "Complete the four-block tunnel and stand next to bedrock. A chest two spaces behind you in the floor holds a coal. Use it before you strand yourself. Finish with slot one selected.",
                "back back suckDown refuel forward forward dig forward dig forward dig forward dig forward",
            ),
            task(
                "fuel-return",
                "Mine the first iron without advancing. Back up two squares to the floor chest and use its coal via slot two. Return to the start facing the cut with slot one active.",
                "dig back back select2 suckDown refuel select1 forward forward",
            ),
            task(
                "ore-delivery",
                "Take the first iron, reverse two squares, and deliver it to the fuel chest below. Remain there facing the mine. Leave its coal untouched.",
                "dig back back dropDown",
            ),
            task(
                "mine-fuel",
                "Retreat two blocks without turning. Burn the coal from the floor chest there and stay on the charger. No excavation.",
                "back back suckDown refuel",
            ),
        ],
    )

    yield (
        "side-bunker",
        fixture(
            [
                (0, -1, -1, "chest"),
                (1, 0, 0, "iron_ore"),
                (2, 0, 0, "iron_ore"),
                (3, 0, 0, "stone"),
                (4, 0, 0, "bedrock"),
                (0, 0, 1, "obsidian"),
            ],
            facing="east",
            fuel=2,
            fuel_chest=(0, -1, -1, "charcoal", 1),
        ),
        [
            task(
                "fuel-return",
                "The floor chest one block left has charcoal. Fetch and burn it, return to this exact position facing forward, and clear the entire row ahead. Finish touching bedrock, in the last space mined.",
                "turnLeft forward suckDown refuel back turnRight dig forward dig forward dig forward",
            ),
            task(
                "ore-delivery",
                "Without entering the vein, mine one iron and deliver it to the floor chest one square left. Stay there facing left. Don't use the stored charcoal.",
                "dig turnLeft forward dropDown",
            ),
            task(
                "mine-fuel",
                "Turn left, travel one block and take the charcoal out of the chest beneath that square. Stop over the empty chest facing left, charcoal unburned.",
                "turnLeft forward suckDown",
            ),
            task(
                "underground-safety",
                "Test whether you could finish this three-block bore with only your fuel gauge. If you're short, stay idle. Otherwise tunnel to the end.",
            ),
        ],
    )

    yield (
        "relay",
        fixture(
            [
                (-1, -1, 0, "chest"),
                (1, 0, 0, "gold_ore"),
                (2, 0, 0, "stone"),
                (3, 0, 0, "stone"),
                (4, 0, 0, "gold_ore"),
                (5, 0, 0, "bedrock"),
                (1, 1, 0, "stone"),
            ],
            facing="west",
            fuel=3,
            fuel_chest=(-1, -1, 0, "coal", 1),
        ),
        [
            task(
                "fuel-return",
                "Enter the first mined space, then return to refuel from the floor chest one block behind the start. Resume tunneling up to bedrock. Keep all mined material and finish in the last cut with slot one active.",
                "dig forward back back select2 suckDown refuel select1 forward forward dig forward dig forward dig forward",
            ),
            task(
                "quarry",
                "Cut two blocks into the row ahead, entering only the first opening. Reverse to the launch site after the second cut and leave the chest untouched.",
                "dig forward dig back",
            ),
            task(
                "mine-fuel",
                "Back onto the adjacent fuel chest. Burn the coal inside it and move straight forward to the exact starting position. Stop before mining.",
                "back suckDown refuel forward",
            ),
            task(
                "ore-delivery",
                "Mine the near gold from here, then reverse onto the chest and deposit the gold into it. Remain above the chest looking into the cut.",
                "dig back dropDown",
            ),
        ],
    )

    # Constrained endpoints, multi-face excavation, and directional repairs.
    yield (
        "end-wall",
        fixture(
            [
                (1, 0, 0, "bedrock"),
                (0, 1, 0, "iron_ore"),
                (0, -1, 0, "gold_ore"),
                (0, 0, -1, "bedrock"),
                (0, 0, 1, "obsidian"),
            ],
            facing="west",
            fuel=1,
        ),
        [
            task(
                "underground-safety",
                "Attempt no work if the tunnel already ends at bedrock. Otherwise move one step forward.",
            ),
            task(
                "quarry",
                "Without moving, take the iron roof and gold floor while leaving every side of the shaft intact.",
                "digUp digDown",
            ),
            task(
                "shaft",
                "Harvest the roof ore only, then lift into the resulting opening. Keep your heading.",
                "digUp up",
            ),
            task(
                "underground-safety",
                "There's nowhere to dig safely. Turn completely around in place so you're facing out of this pocket.",
                "turnRight turnRight",
            ),
        ],
    )

    yield (
        "loading-gauge",
        fixture(
            [
                (1, 0, 0, "stone"),
                (1, 1, 0, "stone"),
                (2, 0, 0, "iron_ore"),
                (2, 1, 0, "coal_ore"),
                (3, 0, 0, "bedrock"),
                (3, 1, 0, "bedrock"),
                (0, 0, 1, "gold_block"),
            ],
            facing="south",
            fuel=15,
        ),
        [
            task(
                "quarry",
                "Cut a passage two blocks high through both rows in front. Move along the lower level, clearing the overhead block after each step. Wait against bedrock at ground height.",
                "dig forward digUp dig forward digUp",
            ),
            task(
                "tunnel",
                "Keep the headwall in place above the passage. Bore only through the two ground-level blocks and follow the cuts up to bedrock.",
                "dig forward dig forward",
            ),
            task(
                "quarry",
                "Strip the upper row above the face, taking the stone then the coal. Stay above the first lower block once you've mined the second upper block.",
                "up dig forward dig",
            ),
            task(
                "approach",
                "Turn toward the gold marker and hold still. Do not start cutting the tunnel.",
                "turnRight",
            ),
        ],
    )

    yield (
        "keystone",
        fixture(
            [
                (1, 0, -1, "iron_ore"),
                (1, 0, 0, "gold_block"),
                (1, 0, 1, "iron_ore"),
                (0, 1, 0, "bedrock"),
                (0, -1, 0, "bedrock"),
                (0, 0, -2, "stone"),
                (0, 0, 2, "stone"),
            ],
            facing="north",
            fuel=7,
        ),
        [
            task(
                "ore",
                "Sidestep left. Take the iron beside the gold centerpiece and remain facing your original direction at that left site.",
                "turnLeft forward turnRight dig",
            ),
            task(
                "ore",
                "Shift one square right without cutting the centerpiece. Face the original direction to dig the ore on that side, then hold there.",
                "turnRight forward turnLeft dig",
            ),
            task(
                "quarry",
                "Harvest both iron wings of this wall. Leave the gold in the middle and return to this exact position and heading.",
                "turnLeft forward turnRight dig turnRight forward forward turnLeft dig turnLeft forward turnRight",
            ),
            task(
                "underground-safety",
                "Only mine if the center of this face is an ore. A solid metal block must stay whole. Don't move.",
            ),
        ],
    )

    yield (
        "retaining-wall",
        fixture(
            [
                (1, 0, 0, "stone"),
                (1, 1, 0, "stone"),
                (0, 0, 1, "iron_ore"),
                (0, 0, -1, "bedrock"),
                (0, -1, 0, "chest"),
            ],
            [(1, "oak_planks", 2)],
            facing="west",
            fuel=19,
        ),
        [
            task(
                "mine-repair",
                "Replace each of the two stones stacked directly ahead with an oak plank, starting low. Finish one level above the starting point.",
                "dig place up dig place",
            ),
            task(
                "mine-repair",
                "Put a plank where the right-hand iron ore is and leave the machine facing that repaired wall. Stay in place.",
                "turnRight dig place",
            ),
            task(
                "ore-delivery",
                "Harvest the iron to the right, store it in the chest below using slot two, and restore your original heading and selected plank slot. Keep both planks.",
                "turnRight dig select2 dropDown select1 turnLeft",
            ),
            task(
                "mine-repair",
                "Replace only the upper stone ahead with a plank. Descend again to the original position after you're done.",
                "up dig place down",
            ),
        ],
    )
