"""Check rule satisfaction from the raw opening observation and final state.

This module knows neither the witness command sequence nor the room author's
designated branch. It independently derives a precise postcondition. The live
Docker grader also checks edit authorization and actual Minecraft receipts.
"""
from collections import Counter
from itertools import groupby

from ...world import DIRECTIONS, HEADINGS, add, block_id

GOLD, IRON = "gold_block", "iron_block"


def local(obs):
    index = HEADINGS.index(obs["facing"])
    front = DIRECTIONS[index]
    right = DIRECTIONS[(index+1) % 4]

    def position(f, y, r):
        return add(add((0, y, 0), front, f), right, r)
    return position


def predicate(rule, obs):
    if rule in ("equal-halves", "whole-batches"):
        counts = {slot: count for slot, _, count in obs["items"]}
        a, b = counts[1], counts[2]
        return (a+b) % 2 == 0 if rule == "equal-halves" else a % b == 0
    pos = local(obs)
    blocks = {tuple(b[:3]): block_id(b[3]) for b in obs["blocks"]}
    if rule == "path":
        gold = {(f, r) for f in range(3, 6) for r in range(-1, 2)
                if blocks[pos(f, 0, r)] == GOLD}
        reached = {p for p in gold if p[0] == 3}
        while True:
            near = {(f+df, r+dr) for f, r in reached
                    for df, dr in ((0, 1), (0, -1), (1, 0), (-1, 0))}
            if (near & gold) <= reached:
                return any(f == 5 for f, r in reached)
            reached |= near & gold
    if rule == "ring-alternation":
        # A two-color square perimeter must be a checkerboard restricted to its edge.
        first = blocks[pos(3, 0, -1)]
        if first not in (GOLD, IRON):
            return False
        other = GOLD if first == IRON else IRON
        return all(blocks[pos(f, 0, r)] == (first, other)[(f+r) % 2]
                   for f in range(3, 6) for r in range(-1, 2) if (f, r) != (4, 0))
    line = [blocks[pos(3, 0, r)] for r in range(-2, 3)]
    if rule == "mirror":
        return line == line[::-1]
    if rule == "majority":
        return line.count(GOLD) * 2 > len(line)
    if rule == "lever":
        return sum(i-2 for i, b in enumerate(line) if b == GOLD) == 0
    if rule == "exclusive-or":
        return (line[0] == IRON) != (line[-1] == IRON)
    if rule == "palette":
        return len(set(line)) == 3
    if rule == "longest-run":
        return max((len(list(g)) for b, g in groupby(line) if b == IRON), default=0) == 2
    raise ValueError(rule)


def satisfies(rule, group, alternatives, obs, end):
    """Validate normalized endpoints, independent of how the action was performed."""
    outcome = predicate(rule, obs)
    option = alternatives[0 if outcome else 1]
    pos = local(obs)
    destination, fuel = (0, 0, 0), obs["fuel"]
    floor = (0, -1, 0)
    blocks = {tuple(b[:3]): b[3] for b in obs["blocks"]}
    if obs["floor"] != "grass_block":
        blocks[floor] = obs["floor"]
    stock = Counter({name:n for _, name, n in obs["items"]})
    forward, up, left, right, back = (pos(*p) for p in [
        (1,0,0), (0,1,0), (0,0,-1), (0,0,1), (-1,0,0)])
    if group == "industry":
        target = (forward, up, floor, left)[option]
        ore = blocks.pop(target)
        stock[{"iron_ore":"raw_iron", "coal_ore":"coal"}[ore]] += 1
        if target == floor:
            blocks[floor] = "air"
    elif group == "green":
        crop = blocks.pop((forward, back, left, right)[option])
        if crop != "wheat[age=7]":
            return False
        stock["wheat"] += 1
    elif group == "routes":
        destination = (forward, back, left, right)[option]
        fuel -= 1
    elif group == "building":
        material = ("bricks", "glass")[option % 2]
        blocks[(forward, up, floor, right)[option]] = material
        stock[material] -= 1
    else:
        raise ValueError(group)

    def normalize(rows):
        return {p: name if block_id(name) in ("carrots", "wheat") else block_id(name)
                for p, name in rows.items()}

    totals = Counter()
    for _, name, n in end["items"]:
        totals[name] += n
    if group == "green":
        totals.pop("wheat_seeds", None)
    return (tuple(end["pos"]) == destination and end["fuel"] == fuel
            and end["facing"] == obs["facing"] and end["slot"] == 1
            and not end["entities"] and not end["chests"] and totals == stock
            and normalize({tuple(b[:3]):b[3] for b in end["blocks"]}) == normalize(blocks))
