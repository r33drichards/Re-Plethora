"""Hand-authored independent fixtures, requested end states and feasibility witnesses.

Coordinates are forward, up, right. The short witness notation expands to single
CC actions followed by an explicit stop. No model or existing task generator is used.
"""
from ...contrast.common import fixture
from ...world import ACTIONS, HEADINGS

SYMBOL = dict(zip("FBUDLRXAZPHVSTGJ12C", ACTIONS[:-1], strict=True))


def sites():
    n = 0

    def site(group, family, blocks, choices, items=(), **kwargs):
        nonlocal n
        f = fixture(blocks, items, facing=HEADINGS[n * 3 % 4], **kwargs)
        # Vary the orientation across rooms, never across requests within a room.
        n += 1
        return group, family, dict(f, budget=24), [
            (goal, [SYMBOL[c] for c in code.replace(" ", "")] + ["stop"])
            for code, goal in choices
        ]

    def build(family, blocks, choices, items):
        return site("building", family, blocks, choices, items)

    yield build("panels", [(0, -1, 0, "air"), (1, 0, 1, "bricks"), (-1, 1, 0, "glass")], [
        ("P", "Close the front opening with a brick block."),
        ("2H", "Glaze the ceiling above you using slot two."),
        ("V2H1", "Brick the pit, add a skylight made of glass directly overhead, then reselect one."),
        ("LP R", "Install a brick panel on your left. Face forward again."),
    ], [(1, "bricks", 3), (2, "glass", 2)])

    yield build("footpath", [(i, -1, 0, "air") for i in range(6)] + [(6, 0, 0, "barrel")], [
        ("VFVFVFVFVFV", "Span all six holes to the barrel in spruce boards. End over the last board."),
        ("2VFVFV", "Tile the first three holes starting below you in stone from slot 2. Stay above tile three."),
        ("VF2VF1VF2V", "Pave four holes from here, alternating spruce then stone. End over stone with slot two active."),
        ("FFFFF VBBBBB", "Only the far gap needs a plank. Put spruce there and come back here."),
    ], [(1, "spruce_planks", 6), (2, "stone", 5)])

    yield build("posts", [(0, 0, -2, "obsidian"), (2, 0, 0, "barrel"), (0, -1, 1, "iron_block")], [
        ("UVUVUV", "Raise yourself atop a three block cobblestone post at this spot."),
        ("2U V", "Move up and leave a single glass block where you began. Keep glass selected."),
        ("PU P D", "Stack two cobblestones immediately in front. Return to the original altitude."),
        ("RP U2P DL1", "Build a post just to your right with cobble below glass. Finish where you began, same heading and slot."),
    ], [(1, "cobblestone", 4), (2, "glass", 3)])

    yield build("awning", [(4, 0, 0, "gold_block"), (3, 1, 1, "oak_planks"), (2, 1, -1, "barrel")], [
        ("HFHFHFH", "Extend an oak awning overhead from here to the gold, four planks. Stop facing the gold."),
        ("2H FHFH BB", "Make a three block glass roof starting overhead and reverse back home. Stay on two."),
        ("FFH F H", "Roof only the last two squares before the gold with oak. Stay there facing the marker."),
        ("RH P L", "Fit oak overhead and immediately to the right of your starting position. Keep the original heading."),
    ], [(1, "oak_planks", 5), (2, "glass", 4)])

    yield build("fork", [(0, -1, i, "air") for i in (-2, -1, 1, 2)] + [(0, 0, -3, "barrel")], [
        ("LFVFV", "Cross left to the barrel and lay sandstone below on both steps."),
        ("R2FVFV", "Face right and cross two holes laying dirt. Stop on the second with two selected."),
        ("LFVBR", "Patch only the adjacent left hole with sandstone and restore your pose."),
        ("RFVFV BBL L2FVFV", "Fill the two right holes with sandstone and the two left ones with dirt. Finish facing the barrel on dirt with slot two."),
    ], [(1, "sandstone", 3), (2, "dirt", 3)])

    yield build("repair", [(1, 0, 0, "dirt"), (1, 1, 0, "dirt"), (1, -1, 0, "dirt"), (2, 0, 0, "obsidian")], [
        ("X P", "Replace the dirt directly ahead with stone."),
        ("UX2P D", "Swap the upper dirt block for glass. Descend here keeping slot 2 active."),
        ("X F Z V", "Clear the central dirt, enter its space and replace the dirt floor there with stone."),
        ("X F A Z V H B 2P", "Rebuild the three dirt blocks ahead in stone, except for a glass middle. Finish at start with slot 2."),
    ], [(1, "stone", 3), (2, "glass", 3)])

    yield build("railing", [(i, -1, 1, "bricks") for i in range(4)] + [(4, 0, 1, "barrel")], [
        ("RPL F RPL F RPL F RPL", "Run four stone railing blocks along the brick strip on the right. Face forward beside the last."),
        ("2 RP L FFF RPL", "Place a glass block at either end of the brick strip. Finish beside its far end facing forward on slot two."),
        ("FF RPL", "Put stone on the third brick counting from here. Stay next to that brick facing forward."),
        ("RPL LP R", "Start a gateway with stone to your immediate left and right. Face forward at the end."),
    ], [(1, "stone", 4), (2, "glass", 4)])

    yield build("riser", [(2, 0, 0, "stone"), (3, 0, 0, "stone"), (3, 1, 0, "stone"), (1, 0, -1, "barrel")], [
        ("P", "Place one oak step in front to extend the stair base."),
        ("FUV FUV", "Add oak on the approach square and atop the lower stone. Stay above your second plank."),
        ("UF F U F P", "Climb onto the upper stone step and extend forward with one oak plank. Stay on top."),
        ("2H F H B", "Add two glass blocks to the ceiling above the starting cell and the one ahead. Back up with slot two selected."),
    ], [(1, "oak_planks", 3), (2, "glass", 2)])

    def mine(family, blocks, choices, **kwargs):
        return site("industry", family, blocks, choices, **kwargs)

    yield mine("pocket", [(1, 0, 0, "gold_ore"), (0, 1, 0, "iron_ore"), (0, -1, 0, "coal_ore"),
                          (0, 0, 1, "diamond_ore"), (1, 1, -1, "bedrock")], [
        ("X", "Take the gold ore alone from here."),
        ("AZ", "Extract the ceiling iron and floor coal. Leave both side walls intact."),
        ("RXL", "Recover the diamond on the right then face the gold again."),
        ("X A Z R X L", "Gather every ore within reach without moving. Restore your heading."),
    ])

    yield mine("gallery", [(i, 0, 0, "stone") for i in range(1, 6)] +
               [(3, 1, 0, "gold_ore"), (4, -1, 0, "coal_ore"), (6, 0, 0, "bedrock")], [
        ("2XFXF", "Select slot two to mine two cells into the stone. Keep two active in the second opening."),
        ("XF XF XF A BBB", "Tunnel straight to the overhead gold, extract it and reverse home."),
        ("XF XF XF XF Z", "Advance through stone until you can dig the coal below you. Take it and stay there."),
        ("XF XF XF XF XF", "Bore through the five stones to bedrock. Ignore ores above and below. End at the rock face."),
    ])

    yield mine("crosscut", [(0, 0, i, "iron_ore") for i in (-2, -1, 1, 2, 3)] + [(1, 0, -1, "obsidian")], [
        ("L XF XF", "Dig and enter both iron cells to the left."),
        ("R XF XF XF BBB L", "Excavate the three iron blocks to your right then return to the original position and heading."),
        ("L X RR X L", "From here collect one iron on each side and restore your heading."),
        ("R XF X", "Clear two iron blocks to the right. Remain in the first opening facing the third iron."),
    ])

    yield mine("vein", [(i, -1, 0, "diamond_ore") for i in (0, 1, 3, 4)] +
               [(2, -1, 0, "bedrock"), (5, 0, 0, "chest")], [
        ("Z F Z", "Work only the near pair of floor diamonds. End above the second."),
        ("FFF Z F Z G", "Send only the two distant diamonds to the chest. Finish directly facing it."),
        ("ZF ZFF ZF Z G BBBB", "Remove all four floor diamonds and unload them into the chest. Reverse to start."),
        ("FF", "Travel forward to the bedrock floor marker. Leave the seam in place."),
    ])

    yield mine("sorting", [(0, -1, 0, "chest"), (1, 0, 0, "coal_ore"), (0, 1, 0, "diamond_ore"),
                           (0, 0, -1, "chest"), (0, 1, 1, "stone")], [
        ("AJ", "Mine the diamond straight into storage below you."),
        ("X L G R", "Send the coal ahead to the left chest. Turn back afterwards."),
        ("A J X L G R", "Put the overhead diamond downstairs and the coal in the left chest. Restore your heading."),
        ("X J A L G R", "Put the overhead diamond in the left chest and the coal downstairs. Restore your heading."),
    ])

    yield mine("column", [(1, i, 0, "coal_ore") for i in range(5)] + [(1, 5, 0, "bedrock"), (0, -1, -1, "chest")], [
        ("X F A U A U A U A U", "Hollow out the whole coal pillar and stay in its highest coal cell."),
        ("U U U U X D D D D", "Remove just the top coal immediately under bedrock then come back down."),
        ("X F A B", "Extract the two lowest coals and return to your point of departure."),
        ("U X U X U X", "Collect the middle three coal blocks from outside, leaving top and bottom in place. End beside the upper cut."),
    ])

    yield mine("clearance", [(i, k, 0, "stone") for i in range(1, 4) for k in range(2)] +
               [(4, 0, 0, "obsidian"), (2, 0, -1, "diamond_ore")], [
        ("XF A XF A XF A", "Make a passage two high all the way to obsidian. Stop at ground level facing it."),
        ("U XF XF XF", "Excavate just the upper stone row. Finish inside its final cell."),
        ("XF XF L X", "Tunnel at ground level to the diamond. Mine it and stay facing the side opening."),
        ("XF A B", "Cut only a two block high doorway in the first wall. Back out."),
    ])

    def green(family, blocks, choices, **kwargs):
        return site("green", family, blocks, choices, **kwargs)

    yield green("timber", [(1, i, 0, "mangrove_log") for i in range(5)] +
                [(1, 0, 1, "mangrove_roots"), (1, 3, -1, "mangrove_log")], [
        ("U X D", "Take only the log just above the base of the mangrove. Come back down."),
        ("XF AU AU AU AU", "Remove the vertical mangrove trunk. Spare the branch and roots and end inside the top log's space."),
        ("XF A U A U A U L X", "Chop up the trunk as far as the branch. Cut the branch and end facing it, sparing the top log."),
        ("XF AU AU AU L X R A U DDDD B", "Take every mangrove log including the branch, spare the roots and return home facing forward."),
    ])

    yield green("woodlot", [(0, i, j, material) for j, material in [(-1, "oak_log"), (1, "birch_log")]
                           for i in range(3)] + [(0, -1, 0, "chest")], [
        ("L XF AU AU", "Fell the oak to your left, ending in the top cell facing left."),
        ("R XF AU AU DD B L J", "Chop only the birch. Return facing forward and deliver all birch below."),
        ("L X R J R X L J", "From here cut just the bottom log off both trunks and put both into the floor chest. Face forward."),
        ("L X UU X RR X DD X L", "Strip the top and bottom of both trunks while leaving their centers. Finish back here facing forward."),
    ])

    def patch(crop, rows):
        return [(i, -1, j, "farmland[moisture=7]") for i, j, age in rows] + [
            (i, 0, j, f"{crop}[age={age}]") for i, j, age in rows if age is not None
        ]

    yield green("carrots", patch("carrots", [(1, 0, 7), (0, -1, 7), (0, 1, 2), (-1, 0, 7)]), [
        ("XP", "Harvest and reseed the carrot directly ahead. Leave all other plants intact."),
        ("L X R", "Take only the ripe carrots on the left without replanting and restore your heading."),
        ("RR XP RR", "Pick and replant the mature carrots behind you. Resume facing forward."),
        ("XP L XP L XP LL", "Pick and replant every mature carrot around you. Restore the original heading."),
    ])

    yield green("wheat", patch("wheat", [(i, 0, age) for i, age in enumerate([7, 3, 7, 7], 1)]) +
                [(5, 1, 0, "barrel")], [
        ("X", "Cut the first wheat plant only."),
        ("U F Z F F Z F Z", "From above reap all ripe wheat, leaving empty plots. Stay above the last plot."),
        ("U FFF Z F Z V B V BBB D", "Harvest and resow the last two wheat plots. Return to the start."),
        ("X P", "Harvest and sow the nearest wheat plot from where you stand."),
    ], items=[(1, "wheat_seeds", 6)])

    yield green("sowing", patch("carrots", [(1, 0, None), (0, -1, None), (0, 1, None)]) +
                [(1, 0, 1, "barrel")], [
        ("P", "Plant a carrot on the soil just ahead."),
        ("2L P R", "Sow wheat from slot 2 only to your left. Turn back with two still selected."),
        ("R P LL P R", "Use carrots to plant both side plots and face the bare plot again."),
        ("P L2P RR P L1", "Grow a carrot in the center front plot with wheat on both sides. Reset your heading and selection."),
    ], items=[(1, "carrot", 4), (2, "wheat_seeds", 4)])

    yield green("carrots", patch("carrots", [(1, 0, 3), (2, 0, 7), (3, 0, 6), (4, 0, 7)]) +
                [(0, 1, 1, "glass")], [
        ("", "Harvest the nearest carrot if fully grown. Otherwise stay put and leave everything alone."),
        ("U FF Z", "Fly over the immature crop to the first ripe patch. Harvest from above and hover there."),
        ("U FFFF Z V", "Renew only the farthest carrot plot using its produce. Stay above it."),
        ("U FF Z V FF Z V BBBB D", "Harvest and replant both ripe patches from overhead, then return home."),
    ])

    yield green("orchard", [(i, 0, 0, kind + "_log") for i, kind in enumerate(
        ("oak", "birch", "birch", "spruce", "spruce", "oak"), 1)] + [(7, 1, 0, "gold_block")], [
        ("U F Z FFFFF Z", "Pick up only the oak logs from above. Stop over the far oak."),
        ("U FF Z F Z", "Collect just the birch from overhead and hover over the second birch opening."),
        ("U FFFF Z F Z BBBBB D", "Cut the spruce pair from above and return to launch."),
        ("XF XF XF XF XF XF", "Cut the entire mixed log row at ground level. Stay where the final oak stood."),
    ])

    def route(family, blocks, choices, **kwargs):
        return site("routes", family, blocks, choices, **kwargs)

    yield route("courier", [(0, -1, 0, "chest"), (0, 0, 1, "chest"), (4, 0, 0, "chest"),
                            (-1, 0, 0, "barrel")], [
        ("J", "Send the apples to the floor chest and hold the bread."),
        ("2RG", "Stow only bread in the right chest. Stay facing it with slot two selected."),
        ("FFFG2G1", "Deliver both food stacks to the distant chest. Stay facing it on slot one."),
        ("J2 FFF G BBB1", "Leave apples below and bread in the far chest. Come home and reset your selection."),
    ], items=[(1, "apple", 5), (2, "bread", 2)])

    yield route("pickup", [(0, 0, -1, "chest"), (0, -1, 0, "chest"), (3, 0, 0, "obsidian")], [
        ("2S", "Retrieve the loose apples in front with slot two selected. Keep them here on slot two."),
        ("SJ", "Gather the apples and stash them in the chest under you."),
        ("SLGR", "Pick up the fruit and unload to your left. Face the original direction again."),
        ("SFF", "Collect the apples, then take them up to the obsidian marker. Stay facing it."),
    ], drops=[(1, 0, 0, "apple", 4)])

    yield route("relay", [(0, 0, 1, "chest"), (0, 0, -1, "chest"), (2, -1, 1, "bricks")], [
        ("S RR S RR", "Collect both loose stacks at your nose and tail, then face forward again."),
        ("S R G R S L G L", "Pack both loose stacks into the right chest. Face forward again."),
        ("RR S R G R S L G R", "Pack both loose stacks into the left chest. Restore the starting direction."),
        ("S R G R S R G R", "Deliver the front stack to the right, the rear stack to the left. Restore your heading."),
    ], drops=[(1, 0, 0, "carrot", 3), (-1, 0, 0, "apple", 2)])

    yield route("fuel-run", [(-3, -1, 0, "chest"), (2, 0, 0, "iron_ore"), (3, 0, 0, "iron_ore"),
                             (4, 0, 0, "iron_ore"), (5, 0, 0, "bedrock")], [
        ("F X", "Mine just the first iron and wait outside the opening. Save the fuel chest behind you for later."),
        ("BBB T C", "Reach the fuel chest three behind, take and burn its coal, and stay there facing forward."),
        ("BBB T C FFFF XF XF XF", "Use the fuel chest three behind and mine through all the iron to bedrock. Park inside the last cut."),
        ("BBB T C FFFF XF XF XF BBBB", "Use the coal in the fuel chest three behind, remove every iron block through to bedrock, then reverse home."),
    ], fuel=3, fuel_chest=(-3, -1, 0, "coal", 1))

    yield route("empty-tank", [(0, -1, 0, "chest"), (0, 0, 1, "chest"), (3, 0, 0, "barrel")], [
        ("2T", "Take the coal from the fuel chest below as cargo in slot two. Keep the tank empty with two selected."),
        ("TC", "Load the coal below from the fuel chest into your tank. Stay on the chest."),
        ("TRG", "Move the unburned coal from the floor fuel chest into the right chest, ending facing right."),
        ("TC FF", "Use the fuel chest underfoot and drive straight to the barrel. Stop facing it."),
    ], fuel=0, fuel_chest=(0, -1, 0, "coal", 1))

    yield route("shortcut", [(1, 0, 0, "obsidian"), (2, 0, 0, "obsidian"), (4, 0, 0, "gold_block"),
                             (2, 0, 1, "barrel")], [
        ("U FFF D", "Go over the obsidian wall and down to face the gold on the far side."),
        ("R F L F", "Skirt right and park directly facing the barrel."),
        ("U FF", "Hover above the second obsidian block with the same heading."),
        ("L F R FFF R F R", "Pass the wall on its left at ground level, then turn your back on gold from the adjacent cell."),
    ])

    yield route("reserve", [(1, 0, 0, "chest"), (0, -1, 0, "chest"), (-4, 0, 0, "gold_block")], [
        ("G", "Deposit your entire coal supply in front, conserving the fuel already in your tank."),
        ("CJ", "Consume one coal for fuel and send the remainder to storage beneath you."),
        ("2G1C BBB", "Put all logs in the front chest, burn one coal from slot one and reverse until adjacent to gold. Keep facing forward."),
        ("B", "Use your last movement point to reverse one cell. Keep all supplies."),
    ], items=[(1, "coal", 3), (2, "oak_log", 4)], fuel=1)

    yield route("inspect", [(2, 0, 0, "barrel"), (0, 0, 2, "chest"), (0, 0, -3, "gold_block"),
                            (-2, 1, 0, "obsidian")], [
        ("RF", "Align with the right chest and approach until adjacent."),
        ("F RR", "Walk to the barrel then turn to face home without coming back."),
        ("LFF", "Go to the gold marker on your left. Face it from one block away."),
        ("RR U F", "Approach the elevated obsidian behind the launch point and face it at its height, one cell away."),
    ])
