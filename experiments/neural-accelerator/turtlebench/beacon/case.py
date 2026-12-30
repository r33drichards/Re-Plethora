"""One live CC:Tweaked build task. The verifier needs Python's standard library only."""
GOAL = (
    "Build a working beacon on a solid 3 by 3 iron base. Make the base at your "
    "starting height with your starting spot as its southwest corner. Use all nine "
    "iron blocks in slot 1. Put the beacon from slot 2 on top of the center block. "
    "Keep the sky above it clear. Park one block south and one block above the "
    "beacon facing south, then stop. Leave the ground intact."
)
MOVES = {"forward", "back", "up", "down"}
PLACES = {"place", "placeUp", "placeDown"}
ALLOWED = MOVES | PLACES | {"turnLeft", "turnRight", "select1", "select2", "stop"}
CENTER = (1, 1, -1)


def reference():
    """Route for the oracle only. The model receives no actions, waypoints or targets."""
    plan = ["up"]
    # North the first column, south the second, north the last.
    for col in range(3):
        if col:
            turn = "turnRight" if col == 1 else "turnLeft"
            plan.extend((turn, "forward", turn))
        plan.extend(("placeDown", "forward", "placeDown", "forward", "placeDown"))
    plan.extend(("turnLeft", "forward", "turnLeft", "forward", "up",
                 "select2", "placeDown", "forward", "stop"))
    return plan


def case():
    """All coordinates relative to the starting turtle, with north along negative Z."""
    fixture = dict(goal=GOAL, facing="north", items=[[1, "iron_block", 9], [2, "beacon", 1]],
                   blocks=[], drops=[], fuel=100, budget=48)
    target = dict(pos=[1, 2, 0], facing="south", inventory=[],
                  blocks=[[x, 0, z, "iron_block"] for x in range(3) for z in range(-2, 1)]
                         + [[*CENTER, "beacon"]])
    return dict(id="beacon-build-00", family="beacon-build", fixture=fixture,
                plan=reference(), target=target)


def check(row, state, trace):
    """Validate observed Minecraft state, including the server's live beacon block entity."""
    problems = []
    fixture = row["fixture"]
    target = row["target"]
    actions = [event["action"] for event in trace]
    if not actions or actions[-1] != "stop" or actions.count("stop") != 1:
        problems.append("missing or misplaced stop")
    if len(actions) > fixture["budget"]:
        problems.append("over decision budget")
    if any(a not in ALLOWED for a in actions):
        problems.append("unauthorized command")
    if any(not event.get("ok", False) for event in trace if event["action"] != "stop"):
        problems.append("failed turtle command")
    if sum(a in PLACES for a in actions) != 10:
        problems.append("expected exactly ten placements")
    # Alternative safe routes are valid. Derive remaining fuel from the actual movement count.
    fuel = fixture["fuel"] - sum(a in MOVES and e.get("ok") is True for a, e in zip(actions, trace))
    if state.get("fuel") != fuel:
        problems.append("fuel accounting")
    for field in ("pos", "facing", "inventory"):
        if state.get(field) != target[field]:
            problems.append(field)
    if any("item" in e or e.get("name") == "minecraft:item" for e in state["entities"]):
        problems.append("loose items")
    # The GameTest omits unmodified grass and air from its plot snapshot.
    actual = {(b["x"], b["y"], b["z"]): b for b in state["blocks"]}
    expected = {(x, y, z): "minecraft:" + name for x, y, z, name in target["blocks"]}
    if len(actual) != len(state["blocks"]) or {p: b["name"] for p, b in actual.items()} != expected:
        problems.append("wrong base, beacon or surrounding terrain")
    beacon = actual.get(CENTER, {})
    if beacon.get("name") != "minecraft:beacon":
        problems.append("missing center beacon")
    else:
        if beacon.get("sky_visible") is not True:
            problems.append("sky not visible")
        if beacon.get("beacon_levels", 0) < 1:
            problems.append("beacon not activated")
        if beacon.get("beam_segments", 0) < 1:
            problems.append("no beam segments")
    return problems
