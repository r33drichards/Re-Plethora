"""Construction contrasts. Each site has four independent requests on identical hardware.

Block coordinates are forward, up, right from the turtle's initial pose. Short
paths specify feasibility witnesses only. No model sees a path or family label.
"""

from .common import fixture

_ACTIONS = {
    "F": "forward",
    "B": "back",
    "U": "up",
    "D": "down",
    "L": "turnLeft",
    "R": "turnRight",
    "P": "place",
    "V": "placeDown",
    "T": "placeUp",
    "X": "dig",
    "Z": "digDown",
    "Y": "digUp",
    "1": "select1",
    "2": "select2",
    "C": "refuel",
}


def _site(name, facing, supplies, blocks, goals, fuel=60):
    items = [(i, material, count) for i, (material, count) in enumerate(supplies, 1)]
    world = fixture(blocks, items, facing=facing, fuel=fuel)
    tasks = [
        (family, text, [_ACTIONS[a] for a in path if a != " "] + ["stop"]) for family, text, path in goals
    ]
    return name, world, tasks


def sites():
    # Straight spans and their alternatives. The turtle can travel over air.
    yield _site(
        "quarry",
        "west",
        [("oak_planks", 4)],
        [(f, -1, 0, "air") for f in range(4)] + [(4, 0, 0, "gold_block"), (1, 0, -1, "stone")],
        [
            (
                "bridge",
                "Bridge the four holes in a level line toward the gold block. Begin under yourself and park above the final plank.",
                "V FV FV FV",
            ),
            (
                "stairs",
                "Give me four rising oak steps toward the marker. Start beneath you and gain one block of height per step. Hover over the top one.",
                "V UFV UFV UFV",
            ),
            (
                "column",
                "Ignore the missing floor. Stack the four planks vertically one space ahead starting at your height. Finish alongside the top plank.",
                "P UP UP UP",
            ),
            (
                "repair",
                "Replace the stone diagonally ahead on the left with oak. Stay by the repaired block facing left.",
                "FLXP",
            ),
        ],
    )

    yield _site(
        "split-deck",
        "south",
        [("bricks", 2), ("glass", 2)],
        [
            (0, -1, 0, "air"),
            (1, -1, 0, "stone"),
            (2, -1, 0, "air"),
            (3, -1, 0, "stone"),
            (2, 0, 1, "gold_block"),
        ],
        [
            (
                "repair",
                "Fill both floor gaps with brick, skipping the stone between them. Stop over the second repair facing forward.",
                "V FFV",
            ),
            (
                "bridge",
                "I want two skylights in this stone path. Use glass from slot two to fill the holes here and two ahead. Stay over the latter with glass selected.",
                "2V FFV",
            ),
            (
                "repair",
                "Move across the stone tile to the hole two spaces ahead and put a brick below you there. Leave the near opening alone.",
                "FFV",
            ),
            (
                "wall",
                "Build a two-block brick barrier in the cell just ahead, from your height upward. Wait beside its upper block.",
                "PUP",
            ),
        ],
    )

    yield _site(
        "fork",
        "east",
        [("spruce_planks", 3)],
        [(0, -1, 0, "air"), (1, -1, 0, "air"), (1, -1, 1, "air"), (1, -1, -1, "air"), (2, 0, 0, "bedrock")],
        [
            (
                "bridge",
                "Lay a level spruce path below you, then below the next spot ahead, then around the right corner. Face right over your last plank.",
                "V FV RFV",
            ),
            (
                "bridge",
                "Deck the three holes from here to the left branch. Go straight for one, then turn left for one. Stay looking left at that end.",
                "V FV LFV",
            ),
            (
                "bridge",
                "Leave the starting hole open. Move ahead, cover the center of the fork and both side holes, then come back to the center facing the bedrock.",
                "FV RFV BBV FL",
            ),
            (
                "column",
                "Put a single plank at eye level beside you on the right. Don't travel or turn back.",
                "RP",
            ),
        ],
    )

    yield _site(
        "low-tunnel",
        "north",
        [("cobblestone", 3), ("oak_planks", 1)],
        [(f, -1, 0, "air") for f in range(3)]
        + [(0, 1, 0, "stone"), (1, 1, 0, "bedrock"), (2, 1, 0, "bedrock")],
        [
            (
                "bridge",
                "Cross under the low roof using all your cobblestone for a flat floor. Start here and end directly over its far edge.",
                "V FV FV",
            ),
            (
                "repair",
                "Change the ceiling block directly overhead to oak. Stay still and keep slot two selected.",
                "2YT",
            ),
            (
                "repair",
                "Carve out only the headroom directly over you. Keep the recovered block and your original position.",
                "Y",
            ),
            (
                "bridge",
                "Seal the first and last holes in this line with cobblestone. Leave the middle open and park at the far hole.",
                "V FFV",
            ),
        ],
    )

    yield _site(
        "outcrop",
        "west",
        [("sandstone", 3)],
        [
            (0, -1, 0, "air"),
            (1, -1, 0, "air"),
            (1, 0, 0, "stone"),
            (2, -1, 0, "air"),
            (2, 0, 0, "stone"),
            (2, 1, 0, "stone"),
        ],
        [
            (
                "stairs",
                "Install three sandstone treads against the outcrop, starting one below your current height. Follow the rocks upward, replacing their top blocks where necessary. End directly above the last tread.",
                "V X UFV X UFV",
            ),
            (
                "column",
                "Don't demolish anything. Rise above the first rock and build a three-block sandstone extension on it. Remain next to the top.",
                "UP UP UP",
            ),
            (
                "repair",
                "Exchange the first stone at your height for sandstone without leaving this spot.",
                "XP",
            ),
            (
                "bridge",
                "Clear just the stone at travel height in each of the next two spaces. Install a level floor of sandstone from under your starting point through both spaces and end over its far tile.",
                "V XFV XFV",
            ),
        ],
    )

    yield _site(
        "alternating",
        "south",
        [("oak_planks", 2), ("spruce_planks", 2)],
        [(f, -1, 0, "air") for f in range(4)]
        + [(0, 0, -1, "gold_block"), (2, 0, 1, "stone"), (3, 0, 1, "stone")],
        [
            (
                "bridge",
                "Make a flat alternating deck of oak, spruce, oak, spruce. The first block belongs beneath you and the others straight ahead. End above the last with slot two active.",
                "V F2V F1V F2V",
            ),
            (
                "stairs",
                "Climb forward on four new steps beginning below you. Use spruce for the bottom two and oak for the upper pair. Remain above the highest step with oak selected.",
                "2V UFV UF1V UFV",
            ),
            (
                "column",
                "Raise a two-block post of spruce directly in front. Keep slot two active and stay level with its top.",
                "2P UP",
            ),
            (
                "wall",
                "Place your two oak planks side by side, one straight ahead and one immediately to its right. Finish a step to the right of your start, facing the new wall.",
                "P RFLP",
            ),
        ],
    )

    yield _site(
        "sill",
        "east",
        [("glass", 2), ("bricks", 1)],
        [
            (1, 0, 0, "bricks"),
            (1, 0, 1, "bricks"),
            (1, 1, -1, "stone"),
            (1, 1, 2, "stone"),
            (0, -1, 0, "stone"),
        ],
        [
            (
                "window",
                "Glaze the two openings above the brick sill. Start with the near opening straight ahead and finish one higher and one to your right, facing the second pane.",
                "UP RFLP",
            ),
            (
                "repair",
                "Replace the brick directly ahead with glass at floor level. Stay on this tile.",
                "XP",
            ),
            (
                "wall",
                "Extend the bottom row of bricks one block left. Use slot two and stay there facing the new brick, still on slot two.",
                "2LFRP",
            ),
            (
                "window",
                "Put one glass block above the brick straight in front, then come back down to where you began.",
                "UPD",
            ),
        ],
    )

    yield _site(
        "arch",
        "north",
        [("bricks", 3), ("glass", 1)],
        [(1, y, r, "bricks") for r in (-1, 1) for y in (0, 1)] + [(0, -1, 0, "air"), (1, -1, 0, "stone")],
        [
            (
                "arch",
                "Join the tops of the two brick piers with a three-block brick crossbar two levels up. Leave the passage open and end two levels above your start facing forward.",
                "UU P LFRP RFFLP LFR",
            ),
            (
                "window",
                "Keep the doorway clear at ground level. Set glass from slot two between the piers one level up and hover next to it, glass selected.",
                "2UP",
            ),
            (
                "wall",
                "Close the entire opening between the supports with a solid three-high brick column. Stop level with the highest brick.",
                "P UP UP",
            ),
            (
                "repair",
                "Just patch the floor under the turtle with one brick. Preserve the archway and remain in place.",
                "V",
            ),
        ],
    )

    yield _site(
        "braced-post",
        "west",
        [("polished_andesite", 3)],
        [
            (1, -1, 0, "cobblestone"),
            (1, 2, 1, "stone"),
            (1, 2, -1, "stone"),
            (0, 3, 0, "bedrock"),
            (0, -1, 0, "bricks"),
        ],
        [
            (
                "column",
                "Use every selected block for a vertical post ahead, from ground level to the gap between the two stone braces. Wait opposite the top.",
                "P UP UP",
            ),
            (
                "wall",
                "Only fill the opening between the braces. Go up twice, place one andesite there and return to your original position.",
                "UUPDD",
            ),
            (
                "wall",
                "I need three blocks in a horizontal row at your height, centered one step in front. Finish at the left end facing the wall.",
                "P RFLP LFFRP",
            ),
            (
                "column",
                "Turn around and stack three andesite blocks immediately behind your starting position. Stay facing the post level with its top.",
                "RR P UP UP",
            ),
        ],
    )

    yield _site(
        "inlay",
        "south",
        [("glass", 2), ("bricks", 1)],
        [
            (0, -1, 0, "stone"),
            (1, -1, 0, "cobblestone"),
            (2, -1, 0, "stone"),
            (1, 0, -1, "bedrock"),
            (1, 0, 1, "bedrock"),
        ],
        [
            (
                "repair",
                "Swap only the two stone floor tiles for glass, leaving the cobble between them intact. End two steps forward, still on slot one.",
                "ZV FFZV",
            ),
            (
                "repair",
                "Install a brick in place of the cobblestone one step ahead under the passage. Stay over the repair with slot two selected.",
                "F2ZV",
            ),
            (
                "window",
                "Close the open passage directly in front with two glass blocks stacked vertically. Finish one level higher facing the upper block.",
                "PUP",
            ),
            (
                "repair",
                "Pull up the first paving stone underneath you without replacing it. Stay where you are and retain the drop.",
                "Z",
            ),
        ],
    )

    # Vertical tasks use underside, top faces, and walls with preserved openings.
    yield _site(
        "canopy",
        "west",
        [("spruce_planks", 3), ("glass", 1)],
        [
            (0, 1, -1, "spruce_planks"),
            (1, 1, -1, "spruce_planks"),
            (2, 1, -1, "spruce_planks"),
            (2, 1, 1, "spruce_planks"),
            (0, -1, 0, "air"),
            (0, -1, 1, "air"),
        ],
        [
            (
                "ceiling",
                "Extend the wooden roof in a straight row over your head and the next two spaces. Finish under the last new roof block.",
                "T FT FT",
            ),
            (
                "ceiling",
                "Make a skylight roof with spruce overhead, glass over the next cell and spruce over the third. Stay two spaces ahead on slot one.",
                "T F2T F1T",
            ),
            (
                "window",
                "Add just a glass skylight above this spot, leaving the planks alone and slot two selected.",
                "2T",
            ),
            (
                "bridge",
                "Use two spruce planks for the pair of holes below you and on your right. End facing right above the second one. Ignore the roof.",
                "V RFV",
            ),
        ],
    )

    yield _site(
        "lintel",
        "east",
        [("bricks", 2)],
        [(1, 0, -1, "stone"), (1, 0, 1, "stone"), (1, 1, 0, "cobblestone"), (0, -1, 0, "gold_block")],
        [
            (
                "repair",
                "The block above the doorway needs replacing. Fit a brick in place of the cobble and return down to the gold tile.",
                "UXPD",
            ),
            (
                "repair",
                "Remove the cobblestone over the passage from directly beneath it. Keep the opening clear and stop in the doorway.",
                "FY",
            ),
            (
                "arch",
                "Put one brick on each stone post alongside the existing lintel. Finish above the gold marker one level higher than you started, facing the lintel.",
                "U LFRP RFFLP LFR",
            ),
            ("wall", "Close the doorway directly ahead at ground level with one brick. Stay put.", "P"),
        ],
    )

    yield _site(
        "tiled-corner",
        "north",
        [("sandstone", 3)],
        [
            (0, -1, 0, "bricks"),
            (0, -1, 1, "air"),
            (1, -1, 0, "air"),
            (1, -1, 1, "air"),
            (2, 0, 0, "gold_block"),
        ],
        [
            (
                "platform",
                "Complete the two by two floor around this brick corner. Fill the three missing tiles forward and to your right. Finish above the brick again in the original orientation.",
                "FV RFV RFV RFR",
            ),
            (
                "bridge",
                "Patch the two gaps ahead of the brick and its right-hand neighbor. Stop over the farther right patch looking right.",
                "FV RFV",
            ),
            (
                "repair",
                "Use a single block to repair just the floor immediately to your right. End above it looking away from the brick.",
                "RFV",
            ),
            (
                "wall",
                "Build an L at turtle height with sandstone. Put a block ahead, another diagonally ahead to the right and one directly to your right. End at the starting spot looking right.",
                "P RFLP LFRRP",
            ),
        ],
    )

    yield _site(
        "square-pit",
        "south",
        [("cobblestone", 4), ("oak_planks", 2)],
        [(f, -1, r, "air") for f in (0, 1) for r in (-1, 0)] + [(2, 0, -1, "obsidian")],
        [
            (
                "platform",
                "Cover the entire square pit with cobblestone. Its near right corner is beneath you. Return to that corner, facing forward.",
                "V FV LFV LFV LFL",
            ),
            (
                "bridge",
                "Set a narrow oak walkway straight under you and one ahead. Leave the left lane open. Stay over the second plank with slot two active.",
                "2V FV",
            ),
            (
                "stairs",
                "Start an ascending stone stairway at the bottom right of the square directly below you. Climb forward for one tread, turn left and climb for two more. Stay over the last stair facing left.",
                "V UFV LUFV UFV",
            ),
            (
                "platform",
                "Fill only the two holes to your left, near and far, with cobble. Finish one forward and one left looking in your original direction.",
                "LFV RFV",
            ),
        ],
    )

    yield _site(
        "boxed-in",
        "east",
        [("glass", 1), ("bricks", 2)],
        [
            (1, 0, 0, "stone"),
            (0, 0, -1, "bedrock"),
            (0, 0, 1, "obsidian"),
            (-1, 0, 0, "stone"),
            (0, -1, 0, "air"),
            (1, -1, 0, "stone"),
        ],
        [
            (
                "window",
                "Open a view through the front wall by replacing the stone straight ahead with glass. Remain here facing forward.",
                "XP",
            ),
            (
                "repair",
                "Use brick from slot two to fill the hole under you and cap the opening overhead. Remain inside and leave slot two active.",
                "2VT",
            ),
            (
                "window",
                "Make a rear window only. Turn around and replace the stone behind you with glass. Finish looking through it.",
                "RRXP",
            ),
            (
                "column",
                "Ascend out of this box and add both bricks on top of the wall directly ahead. Finish beside the upper brick with the second slot selected.",
                "2UP UP",
            ),
        ],
    )

    yield _site(
        "service-duct",
        "north",
        [("stone", 3), ("glass", 1)],
        [(0, 1, 0, "stone"), (2, 1, 0, "stone"), (2, 0, 0, "cobblestone"), (1, -1, 0, "air")],
        [
            (
                "ceiling",
                "The ceiling is missing a stone one block ahead. Patch that gap and wait beneath the repair.",
                "FT",
            ),
            (
                "window",
                "Select glass and move one forward, fit glass in the roof gap, and leave the floor open. Keep glass selected and stay there.",
                "2FT",
            ),
            (
                "repair",
                "Fill the floor and ceiling gaps in the next cell with stone. Return to your starting position under the intact roof.",
                "FVTB",
            ),
            (
                "repair",
                "Use the two open spaces as a crawlway. Remove the cobble at the far end and enter its space without changing the floor or roof.",
                "FXF",
            ),
        ],
    )

    yield _site(
        "crossbeam",
        "south",
        [("oak_planks", 3)],
        [
            (0, 1, 0, "cobblestone"),
            (0, 1, 2, "oak_planks"),
            (0, 1, -2, "oak_planks"),
            (0, -1, 0, "cobblestone"),
            (1, 0, 0, "bedrock"),
        ],
        [
            (
                "ceiling",
                "Complete the oak beam overhead from left to right. Replace the cobble at its center and add one plank either side. End at the center facing the bedrock.",
                "YT LFT BB T FR",
            ),
            (
                "ceiling",
                "Keep the overhead cobble as a keystone. Fill the gap on either side with oak. Come back beneath the keystone in the original orientation.",
                "RFT BBT FL",
            ),
            ("repair", "Replace only the cobblestone below you with oak without moving.", "ZV"),
            (
                "ceiling",
                "Remove the center block of the overhead beam. Retain the material and stay beneath the opening.",
                "Y",
            ),
        ],
    )

    yield _site(
        "mirror",
        "west",
        [("bricks", 2), ("glass", 2)],
        [
            (1, 0, -1, "bricks"),
            (1, 1, -1, "glass"),
            (1, -1, 0, "stone"),
            (1, -1, 1, "stone"),
            (0, 0, -1, "bedrock"),
        ],
        [
            (
                "window",
                "Copy the post ahead on your left into the empty spot ahead on your right. Brick at eye level, glass above it. Stay beside the glass facing forward with slot two active.",
                "RFLP U2P",
            ),
            (
                "window",
                "Fill only the middle column of the facade with glass, two blocks high starting directly in front. Park level with the upper pane with slot two selected.",
                "2PUP",
            ),
            (
                "wall",
                "Continue the bottom row of bricks through the center and right, without adding glass. Finish beside the right end facing forward.",
                "P RFLP",
            ),
            (
                "window",
                "Invert the pattern in the center bay only. Put glass directly ahead and brick over it. Return to your start with slot one selected.",
                "2P U1P D",
            ),
        ],
    )

    yield _site(
        "cracked-spire",
        "north",
        [("polished_andesite", 2), ("glass", 1)],
        [
            (1, 0, 0, "cobblestone"),
            (1, 2, 0, "dirt"),
            (1, 3, 0, "bedrock"),
            (0, -1, 0, "air"),
            (0, 0, 1, "gold_block"),
        ],
        [
            (
                "repair",
                "Patch the empty tier in front with andesite and replace the dirt tier above it with another. Stop next to the upper repair.",
                "UP UXP",
            ),
            (
                "window",
                "Fill the missing middle tier with glass from slot two. Hover beside the pane with that slot active. Spare the dirt.",
                "U2P",
            ),
            (
                "repair",
                "Renew the foot of the tower by substituting andesite for cobblestone. Leave the upper tiers unchanged. Stay still.",
                "XP",
            ),
            (
                "repair",
                "Remove only the dirt below the bedrock cap. Bring it back down to your starting height without changing the rest of the structure.",
                "UUXDD",
            ),
        ],
    )

    yield _site(
        "warehouse",
        "east",
        [("bricks", 2), ("oak_planks", 3)],
        [
            (0, -1, 0, "chest"),
            (0, 1, 0, "bricks"),
            (1, -1, 0, "air"),
            (2, -1, 0, "air"),
            (3, -1, 0, "air"),
            (4, 0, 0, "stone"),
        ],
        [
            (
                "bridge",
                "From the chest, lay an oak floor over the next three spaces. Leave the chest exposed and stop just short of the stone with slot two active.",
                "2 FV FV FV",
            ),
            (
                "wall",
                "Stand on the chest and put a brick directly in front. Use only one and leave the floor open.",
                "P",
            ),
            (
                "bridge",
                "Pave only the first two gaps beyond the chest with bricks, leaving the last gap for later. Stop above the second brick.",
                "FV FV",
            ),
            (
                "stairs",
                "Make an oak staircase over the three openings in front, bottom step over the first opening at floor level. Rise one per subsequent step. Stay above the last, heading unchanged, slot two selected.",
                "F2V UFV UFV",
            ),
        ],
    )

    # Routing, landmarks, fuel and preserving existing work.
    yield _site(
        "gold-turn",
        "south",
        [("oak_planks", 3)],
        [
            (0, -1, 0, "air"),
            (0, -1, -1, "air"),
            (0, -1, -2, "air"),
            (0, 0, -3, "gold_block"),
            (1, 0, 0, "bedrock"),
            (0, 0, 1, "stone"),
        ],
        [
            (
                "bridge",
                "Face the gold marker. Bridge straight toward it starting below yourself. Use every plank and finish over the last facing the gold.",
                "LV FV FV",
            ),
            (
                "stairs",
                "Turn left and climb two levels on three new wooden steps, the first below your starting position. Finish on the highest step facing the marker's direction.",
                "LV UFV UFV",
            ),
            (
                "repair",
                "Remove the stone on your right, set oak in its place, and face the bedrock again. No travel.",
                "RXPL",
            ),
            (
                "wall",
                "Build a three-high divider directly to your left, starting at turtle height. Step up between placements and finish facing left beside the top block.",
                "LP UP UP",
            ),
        ],
    )

    yield _site(
        "reverse-run",
        "east",
        [("sandstone", 3)],
        [
            (0, -1, 0, "air"),
            (-1, -1, 0, "air"),
            (-2, -1, 0, "air"),
            (-3, 0, 0, "gold_block"),
            (0, 1, 0, "obsidian"),
        ],
        [
            (
                "bridge",
                "Back up as you lay the three floor tiles, starting below you. Stop above the last one with the gold block behind you.",
                "V BV BV",
            ),
            (
                "bridge",
                "Spin around toward the gold. Lay the selected stack in a flat strip underfoot as you advance. Finish adjacent to the marker looking at it.",
                "RRV FV FV",
            ),
            (
                "bridge",
                "Keep this opening empty. Fill the two holes behind you with sandstone, and return above the opening facing your original direction.",
                "BV BV FF",
            ),
            (
                "column",
                "Place a single sandstone block directly ahead at your own height and stay put. Save two.",
                "P",
            ),
        ],
    )

    yield _site(
        "detour",
        "north",
        [("bricks", 2), ("glass", 1)],
        [
            (1, 0, 0, "bedrock"),
            (1, 1, 0, "bedrock"),
            (2, -1, 0, "air"),
            (2, -1, 1, "air"),
            (0, 0, -1, "obsidian"),
            (0, 1, 0, "bedrock"),
            (2, 0, -1, "gold_block"),
        ],
        [
            (
                "bridge",
                "Go around the obstruction on its right to patch the two holes two rows ahead with bricks. Finish behind the obstruction facing the gold on your left.",
                "RFL FFV LFV",
            ),
            (
                "window",
                "Beside the obstruction on its right, put glass at ground level. Finish a step right of where you began, facing forward with slot two selected.",
                "2RFLP",
            ),
            (
                "wall",
                "Widen the barrier with a two-high brick post on its right. Stay facing the top brick a step to your right and one higher.",
                "RFLP UP",
            ),
            (
                "repair",
                "Replace no blocks. Set a brick only in the floor hole directly beyond the barrier. Bypass on the right and finish over the repair facing your original direction.",
                "RFL FF LFVR",
            ),
        ],
    )

    yield _site(
        "counterweight",
        "west",
        [("cobblestone", 4), ("coal", 1)],
        [(f, -1, 0, "air") for f in range(4)] + [(4, 0, 0, "bedrock"), (0, -1, 1, "stone")],
        [
            (
                "bridge",
                "Burn the coal now and switch back to slot one. Cover all four holes in a straight level row starting under you, and finish facing the bedrock at close range.",
                "2C1 V FV FV FV",
            ),
            (
                "bridge",
                "Use no coal. Lay two level cobble tiles starting under you, moving just once. Wait over the second tile.",
                "V FV",
            ),
            (
                "column",
                "Raise a post four high on the next cell, bottom at turtle height. Refuel once first, restore the first slot, and end beside its highest stone.",
                "2C1 P UP UP UP",
            ),
            (
                "repair",
                "We have just enough fuel for one move. Leave the coal alone, move straight ahead once and patch the gap below your new position. Stay there.",
                "FV",
            ),
        ],
        fuel=1,
    )

    yield _site(
        "dry-dock",
        "south",
        [("bricks", 2), ("charcoal", 1)],
        [
            (0, -1, 0, "air"),
            (1, -1, 0, "air"),
            (0, 1, 0, "stone"),
            (0, 0, -1, "bricks"),
            (1, 0, 1, "obsidian"),
        ],
        [
            (
                "repair",
                "Patch this hole with one brick while the fuel tank is empty. Stay on slot one and don't burn the charcoal.",
                "V",
            ),
            (
                "bridge",
                "Refuel from slot two and return to the first slot. Put bricks below you and the next cell forward. End above the second brick.",
                "2C1 V FV",
            ),
            (
                "wall",
                "Make a barrier across the front of your berth using one brick right ahead at turtle height. Remain stationary and keep the charcoal.",
                "P",
            ),
            (
                "repair",
                "Trade the stone overhead for brick without moving or changing slots. Keep the mined material.",
                "YT",
            ),
        ],
        fuel=0,
    )

    yield _site(
        "offset-window",
        "east",
        [("glass", 2), ("oak_planks", 1)],
        [
            (1, 0, 0, "obsidian"),
            (1, 0, 1, "oak_planks"),
            (1, 0, -1, "oak_planks"),
            (1, 1, 0, "bricks"),
            (1, 1, 2, "stone"),
            (1, 1, -2, "stone"),
            (0, -1, 0, "glass"),
        ],
        [
            (
                "window",
                "Fit glass above both oak boards, one pane on each side of the center brick. End one level up right in front of the brick, facing it.",
                "U LFRP RFFLP LFR",
            ),
            (
                "window",
                "Glaze only the bay on your left over the oak. Stay one left and one up, facing forward.",
                "LFRUP",
            ),
            (
                "window",
                "I need a window over the plank to the right. Put one glass block there, then come back down to the starting place and heading.",
                "RFLUP D LFR",
            ),
            (
                "repair",
                "Replace the brick over the obsidian with oak from the second slot. Keep the plank slot active and return to the original position.",
                "2UXPD",
            ),
        ],
    )

    yield _site(
        "stair-gap",
        "north",
        [("oak_planks", 2)],
        [(0, -1, 0, "oak_planks"), (2, 1, 0, "oak_planks"), (4, 3, 0, "oak_planks"), (2, 0, 0, "stone")],
        [
            (
                "stairs",
                "Two treads are missing between the three existing oak steps. Complete the regular rise of one per step ahead. Finish directly over the fifth tread.",
                "UFV UF UFV UF",
            ),
            (
                "stairs",
                "Make just the next step of this staircase. Place a plank ahead at your current height and do not climb.",
                "P",
            ),
            (
                "stairs",
                "Leave the bottom gap for later. Install the missing tread three spaces forward and two higher, finishing above your addition facing forward.",
                "UUU FFFV",
            ),
            (
                "column",
                "Stack the two planks just ahead at your level and one higher. Stand alongside the top plank, not on it.",
                "P UP",
            ),
        ],
    )

    yield _site(
        "mosaic",
        "west",
        [("bricks", 2), ("polished_andesite", 2)],
        [
            (0, -1, 0, "air"),
            (0, -1, 1, "air"),
            (1, -1, 1, "air"),
            (1, -1, 0, "air"),
            (1, 0, -1, "gold_block"),
        ],
        [
            (
                "platform",
                "Tile the two by two hole forward and right in a checkerboard. Put brick under the start and the opposite corner. Use andesite elsewhere. Return home facing forward with slot one active.",
                "V F2V RF1V RF2V RF R1",
            ),
            (
                "platform",
                "Fill the near row beneath you and to the right with andesite. Use brick for the row in front. End one forward facing your initial direction with brick selected.",
                "2V RFV LF1V LFV R",
            ),
            (
                "repair",
                "Cover only the two diagonal corners under you and diagonally forward right with brick. Finish over the second facing right.",
                "V FRFV",
            ),
            (
                "bridge",
                "Run a straight strip of andesite below you and one block forward. Leave the right holes empty and park over the second tile with slot two active.",
                "2V FV",
            ),
        ],
    )

    yield _site(
        "ore-window",
        "south",
        [("bricks", 1), ("glass", 1)],
        [
            (1, 0, 0, "iron_ore"),
            (1, 1, 0, "stone"),
            (1, 0, -1, "obsidian"),
            (1, 0, 1, "stone"),
            (0, -1, 0, "chest"),
            (0, 1, 1, "gold_block"),
        ],
        [
            (
                "repair",
                "Mine the iron ahead and seal the hole with your brick. Keep the raw iron. Stay here with the first slot active.",
                "XP",
            ),
            (
                "window",
                "Extract the iron and install glass in the opening. Remain at your station over the chest with slot two selected.",
                "X2P",
            ),
            (
                "window",
                "Keep the iron in the wall. Glaze the spot directly above it instead, collecting the stone. End one up beside the new glass with the second slot selected.",
                "U X2P",
            ),
            (
                "repair",
                "Patch just the stone immediately to the right of the iron with brick. Finish facing the patch one cell to your right.",
                "RFLXP",
            ),
        ],
    )

    yield _site(
        "gatehouse",
        "east",
        [("cobblestone", 3), ("glass", 1)],
        [
            (1, 0, 0, "bricks"),
            (1, 1, 0, "bricks"),
            (1, 2, 0, "gold_block"),
            (1, 0, 1, "bedrock"),
            (1, 0, -1, "bedrock"),
            (1, -1, 0, "stone"),
            (2, -1, 0, "air"),
        ],
        [
            (
                "repair",
                "Remove both stacked bricks in front, leaving the gold lintel intact. Stand back in your starting position holding the salvage, slot one selected.",
                "X UX D",
            ),
            (
                "window",
                "Cut a peephole through just the upper brick and fit glass from the second slot. Leave that slot selected and stop opposite the window.",
                "U X2P",
            ),
            (
                "bridge",
                "Open a one-high passage through the bottom brick and go through it. Patch the floor hole beyond with cobblestone and remain above it facing the same direction.",
                "X FFV",
            ),
            (
                "wall",
                "Rebuild both courses of the brick gate in cobblestone, leaving the marker overhead. Finish beside the upper course with the spare cobble selected.",
                "XP UXP",
            ),
        ],
    )
