"""Derive branch truth and terminal postconditions independently of the teacher."""
from collections import Counter
from ...world import DIRECTIONS, HEADINGS, block_id


def predicate(rule, obs):
    """Inspect the opening CC observation. No label, plan, or authored branch is read."""
    slots = {i: n for i, _, n in obs["items"]}
    a,b = slots[1], slots[2]
    heading = HEADINGS.index(obs["facing"])
    fx,_,fz = DIRECTIONS[heading]
    rx,_,rz = DIRECTIONS[(heading+1)%4]
    panel = [(fx*x+fz*z, rx*x+rz*z, block_id(m)) for x,y,z,m in obs["blocks"]
             if y == 0 and fx*x+fz*z >= 3]
    nearest = min(f for f,_,_ in panel)
    farthest = max(f for f,_,_ in panel)
    values = Counter(m for _,_,m in panel)
    gold, iron, diamond = values["gold_block"],values["iron_block"],values["diamond_block"]
    return {
        "gold-total": gold > 3,
        "diamond-iron": diamond < iron,
        "equal-stacks": a == b,
        "glass-total": b > 4,
        "nearest-iron": sum(m=="iron_block" and f==nearest for f,r,m in panel) == 2,
        "farthest-gold": sum(m=="gold_block" and f==farthest for f,r,m in panel) < 2,
        "left-diamond": sum(m=="diamond_block" and r<0 for f,r,m in panel) > 1,
        "middle-gold": sum(m=="gold_block" and r==0 for f,r,m in panel) == 1,
        "stock-sum": a+b == 8,
        "combined-metals": gold+diamond > iron,
        "stock-gap": a-b < 3,
        "stock-panel": gold+diamond == a,
    }[rule]


def satisfies(rule, group, alternatives, obs, end):
    """Check the requested endpoint without executing actions or consulting a target."""
    choice = alternatives[0 if predicate(rule, obs) else 1]
    op, direction = divmod(choice,6)
    heading = HEADINGS.index(obs["facing"])
    around = [DIRECTIONS[(heading+i)%4] for i in range(4)]
    above, below = (0,1,0), (0,-1,0)
    cell = (around+[above,below])[direction]
    pos, fuel = (0,0,0), obs["fuel"]
    expected = {tuple(r[:3]):block_id(r[3]) for r in obs["blocks"]}
    if obs["floor"] != "grass_block":
        expected[below] = block_id(obs["floor"])
    stock = Counter({m:n for _,m,n in obs["items"]})
    if op == 0:
        if expected.pop(cell,None) != "iron_ore":
            return False
        stock["raw_iron"] += 1
        if cell == below:
            expected[below] = "air"
    elif op == 1:
        if direction >= 4 or cell in expected:
            return False
        pos = cell
        fuel -= 1
    elif op in (2,3):
        material = ("bricks","glass")[op-2]
        if expected.get(cell,"air") != "air" or stock[material] <= 0:
            return False
        expected[cell] = material
        stock[material] -= 1
    else:
        return False
    actual = {tuple(r[:3]):block_id(r[3]) for r in end["blocks"]}
    totals = Counter()
    for _,m,n in end["items"]:
        totals[m] += n
    return (tuple(end["pos"]) == pos and end["fuel"] == fuel
            and end["slot"] == obs["slot"] and end["facing"] == obs["facing"]
            and totals == stock and expected == actual and not end["chests"] and not end["entities"])
