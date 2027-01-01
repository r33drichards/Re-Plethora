"""Recompute the compound condition from raw readings, then check the endpoint.

The terminal effect of each work option is derived from inventory, pose and
visible blocks. Reference commands, supplied labels and plans are unnecessary.
"""
from collections import Counter

from ...v7.sealed.verifier import local, GOLD, IRON
from ...world import block_id


def predicate(rule,obs):
    slots = {s:(material,n) for s,material,n in obs["items"]}
    if slots[1][0] != "bricks" or slots[2][0] != "glass":
        raise ValueError("Bad stock types")
    a,b = slots[1][1], slots[2][1]
    relative = local(obs)
    scan = {tuple(r[:3]):block_id(r[3]) for r in obs["blocks"]}

    def tile(f,r):
        return scan[relative(f,0,r)]

    if rule == "diagonal-count":
        return b == sum(tile(4+i,r)==GOLD for i in range(-1,2) for r in range(-1,2)
                        if abs(i)==abs(r))
    if rule == "edge-load":
        return a == 2*sum(tile(4+i,r)==IRON for i,r in ((-1,0),(1,0),(0,-1),(0,1)))
    if rule in ("row-shift", "column-matches"):
        near,far = ([tile(f,r) for r in range(-2,2)] for f in (3,5))
        if rule == "row-shift":
            return all(near[i]==far[(i+b)%4] for i in range(4))
        return b == sum(x==y for x,y in zip(near,far,strict=True))
    line = [tile(4,r) for r in range(-2,3)]
    if rule == "indexed-gold":
        return 1 <= a <= len(line) and line[a-1]==GOLD
    if rule == "net-stock":
        return a-b == line.count(GOLD)-line.count(IRON)
    if rule == "boundary-count":
        return a == sum(x!=y for x,y in zip(line,line[1:]))
    if rule == "open-window":
        return line[a:b-1].count("diamond_block")==1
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
        destination = tuple(2*n for n in (forward, back, left, right)[option])
        fuel -= 2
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
