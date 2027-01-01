"""Forestry and field work. Coordinates are in the turtle's initial frame.

Each tuple of four requests shares the same site, stock and fuel. Compact action
strings below are independent witnesses for building and checking targets.
"""

from .common import fixture

_ACTIONS = {
    "F": "forward", "B": "back", "U": "up", "D": "down",
    "L": "turnLeft", "R": "turnRight",
    "X": "dig", "A": "digUp", "V": "digDown",
    "P": "place", "H": "placeUp", "Q": "placeDown",
    "T": "dropDown", "G": "drop", "1": "select1", "2": "select2",
}


def request(family, prompt, witness):
    return family, prompt, [_ACTIONS[a] for a in witness] + ["stop"]


def trunk(wood, height, forward=1, right=0, base=0):
    return [(forward, i, right, wood + "_log") for i in range(base, base + height)] + [
        (forward, base + height, right, wood + "_leaves[persistent=true]")
    ]


def crop(kind, age, forward=1, right=0):
    blocks = [(forward, -1, right, "farmland[moisture=7]")]
    if age is not None:
        blocks.append((forward, 0, right, f"{kind}[age={age}]"))
    return blocks


def sites():
    q = request
    bin_below = (0, -1, 0, "chest")

    yield "oak-wharf", fixture(
        [*trunk("oak", 4), bin_below, (1, 0, 1, "barrel")], facing="west", fuel=12
    ), [
        q("tree", "Strip the four oak logs directly ahead from the ground up. Keep them and hover at the top cut, just under leaf height.", "XUXUXUX"),
        q("timber", "Fell this oak without cutting foliage. Return to your original height and unload every log into the chest beneath you.", "XUXUXUXDDDT"),
        q("prune", "Leave the lowest three sections intact. Go straight up beside the oak and take just the log under its crown. Wait there.", "UUUX"),
        q("tree", "Remove the lowest oak block only and step into its footprint. Carry the log with you.", "XF"),
    ]

    yield "birch-fork", fixture(
        [*trunk("birch", 3), (1, 2, 1, "birch_log"), (1, 2, -1, "birch_log"), bin_below],
        facing="east", fuel=9
    ), [
        q("tree", "Take the upright birch stem from bottom to top and stop at its highest cut. Both side branches have to stay.", "XUXUX"),
        q("prune", "Rise two, take the central log, then enter that gap. Remove both side logs from there and finish facing your original direction. Keep all three.", "UUXFLXRRXL"),
        q("timber", "Supply two birch logs from the bottom of the stem to the box under the starting square. Come back down to do the delivery.", "XUXDT"),
        q("prune", "Thin the fork on its right side only. Rise two blocks, sidestep right by one, face forward again and cut that branch. Stay put afterward.", "UURFLX"),
    ]

    yield "paired-trunks", fixture(
        [*trunk("spruce", 3), *trunk("oak", 2, 0, -1), (0, -1, 1, "air")],
        facing="south", fuel=82
    ), [
        q("tree", "Face left and harvest the shorter oak, climbing from its base to its last log. Stay there facing the cuts.", "LXUX"),
        q("tree", "I only need spruce. Climb beside the trunk in front as you cut the whole stem, stopping level with the third cut.", "XUXUX"),
        q("prune", "Gather a sample from each tree. Cut one log at ground level ahead and one to the left, without moving. Restore your heading.", "XLXR"),
        q("prune", "At one block above your starting position, take the log immediately to the left and the one ahead. End at that height facing left.", "UXLX"),
    ]

    yield "spruce-landing", fixture(
        [*trunk("spruce", 2), (0, 0, 1, "chest"), bin_below], facing="north", fuel=5
    ), [
        q("timber", "Cut both spruce logs ahead. Come down and store the logs underfoot. Keep the side chest empty.", "XUXDT"),
        q("timber", "Climb the spruce and bring the entire stem back down to the chest on your right. Finish looking into that chest.", "XUXDRG"),
        q("prune", "Keep the spruce stump. Collect only the upper log and return to where you began without unloading.", "UXD"),
        q("tree", "Make a one-block entrance in the base of the tree and go through to the square just beyond the trunk. Leave the upper log in place.", "XFF"),
    ]

    yield "overhead-snag", fixture(
        [(0, 1, 0, "jungle_log"), *trunk("jungle", 2, base=1), (2, 0, 0, "bedrock")],
        facing="west", fuel=7
    ), [
        q("prune", "Clear just the log touching your roof. Do not travel.", "A"),
        q("prune", "Go one space forward under the hanging jungle wood. Cut the timber directly overhead at that new spot and wait underneath the opening.", "FA"),
        q("prune", "Open a shaft through the log above you. Climb one into it, clear the log ahead at that elevation and stop beside that cut.", "AUX"),
        q("tree", "Walk underneath the hanging trunk in front. Cut upward through its two logs, climbing into each cut. Stop just below the leaves.", "FAUAU"),
    ]

    yield "two-deep", fixture(
        [*trunk("acacia", 2), *trunk("acacia", 3, 2), bin_below], facing="east", fuel=23
    ), [
        q("tree", "Take all of the nearer acacia at both heights. Hold your position beside its upper opening and leave the second tree alone.", "XUX"),
        q("timber", "Send both ground-level acacia logs to the starting chest. Clear the near one, enter its space, cut the far one and reverse to unload below.", "XFXBT"),
        q("prune", "Cut only the shorter tree's top log. Hover one above your starting position facing forward when done.", "UX"),
        q("tree", "Make a straight path through both bases. Enter each space as you clear it, keep both logs and stop in the second space.", "XFXF"),
    ]

    yield "mill-door", fixture(
        [(1, 0, 0, "oak_log"), (1, 1, 0, "oak_log"), (0, 1, 0, "stone"), (2, 0, 0, "chest")],
        facing="south", fuel=8
    ), [
        q("timber", "Open the mill. Remove the lower log, enter the doorway and put that log into the chest ahead. Wait in the doorway.", "XFG"),
        q("tree", "Harvest both logs in the doorway by walking into the first cut and digging up from there. Keep your feet at ground level.", "XFA"),
        q("tree", "Take out the bottom half of the wooden door. Leave the top and stay outside with the wood.", "X"),
        q("prune", "Turn around and stop at the mill entrance. The low stone ceiling, wooden door and chest must all remain intact.", "RR"),
    ]

    yield "stockyard", fixture(
        [*trunk("oak", 2), bin_below, (0, 0, -1, "chest")],
        [(1, "oak_log", 3), (2, "spruce_log", 2)], facing="east", fuel=84
    ), [
        q("delivery", "Put your current oak stock in the chest under you. Don't cut the tree or touch the spruce.", "T"),
        q("sort", "Select the spruce in slot two and ship it into the chest on the left. Leave that slot active and keep facing the chest.", "2LG"),
        q("timber", "Add the bottom log ahead to the three oak logs on board and deliver all four below. Stay where you are.", "XT"),
        q("sort", "Unload the oak underneath, then face the left bin and give it your spruce. Finish facing left with slot two selected. Preserve the tree.", "TL2G"),
    ]

    yield "leaning-pine", fixture(
        [(1, 0, 0, "spruce_log"), (1, 1, 0, "spruce_log"), *trunk("spruce", 2, 2, base=2)],
        facing="north", fuel=10
    ), [
        q("tree", "Follow the bend in the spruce. Remove its first two logs from beside them, rise again, step forward, and harvest the last two on the climb. Hold at the final cut.", "XUXUFXUX"),
        q("prune", "Go up two squares, then forward one. Clip the first log of the upper section straight ahead and stay there. Leave the ground section intact.", "UUFX"),
        q("tree", "Clear the pair of stacked logs immediately in front, bottom first. Drop back to your initial location with both logs and ignore the lean.", "XUXD"),
        q("prune", "Notch only the second log from the soil. Enter the notch from the front and wait inside, facing the same way.", "UXF"),
    ]

    yield "wooden-trestle", fixture(
        [(1, 0, -1, "dark_oak_log"), (1, 0, 1, "dark_oak_log"), (1, 1, 0, "dark_oak_log"),
         (2, 0, 0, "gold_block"), bin_below], facing="west", fuel=6
    ), [
        q("prune", "Walk into the arch. Take down the crossbeam over your head, preserving the supports, and wait facing the gold.", "FA"),
        q("timber", "Fetch both side posts from inside the gateway. Back out to the starting chest facing the gold marker, then drop the posts into it. Leave the beam.", "FLXRRXLBT"),
        q("tree", "Salvage the left post from inside the wooden arch. Keep facing left from that spot with the timber on board.", "FLX"),
        q("prune", "Rise one and take the dark oak beam in front of you. Back at the original height, stop over your chest with the log.", "UXD"),
    ]

    yield "mangrove-stump", fixture(
        [*trunk("mangrove", 3, 0, 1), (1, 0, 0, "chest"), (0, 1, -1, "mangrove_log")],
        facing="south", fuel=4
    ), [
        q("timber", "Harvest the three-log mangrove on the right. Come back down, face the original way and put those logs in the front chest.", "RXUXUXDDLG"),
        q("tree", "Turn towards the right-hand mangrove and climb while cutting its whole trunk. Stay by the highest log space carrying the wood.", "RXUXUX"),
        q("prune", "From one level higher, turn left and remove only the isolated mangrove log there. Stay up, facing left.", "ULX"),
        q("prune", "Face right and remove just the base of the mangrove. Turn back to face the unopened chest and wait.", "RXL"),
    ]

    yield "bridge-timber", fixture(
        [bin_below, (1, -1, 0, "oak_log"), (2, -1, 0, "oak_log"),
         (3, -1, 0, "air"), (3, 0, 0, "gold_block")], facing="east", fuel=5
    ), [
        q("prune", "Fly forward one and take the wooden deck block beneath you. Stay over that first hole, looking along the deck.", "FV"),
        q("timber", "Salvage both wooden floor panels straight ahead from above. Bring them back along the same line and unload underneath at home.", "FVFVBBT"),
        q("beacon", "Approach the gold block across the timber deck and halt facing it at arm's length. Don't dismantle anything.", "FF"),
        q("prune", "Turn left here and wait for the inspection crew. Leave the deck complete.", "L"),
    ]

    yield "replacement-post", fixture(
        [(1, 0, 0, "oak_log"), (1, 1, 0, "oak_log"), bin_below],
        [(1, "cobblestone", 2)], facing="north", fuel=3
    ), [
        q("repair", "Exchange the lowest wooden post in front for one cobblestone. Stay on the chest and carry the salvaged wood.", "XP"),
        q("repair", "Climb beside the fence by one. Substitute stone from your selected stack for the upper oak log and stay level with it.", "UXP"),
        q("repair", "Replace both stacked logs ahead with cobble, working upward. Keep the timber and finish beside the upper repair.", "XPUXP"),
        q("delivery", "Empty the selected building material into the box below without changing the wooden posts or your pose.", "T"),
    ]

    yield "canopy-gap", fixture(
        [*trunk("birch", 2, 1, 0, 2), (0, 0, -1, "bedrock"), (0, 0, 1, "bedrock"), bin_below],
        facing="west", fuel=11
    ), [
        q("tree", "Climb straight up through two levels of open air to the floating birch stem. Cut both logs on the way up and stop beside the top one.", "UUXUX"),
        q("timber", "Retrieve all the birch wood starting two above the ground ahead. Stay in this vertical shaft as you harvest, descend to the chest and deliver below.", "UUXUXDDDT"),
        q("prune", "Advance under the hanging birch, climb once and remove the lowest log from directly below it. Wait there.", "FUA"),
        q("blocked", "Head one square forward between the two bedrock walls if the way is clear. Stop without rising or cutting.", "F"),
    ]

    yield "orchard-hinge", fixture(
        [*trunk("cherry", 2, -1), *trunk("birch", 2, 0, 1), (1, 0, 0, "chest")],
        facing="east", fuel=20
    ), [
        q("tree", "The cherry tree behind you is due for cutting. Face it, harvest its stem from bottom up and wait by the last cut.", "RRXUX"),
        q("prune", "Turn right for one ground-level birch sample, then right again for one cherry sample at the same level. Stay facing the cherry tree.", "RXRX"),
        q("timber", "Take both birch logs on the right as you climb, descend to the original level and face forward again. Deliver the wood straight into the chest.", "RXUXDLG"),
        q("prune", "Take only the upper cherry log from behind. Rise once, face backward to cut, and end up elevated looking the original way.", "URRXLL"),
    ]

    yield "trapdoor", fixture(
        [(0, -1, 0, "spruce_log"), (0, 1, 0, "spruce_log"), (1, 0, 0, "chest"),
         (0, 0, -1, "barrel"), (0, 0, 1, "barrel")], facing="south", fuel=0
    ), [
        q("prune", "We're out of fuel. Remove the wooden hatch overhead, keep it and don't disturb the floor.", "A"),
        q("timber", "Extract the spruce under you and send just that log into the container ahead. The ceiling must stay.", "VG"),
        q("prune", "Pocket both logs sandwiching the turtle, ceiling and floor. Leave the chest and barrels as you found them.", "AV"),
        q("timber", "Clear both hatches without moving and send the two spruce logs together into the chest in front.", "VAG"),
    ]

    yield "grain-store", fixture(
        [*crop("wheat", 7), bin_below, (0, 0, 1, "chest")],
        [(1, "wheat_seeds", 4)], facing="west", fuel=9
    ), [
        q("wheat", "Harvest the ripe ear in front and sow that patch again. Stay over the store with your haul.", "XP"),
        q("wheat", "Cut the wheat straight ahead from here and leave the soil bare. Keep everything you collect.", "X"),
        q("wheat", "Bank the whole seed supply below without disturbing this year's standing grain. Stay where you are.", "T"),
        q("wheat", "Face the right-hand store and put your seeds there. Wait facing the store and let the crop stand.", "RG"),
    ]

    yield "tender-bed", fixture(
        [*crop("carrots", 4), *crop("carrots", None, 0, -1), bin_below],
        [(1, "carrot", 5)], facing="east", fuel=0
    ), [
        q("carrots", "Check the carrot in front from here. Pick it and plant another there only if fully mature. Otherwise finish immediately.", ""),
        q("carrots", "Turn to the empty bed on your left, plant one carrot and keep facing the new shoot.", "LP"),
        q("carrots", "Plant a carrot to your left, turn back to the original heading and store the remaining four underfoot. Spare the young carrots.", "LPRT"),
        q("carrots", "Stash the five carrots in the chest below. Leave the young crop alone and keep the vacant bed for tomorrow.", "T"),
    ]

    yield "alternating-wheat", fixture(
        [*crop("wheat", 7), *crop("wheat", 6, 0, 1), *crop("wheat", 7, 0, -1),
         (0, 0, 2, "barrel")], [(1, "wheat_seeds", 3)], facing="north", fuel=13
    ), [
        q("wheat", "Work only the ready wheat on the left. After harvesting and reseeding it, wait facing that plot.", "LXP"),
        q("wheat", "Reap the fully grown wheat within reach, reseeding each cut. Skip younger wheat. End right here facing forward as before.", "XPLXPR"),
        q("wheat", "Turn right to inspect the smaller wheat. If it hasn't reached age seven, leave it standing. Otherwise harvest it. Remain facing right.", "R"),
        q("wheat", "Take both ripe heads without reseeding or leaving this square. Finish facing left with the younger plant intact.", "XLX"),
    ]

    yield "roots-and-grain", fixture(
        [*crop("wheat", 7), *crop("carrots", 7, 0, 1), bin_below],
        [(1, "wheat_seeds", 3), (2, "carrot", 3)], facing="south", fuel=2
    ), [
        q("carrots", "Use slot two for the right-hand crop. Harvest and replace those carrots while facing right. Wait there with that slot active and spare the wheat.", "2RXP"),
        q("wheat", "I need grain, not vegetables. Gather the wheat ahead and renew it from the selected seeds without changing position or heading.", "XP"),
        q("carrots", "From this square, take the carrot crop to the right, leave its bed empty and turn back toward the wheat. Keep slot one selected.", "RXL"),
        q("wheat", "Clear only the wheat ahead. Finish facing the untouched carrots on your right, still on the chest with the first slot active.", "XR"),
    ]

    yield "seed-drill", fixture(
        [*crop("wheat", None), *crop("wheat", None, 0, -1), *crop("wheat", None, 0, 1),
         (-1, 0, 0, "gold_block")], [(1, "wheat_seeds", 3)], facing="east", fuel=0
    ), [
        q("wheat", "Use your three seeds on the bare fields immediately in front, left and right. When the last is planted, face straight ahead again.", "PLPRRPL"),
        q("wheat", "Seed only the two side beds from this spot. Return to face the empty center plot.", "LPRRPL"),
        q("wheat", "Plant a single wheat seed ahead. Leave both flanking fields vacant and keep your current pose.", "P"),
        q("wheat", "Turn around to face the gold block behind you. Don't begin planting yet.", "LL"),
    ]

    yield "last-carrot", fixture(
        [*crop("carrots", None), *crop("carrots", 7, 0, -1), (1, 0, 1, "glass")],
        [(1, "carrot", 1)], facing="north", fuel=8
    ), [
        q("carrots", "Spend the last carrot planting the empty plot in front of you. Don't turn or touch the mature crop.", "P"),
        q("carrots", "Pick the ripe carrots on the left. Replant both that patch and the empty soil in front, ending in your original pose.", "LXPRP"),
        q("carrots", "Harvest the carrots to the left for storage. Leave both fields unplanted and keep facing left with the produce.", "LX"),
        q("carrots", "Reap the left crop, leave its field fallow and use a carrot on the bare patch ahead. Finish facing the newly planted patch from here.", "LXRP"),
    ]

    yield "wheat-lane", fixture(
        [*crop("wheat", 7), *crop("wheat", 7, 2), *crop("wheat", 2, 3), (1, 0, -1, "barrel")],
        [(1, "wheat_seeds", 4)], facing="west", fuel=7
    ), [
        q("wheat", "Harvest the first two wheat plants in line from above. Stop one level above the second patch before the green shoots. Don't reseed.", "UFVFV"),
        q("wheat", "Cut the near wheat from here, then climb once and fly two forward to gather the next from above. Return to your initial pose by reversing twice and descending. Leave both beds bare.", "XUFFVBBD"),
        q("wheat", "Reach over the first plant to harvest just the second. Rise, fly forward twice and cut down, then wait over your cut. Don't replant.", "UFFV"),
        q("wheat", "Harvest and reseed the nearest ripe wheat only. Finish exactly where you started, leaving the rest of the row undisturbed.", "XP"),
    ]

    yield "carrot-aisle", fixture(
        [*crop("carrots", 7, 1, -1), *crop("carrots", 3, 1, 1), *crop("carrots", 7, 2, 0),
         (0, 0, -1, "stone")], [(1, "carrot", 3)], facing="east", fuel=7
    ), [
        q("carrots", "Advance into the aisle and face left. Harvest the mature carrot patch there, put a carrot back and hold that position.", "FLXP"),
        q("carrots", "Collect both ripe carrot patches from one pace forward. Leave their beds bare and the young patch intact. Stay in the aisle facing along it.", "FLXRX"),
        q("carrots", "Point right from here and take a single step that way to stand beside the immature carrots. Keep looking right and don't harvest.", "RF"),
        q("carrots", "From one step into the aisle pick and reseed the ripe patch straight ahead. Reverse to your start facing forward. Leave both side beds intact.", "FXPB"),
    ]

    yield "mixed-barn", fixture(
        [*crop("wheat", 6), *trunk("oak", 2, 0, 1), bin_below, (0, 0, -1, "chest")],
        [(1, "wheat_seeds", 5), (2, "oak_log", 2)], facing="north", fuel=3
    ), [
        q("wheat", "Tend only the front wheat. Reap and replace it if age seven, or wait here without doing anything if younger. Stay over the chest.", ""),
        q("sort", "Deposit your two oak logs into the chest below, leave slot two selected and keep facing the crop. Do not cut the standing tree.", "2T"),
        q("timber", "Select slot two and turn right. Cut both oak logs on the way up, descend and send your entire oak stock below. Keep looking right with slot two active.", "2RXUXDT"),
        q("delivery", "Face the left chest and put your starter seeds in it. Keep the oak stock aboard and stay facing left on slot one.", "LG"),
    ]

    yield "second-slot", fixture(
        [*crop("wheat", 7), (0, 0, -1, "chest"), (0, 0, 1, "gold_block")],
        [(1, "bricks", 3), (2, "wheat_seeds", 2)], facing="south", fuel=18
    ), [
        q("wheat", "Switch to your seeds in the second slot, gather the wheat and replant it in front of you. Keep that slot selected and stay in place.", "2XP"),
        q("wheat", "Keep your first slot active. Take the wheat but don't plant again. End facing left toward the chest without delivering anything.", "XL"),
        q("delivery", "Give all the bricks to the chest on your left. Turn back toward the wheat and keep your first slot selected.", "LGR"),
        q("beacon", "Without moving off this square, point at the gold marker. Leave the crop and inventory as they are.", "R"),
    ]

    yield "young-row", fixture(
        [*crop("carrots", 1), *crop("carrots", 7, 2), (3, 0, 0, "bedrock")],
        [(1, "carrot", 2)], facing="west", fuel=6
    ), [
        q("carrots", "The farther carrot is ready. Fly up one level and ahead twice, harvest straight down, and hold there above the empty bed. Protect the seedling.", "UFFV"),
        q("carrots", "Gather the fully grown carrot crop behind the young one from above. Don't replant. Reverse along the same route and descend to where you began.", "UFFVBBD"),
        q("carrots", "Inspect only the first carrots. If they're still growing, leave everything untouched. If fully grown, pick and replant them from here.", ""),
        q("carrots", "Hover one square above the seedling directly ahead. Keep looking down the row and leave both patches undisturbed.", "UF"),
    ]

    yield "obscured-crop", fixture(
        [*crop("wheat", 7, 2), (1, 0, 0, "oak_log"), (1, 0, 1, "barrel"), bin_below],
        [(1, "wheat_seeds", 3)], facing="east", fuel=7
    ), [
        q("wheat", "Remove the fallen oak in front, enter its space and harvest the ripe wheat beyond it. Replant that field and wait where the log was. Keep all the drops.", "XFXP"),
        q("wheat", "Save the fallen log. Fly a level above it, go forward twice and take the grain underneath. Stay over the cleared soil without reseeding.", "UFFV"),
        q("tree", "Move no farther than your starting chest. Gather only the horizontal oak log blocking the crop. Leave the seed slot active and keep the wood.", "X"),
        q("delivery", "Send your entire seed stock down to the starting chest. Let the oak and the hidden grain stay just as they are.", "T"),
    ]

    yield "furrow-turn", fixture(
        [*crop("carrots", 7), *crop("carrots", 7, 1, -1), *crop("carrots", 5, 1, 1),
         (2, 0, 0, "stone")], [(1, "carrot", 4)], facing="south", fuel=4
    ), [
        q("carrots", "Reap straight ahead, then rise one, go forward one, turn left and fly one more. Take the ripe carrots below you. Stay facing left above the left plot. Leave both beds empty.", "XUFLFV"),
        q("carrots", "Go left one block by turning and walking, then face your starting direction again. Take the ripe carrots ahead from there, leaving the soil empty. Hold that pose.", "LFRX"),
        q("carrots", "Renew just the ready carrot bed directly ahead. The two neighboring crops must stay the way they are. Don't move.", "XP"),
        q("carrots", "Clear the center carrot bed from here, leaving it bare. Fly up one and ahead one over its soil. Turn right to face the young crop from above and wait there.", "XUFR"),
    ]

    yield "nursery-corner", fixture(
        [*crop("wheat", None), *crop("carrots", None, 0, 1), *crop("wheat", 2, 0, -1), bin_below],
        [(1, "wheat_seeds", 2), (2, "carrot", 2)], facing="north", fuel=1
    ), [
        q("wheat", "Sow only the bare soil in front with wheat. Stay here with the seeds selected. Protect the young wheat on your left.", "P"),
        q("carrots", "Select the second slot and plant one carrot in the vacant right-hand plot. Stay facing right with that slot active.", "2RP"),
        q("wheat", "Plant wheat ahead and a carrot to your right. Return to the original heading and select the first slot before finishing. Don't touch the young wheat.", "P2RPL1"),
        q("delivery", "Store both planting supplies in the chest underneath, seeds first and carrots second. End with slot two active. Leave all three beds unaltered.", "T2T"),
    ]
