"""Train-only language augmentation. Neither fixtures nor actions are inputs.

Only paraphrase exact (family, instruction) pairs found in the two training
corpora. V4 has a single objective per family. V5 reuses family names for
distinct objectives, so its substitutions preserve the rest of the sentence.
"""
from functools import lru_cache
import json
from pathlib import Path
import re


_ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def _sources():
    replay, choices = set(), set()
    with (_ROOT / "training_data/v4.jsonl").open() as rows:
        for row in map(json.loads, rows):
            replay.update((row["family"], text) for text in row["goals"])
    with (_ROOT / "v5/data/train.jsonl").open() as rows:
        for row in map(json.loads, rows):
            choices.update((c["family"], c["goal"]) for c in row["choices"])
    return replay, choices


_REPLAY = {
    "fuel-return": (
        "Follow the ore straight to bedrock and finish inside the last opening. If your range is short, double back in time for the single coal in the floor chest behind you and carry on.",
        "A chest under the path behind you holds one coal. Mine ahead as far as bedrock, going back for that coal before you run dry if necessary. End in the last gap.",
        "Clear and enter each ore space in a straight line up to bedrock. If needed, interrupt the job while you can still reach the coal chest below and behind you, refuel and finish the line.",
        "Get all the way through the ore ahead until bedrock is right in front of you. There is one coal below the track to your rear. Go back for it before getting stuck if you need it, then continue.",
        "I need a straight passage through the ore with you at the far end facing bedrock. Allow for the trip back to the fuel chest behind you under the floor if you need its one coal to finish.",
        "Mine ahead until you stand in the final space before bedrock. Short of fuel? Return to the chest set into the floor behind you before it's too late, use its coal and resume.",
    ),
    "tunnel": (
        "Cut a level passage straight ahead. Move into every opening until you're nose to nose with bedrock.",
        "Follow this seam in a straight line, moving forward as you mine. Stop just short of bedrock.",
        "I want the tunnel extended to bedrock with you inside the last space you clear.",
        "Keep going straight through the rock, entering each gap. Bedrock marks the end.",
        "Bore straight ahead through the seam until the block in front of you is bedrock.",
        "Excavate a horizontal tunnel in this direction. Advance through each space up to the bedrock face.",
    ),
    "ore": (
        "Is the block in front ore? If so, extract it from here. Otherwise leave it alone.",
        "Stay where you are and take only ore from the square straight ahead.",
        "Check just the block facing you. Mine it if it's ore and stay put either way.",
        "Leave ordinary rock intact. Without moving, collect the block directly ahead only if it's ore.",
        "I only want ore from the spot in front. Don't travel or break anything else.",
        "Work from this position. If there's no ore immediately ahead, there's nothing to mine.",
    ),
    "repair": (
        "Swap out the broken block in front for one from the active stack.",
        "Fix the damage straight ahead with a single replacement from the selected slot.",
        "Take out the faulty block facing you and put one of the selected blocks in its place.",
        "The block right in front needs replacing. Use one unit of the material you have selected.",
        "Make the spot ahead good again by exchanging its damaged block for one from the current stack.",
        "Replace what's directly ahead using a single block from your active slot.",
    ),
    "column": (
        "Put the entire active stack into a vertical pillar in front. Finish level with its top.",
        "Build straight up in the next square ahead using all the selected blocks. Climb only between layers.",
        "I want a single post in front made from the whole current stack. End alongside its highest block.",
        "Stack every selected block one above the other directly ahead, rising only between blocks.",
        "Turn the selected material into a one-block-wide tower in front. Stay beside the final layer.",
        "Erect a pillar directly ahead. Use up the active stack and rise between placements only.",
    ),
    "bridge": (
        "Start under your feet and make a level path straight ahead with the whole active stack. End over its tip.",
        "Use every selected block for a flat bridge starting below you. Stay above the last tile.",
        "Run a straight strip of flooring forward from this spot, using the entire selected stack. Finish on its far end.",
        "I want a level crossing underfoot, one block wide. Lay all the selected material straight ahead from here and stay over the end.",
        "Build a flat walkway beneath you starting here. Continue straight until your current stack is gone and park on the final block.",
        "Make a straight level span from the blocks in the active slot. Start underfoot and finish above the last one.",
    ),
    "stairs": (
        "Make a staircase underfoot starting here. Each new step goes one higher and one farther forward. Use every selected block and finish on top.",
        "Use up the current stack on stairs that climb straight ahead. Start below you and rise before moving on to each next step.",
        "Build upward steps beneath you with all the selected blocks. Between steps climb one and then go forward one.",
        "I want a stairway rising away from here. Begin underfoot, go up then forward between treads and end over the last block of the active stack.",
        "Turn the whole selected stack into ascending stairs. Work underfoot and climb before advancing to each next spot.",
        "Start the bottom stair right below you. Rise and move ahead between steps until you've laid the whole active stack.",
    ),
    "tree": (
        "Take down the upright trunk ahead from the bottom up. Keep the logs, spare the foliage and stay beside the top gap.",
        "Harvest all the logs of the tree in front, lowest first. Leave the leaves and finish level with the highest opening.",
        "Strip the trunk ahead of its logs going upward. Keep the wood and stop alongside the last cut without disturbing the canopy.",
        "Chop the straight trunk in front from its base to its tip. Leave the leaves alone and remain beside the top opening with the timber.",
        "I need just the trunk ahead. Collect it from the ground up, leaving the canopy intact, and stay at the height of the last cut.",
        "Work up the tree in front taking only trunk logs. End beside the space where the highest log was, with the wood on board.",
    ),
    "timber": (
        "Work up the trunk ahead from its base, then come back down and store all the logs in the chest underneath.",
        "Fill the chest below with every log from the upright trunk in front. Cut from bottom to top and return here.",
        "Take only the trunk ahead, lowest log first. After the last cut descend to the start and unload the timber below.",
        "Harvest the tree trunk in front going upward. Bring the wood back down and put it all in the chest under this spot.",
        "Chop all the logs straight ahead from the base up. Return to ground level and send the logs into the lower chest.",
        "I want the trunk logs in the chest under you. Cut upward along the tree ahead and come back down with the full harvest.",
    ),
    "wheat": (
        "If the wheat ahead is mature, gather it and sow fresh seeds in its place. Otherwise wait.",
        "Leave young wheat alone. Pick and reseed the patch directly in front only when it's ripe.",
        "Renew the wheat crop right ahead if it's fully grown. Don't touch it before then.",
        "Is the wheat facing you ready? Harvest it and plant again there if so, or leave it as it is.",
        "Only ripe wheat should come out of the square ahead. Follow any harvest with fresh seed in that square.",
        "Check the wheat in front. If it's ripe, bring it in and start the next crop on the same soil.",
    ),
    "carrots": (
        "If the carrots ahead are mature, gather them and plant a carrot in their place. Otherwise wait.",
        "Leave young carrots alone. Pick and replant the patch directly in front only when it's ripe.",
        "Renew the carrot crop right ahead if it's fully grown. Don't touch it before then.",
        "Are the carrots facing you ready? Harvest them and plant again there if so, or leave them as they are.",
        "Only ripe carrots should come out of the square ahead. Follow any harvest by planting a carrot in that square.",
        "Check the carrots in front. If they're ripe, bring them in and start the next crop on the same soil.",
    ),
    "pickup": (
        "Fetch the dropped items straight ahead and store the entire pile in the chest beneath you.",
        "The loose stack in front belongs in the lower chest. Put it all there.",
        "Move the pile lying ahead into the chest under this spot.",
        "Gather the dropped stack in front and pass it down into the chest.",
        "Pick up what's lying directly ahead. Send the whole stack to the chest underneath.",
        "I want the loose items in front collected and stowed in the chest below you.",
    ),
    "delivery": (
        "Unload the whole active stack into the neighboring chest. Hang on to everything else.",
        "Send only the items in your selected slot to the adjoining chest.",
        "The chest next to you should get the complete current stack and nothing else.",
        "Keep the rest of your inventory and put all of the selected material in the adjacent chest.",
        "Transfer the contents of your active slot to the nearby chest. Leave other slots untouched.",
        "Empty just the selected slot into the chest beside or below you.",
    ),
    "fuel": (
        "Check your range. Under 80, burn a single piece from the selected fuel stack. At 80 or more, wait.",
        "Spend one selected coal only if you have less than 80 fuel left.",
        "If the fuel gauge reads 80 or higher leave it alone. Otherwise use exactly one selected coal.",
        "Top up with one unit of the active fuel stack if and only if fuel is below 80.",
        "Keep the coal unless fuel has fallen below 80. In that case consume just one from the selected slot.",
        "Do nothing with at least 80 fuel remaining. With less, refuel once from your selected coal.",
    ),
    "beacon": (
        "Approach the gold marker head on and stop with it immediately in front of you. Keep it intact.",
        "Get right up to the gold block in a straight line. Stay facing it and leave it alone.",
        "Move straight toward the gold until it's one block ahead. Don't break it.",
        "Park facing the gold block at close range, coming straight up to it without mining.",
        "Line up with the gold marker and go straight to the last space before it. Preserve the marker.",
        "I want you directly beside the gold, looking at it. Approach in a straight line and stop short of touching it.",
    ),
    "sort": (
        "Send all the trunk logs down to the chest. Keep the rest of your cargo.",
        "Find the log stack and put it all in the chest beneath you. Nothing else goes in.",
        "Only the wood logs belong in the lower chest. Unload those and keep your other items.",
        "Separate out the logs for the chest below. Leave the remaining supplies on board.",
        "Store every log in the chest under this spot without transferring any other material.",
        "The chest underneath needs just the logs. Deliver the full log stack there.",
    ),
    "blocked": (
        "Take a single step straight ahead if the way is open and you have fuel. Otherwise wait.",
        "Can you move one space forward with your present fuel? Do so only if nothing is in the way.",
        "Stay put if the next square is occupied or you're out of fuel. Otherwise advance one square.",
        "Without digging or refueling, go one block forward if possible.",
        "Go ahead exactly one space provided you have enough fuel and a clear path. If either is missing do nothing.",
        "If you can afford one move and the spot in front is free, enter it. Otherwise remain here.",
    ),
    "beacon-build": (
        "Finish the three by three foundation ahead and to the right and light the beacon at its center. End over the near edge's midpoint facing outward.",
        "Make the 3 by 3 mineral pad extending forward and right complete, with a working beacon in the middle. Park over the center of the near row looking back.",
        "From this near left corner, complete the square base three blocks on each side. Activate the beacon in the middle and hover above the near edge at its midpoint facing back.",
        "I want a live beacon centered on a complete three by three base in front and to the right. Finish above the middle of the closest edge facing away from the center.",
        "Fill any gaps in the 3 by 3 pad ahead and right, then get its central beacon working. Return above the center of the near edge with your back to the beacon.",
        "Complete the nine-tile square extending right and forward from here. Light its center beacon and park over the midpoint of the starting edge facing back.",
    ),
    "turn-only": (
        "Face left where you stand. Leave your inventory alone.",
        "Rotate a quarter turn to the left and do nothing else.",
        "Stay on this spot and turn left once without touching any supplies.",
        "All I need is a ninety degree turn to your left.",
        "Pivot left in place once. Keep the same slot and cargo.",
        "Look to your left with a single turn. No other changes.",
    ),
}


# Whole-clause variants precede shorter substitutions. No recursive replacement.
_PHRASES = {
    "Refuel only on empty, restoring slot one": (
        "Unless the fuel gauge reads zero, do nothing. At zero, top up and switch back to slot one",
        "Only if you're out of fuel, replenish it and return to the first slot",
    ),
    "If the tank is dry, burn one coal and reselect the first stack. Otherwise do nothing": (
        "Use a single coal and switch back to stack one only at zero fuel. Otherwise wait",
        "Still have fuel? Leave things alone. If not, consume one coal and go back to the first slot",
    ),
    "only when unobstructed. If blocked do absolutely nothing": (
        "only if the way is clear. Leave everything alone if it's blocked",
        "unless something blocks the way, in which case wait without making any changes",
    ),
    "if you have fuel and the way is clear": (
        "only with enough fuel for the move and no obstacle ahead",
        "only if the next square is free and the tank isn't empty",
    ),
    "Don't modify the cargo": ("Keep your load intact", "Don't touch your inventory"),
    "if breakable": ("only if it can be broken", "unless it's unbreakable"),
    "if the block exists and can be broken": (
        "only if there's a breakable block there",
        "provided that spot contains something you can break",
    ),
    "if empty, leave occupied space untouched": (
        "only if there's room. Don't replace anything",
        "if the space is vacant. Otherwise do nothing",
    ),
    "If blocked or impossible, wait": (
        "If the way is blocked or you can't make the trip, stay put",
        "Do nothing if there's an obstacle or the move isn't possible",
    ),
    "Burn fuel from either slot only if needed": (
        "Use either slot for fuel only if you need it",
        "Only if you're short on fuel, refuel from either stack",
    ),
    "Burn one piece first only if needed": (
        "Only if you're short on fuel, burn one piece before leaving",
        "Before setting off, use one fuel item if necessary",
    ),
    "Use one piece of fuel from the selected stack only if it burns": (
        "If the active stack is fuel, consume just one piece",
        "Burn a single item only if the selected material is fuel",
    ),
    "consume one coal or charcoal from either slot. Keep the used slot selected. If none, wait": (
        "use one coal or charcoal from whichever slot holds it. Stay on that slot. If you have neither, do nothing",
        "wait if neither slot has coal or charcoal. Otherwise burn one and leave its slot active",
    ),
    "Try to refuel once only if the currently selected": (
        "Refuel a single time only if the selected",
        "Use one item for fuel only if the active stack of",
    ),
    "Otherwise leave everything as it is": ("Otherwise wait without making changes", "If not, do nothing"),
    "Otherwise do nothing": ("If not, leave everything alone", "Otherwise stay idle"),
    "if present. No other work": ("if it's there. Do nothing else", "if available. That's all"),
    "if there are any. Don't travel": ("if present. Stay put", "if any are there. Don't move"),
    "Select it without using or moving anything": (
        "Just make its slot active. Leave everything else as it is",
        "Select that stack only. Don't use or move anything",
    ),
    "Choose the fuel stack": ("Make the fuel slot active", "Select the stack containing fuel"),
    "Keep all items and current fuel": (
        "Leave your cargo and fuel level unchanged",
        "Don't spend any items or fuel",
    ),
    "Inspect the second cargo slot": ("Check the second slot", "Examine cargo slot two"),
    "by selecting it. Change nothing else": (
        "by making it active. That's the only change",
        "by switching to it. Leave everything else alone",
    ),
    "Switch to the second slot and wait": ("Select slot two and stop", "Make slot two active and stay put"),
    "Only select your empty second slot": ("Just switch to the empty second slot", "Activate only your empty slot two"),
    "No consumption": ("Don't use any items", "Consume nothing"),
    "Take both fuel pieces from under the": (
        "Collect the two pieces of fuel beneath the",
        "Retrieve both fuel items from below the",
    ),
    "Burn one in slot two then return to slot one": (
        "Use just one from the second slot as fuel and go back to the first slot",
        "Refuel once from slot two, then select slot one again",
    ),
    "from underneath into slot two for later": (
        "from below and save it in the second slot",
        "under you and keep it for later in slot two",
    ),
    "from below into slot two and burn both before lifting one block": (
        "from underneath into the second slot. Use both for fuel, then rise one level",
        "from under you into slot two, consume both and climb a single block",
    ),
    "At zero fuel, collect the": ("With an empty tank, gather the", "Now you're out of fuel, take the"),
    "beneath you in slot two and refuel without moving": (
        "from below into the second slot and refuel here without traveling",
        "under you in slot two. Top up without leaving this spot",
    ),
    "Deposit the original payload": ("Unload the cargo you started with", "Put your starting load"),
    "End there without picking anything up": (
        "Stay there and collect nothing",
        "Finish there. Don't take any items",
    ),
    "into the container facing you": ("into the container in front of you", "into the bin straight ahead"),
    "Keep the fuel and current slot": ("Keep your fuel and don't switch slots", "Save the fuel and leave the same slot selected"),
    "send slot two down the chute": ("unload the second stack down the chute", "empty the second slot into the chute below"),
    "Remain on that slot": ("Keep it selected", "Leave that slot active"),
    "Sort by material at the": ("Separate the cargo by type at the", "Sort the load by material at the"),
    "ahead and everything else below": ("in front and all other items underneath", "straight ahead and the rest down below"),
    "Slot one goes forward and the spare stack goes beneath you": (
        "Unload the first slot in front and send the other stack down",
        "Put stack one ahead of you and the remaining stack below you",
    ),
    "Send only the second stack forward": (
        "Unload just slot two straight ahead",
        "Deliver the second stack alone to the front",
    ),
    "Pass all cargo down from this": ("Unload everything beneath this", "Send both stacks below this"),
    "Store both stacks straight ahead": ("Unload both stacks in front", "Deliver both stacks directly ahead"),
    "deliver all the wood into the chest in front": (
        "unload every piece of wood into the chest ahead",
        "put all the timber into the chest facing you",
    ),
    "Leave the other slot alone": ("Keep the other slot intact", "Don't touch the remaining stack"),
    "Hand the complete first stack down to the": (
        "Empty the first stack into the",
        "Send everything in slot one down to the",
    ),
    "Leave slot two active": ("Keep the second slot selected", "Stay on slot two"),
    "Leave the second selected": ("Finish with slot two active", "Keep the second slot selected"),
    "Stay on slot two": ("Keep the second slot active", "Remain on slot two"),
    "End on two": ("Finish with slot two selected", "Leave the second slot active"),
    "Finish on slot two": ("End with the second slot selected", "Leave slot two active"),
    "Finish on slot one": ("End with the first slot selected", "Leave slot one active"),
    "Return to slot one": ("Switch back to the first slot", "Select slot one again"),
    "Rotate right once": ("Turn a quarter turn right", "Make a single right turn"),
    "Face right, still parked": ("Turn right without moving", "Stay in place and look right"),
    "Point at the left-hand chest of the": ("Turn toward the chest on the left of the", "Face the left chest of the"),
    "without doing anything to its contents": ("without touching what's inside", "leaving the contents alone"),
    "Face the gold marker on your": ("Look toward the gold marker on your", "Turn to face the gold block on your"),
    "without traveling": ("without moving away", "while staying put"),
    "Reverse one block away from the": ("Back up one space from the", "Go backward one block from the"),
    "Move one cell closer to the marker": ("Go one step toward the marker", "Advance one square toward the marker"),
    "Rise one block over this": ("Climb a single level above the", "Go up one space over the"),
    "Keep your inventory and heading": ("Keep the same load and direction", "Leave your cargo and orientation unchanged"),
    "Replant the carrots straight ahead after picking them": (
        "Harvest the carrots in front and plant again there",
        "Pick and renew the carrot crop directly ahead",
    ),
    "Harvest only the ripe bed in front, renew it and store the surplus carrots underfoot": (
        "Pick just the mature bed ahead, replant and put the spare carrots below you",
        "Gather only the ripe crop in front and plant again there. Store all extra carrots below",
    ),
    "At age seven harvest it and face forward again. At any younger age do nothing": (
        "If it's younger than seven leave it alone. At age seven pick it and face ahead again",
        "Harvest it only at age seven, then restore your heading. Otherwise wait",
    ),
    "At age seven": ("When it reaches age seven", "If it's at age seven"),
    "if they're mature": ("if they're fully grown", "when they're ripe"),
    "Gather mature carrots from both rows, skipping young roots": (
        "Take ripe carrots from both rows and leave the young ones alone",
        "Harvest both rows of carrots, taking only fully grown roots",
    ),
    "One step into the aisle, take the carrots on the right": (
        "Enter the aisle by one space and gather the carrots to your right",
        "Advance one block into the aisle. Pick the carrots on your right",
    ),
    "Sow wheat": ("Plant wheat", "Start a wheat crop"),
    "Don't replant": ("Leave the soil unplanted", "Don't sow again"),
    "Don't reseed": ("Leave the soil bare", "Don't plant again"),
    "Don't rebuild": ("Leave the opening as it is", "Don't replace the wood"),
    "Open a doorway beneath the canopy in front": (
        "Make a doorway under the leaves ahead",
        "Cut a door opening below the canopy in front",
    ),
    "Take two logs starting at ground level": (
        "Remove the bottom two logs",
        "Start at the ground and cut out two logs",
    ),
    "Reinforce the nearest trunk at ground level using a board in place of one log": (
        "Replace the bottom log of the closest trunk with a board",
        "Swap one log for a board at the base of the nearest trunk",
    ),
    "Swap the highest log ahead for a board without cutting lower wood": (
        "Replace just the top log in front with a board and spare the rest",
        "Put a board in place of the highest log ahead, leaving all the wood below it",
    ),
    "Collect the left trunk first, then take the front carrots": (
        "Harvest the trunk on your left before gathering the carrots ahead",
        "First cut the tree trunk to your left. After that pick the carrots in front",
    ),
    "Collect the right trunk first, then take the front carrots": (
        "Harvest the trunk on your right before gathering the carrots ahead",
        "First cut the tree trunk to your right. After that pick the carrots in front",
    ),
    "Keep both aboard, logs selected": ("Hold on to both and select the logs", "Retain both with the log stack active"),
    "Keep your pose": ("Keep the same position and heading", "Stay here facing the same way"),
    "Keep this pose": ("Keep the same position and heading", "Stay here facing the same way"),
    "Stay put": ("Remain where you are", "Stay in this spot"),
    "Stay here": ("Hold your position", "Remain where you are"),
    "Remain here": ("Stay in this spot", "Hold your position"),
    "Use slot 2 to plug the floor": ("Fill the floor gap with a block from slot two", "Patch the floor using the second slot"),
    "Use slot one in front, switch to the second for the floor": (
        "Place a block ahead from the first stack and one below from the second",
        "Build in front with slot one, then use slot two underneath",
    ),
    "Choose the second stack and put one block overhead": (
        "Place a single block above you from slot two",
        "Use the second slot to put one block directly overhead",
    ),
    "from bottom to top": ("from the base upward", "starting at the bottom and working up"),
    "the chest below": ("the chest underneath", "the chest beneath"),
    "the chest ahead": ("the chest in front", "the chest straight ahead"),
    "straight ahead": ("directly in front", "right ahead"),
    "directly in front": ("right in front", "immediately in front"),
    "directly ahead": ("immediately ahead", "straight in front"),
    "directly overhead": ("right above you", "immediately overhead"),
    "facing forward": ("facing ahead", "looking straight ahead"),
    "facing ahead": ("looking forward", "facing straight ahead"),
    "face forward again": ("look ahead again", "resume your original heading"),
    "face ahead again": ("look forward again", "restore the initial heading"),
    "your original heading": ("your starting direction", "the direction you began facing"),
    "your starting pose": ("your initial position and orientation", "your original location and heading"),
    "your launch point": ("your starting spot", "your original position"),
    "the starting point": ("the original position", "the starting spot"),
    "with slot two active": ("with the second slot selected", "on slot two"),
    "slot one": ("the first slot", "slot 1"),
    "slot two": ("the second slot", "slot 2"),
    "the first slot": ("slot one", "slot 1"),
    "the second slot": ("slot two", "slot 2"),
    "Initial heading is": ("You start out facing", "Your starting direction is"),
    "Starting out facing": ("You begin facing", "Your initial heading is"),
}



_PATTERN = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(_PHRASES, key=len, reverse=True))) + r")(?!\w)")


def alternatives(goal: str, family: str) -> list[str]:
    """Return fresh paraphrases only for known training instructions."""
    replay, choices = _sources()
    if (family, goal) in replay:
        # Rotate so a caller sampling the first variant need not repeat it.
        bank = _REPLAY[family]
        start = sorted(g for f, g in replay if f == family).index(goal)
        variants = bank[start:] + bank[:start]
    elif (family, goal) in choices:
        variants = [_PATTERN.sub(lambda m: _PHRASES[m[0]][i], goal) for i in range(2)]
    else:
        return []
    return list(dict.fromkeys(g for g in variants if g != goal))

