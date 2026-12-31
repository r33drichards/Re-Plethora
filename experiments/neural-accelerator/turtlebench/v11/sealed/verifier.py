"""Independent rule and endpoint checks on raw observations, with no teacher dependency."""
from collections import Counter

from ...world import DIRECTIONS, HEADINGS, block_id


def predicate(rule, obs):
    """Translate scan coordinates to rows and columns using only the initial facing."""
    heading = HEADINGS.index(obs["facing"])
    fx,_,fz = DIRECTIONS[heading]
    rx,_,rz = DIRECTIONS[(heading+1)%4]
    marks = []
    for x,y,z,m in obs["blocks"]:
        if y or block_id(m) not in ("iron_block","diamond_block","gold_block","emerald_block","stone"):
            continue
        marks.append((x*fx+z*fz,x*rx+z*rz,block_id(m)))
    rows = sorted({d for d,_,_ in marks})
    columns = sorted({c for _,c,_ in marks})
    if len(rows)!=3 or len(columns)!=5:
        raise ValueError("Invalid counting panel")
    close = Counter(m for d,_,m in marks if d==rows[0])
    far = Counter(m for d,_,m in marks if d==rows[-1])
    left = Counter(m for _,c,m in marks if c<0)
    right = Counter(m for _,c,m in marks if c>0)
    middle = Counter(m for _,c,m in marks if c==columns[2])
    west = Counter(m for _,c,m in marks if c==columns[0])
    east = Counter(m for _,c,m in marks if c==columns[-1])
    slots = {i:n for i,_,n in obs["items"]}

    gold,iron,emerald,diamond = "gold_block","iron_block","emerald_block","diamond_block"
    close_left = Counter(m for d,c,m in marks if d==rows[0] and c<0)
    close_right = Counter(m for d,c,m in marks if d==rows[0] and c>0)
    far_left = Counter(m for d,c,m in marks if d==rows[-1] and c<0)
    far_right = Counter(m for d,c,m in marks if d==rows[-1] and c>0)
    return {
        "diamond-flanks": left[diamond]>right[diamond],
        "gold-fold": close[gold]<far[gold],
        "iron-outer": east[iron]==west[iron],
        "emerald-columns": west[emerald]>=middle[emerald],
        "iron-flanks": right[iron]>left[iron],
        "diamond-fold": far[diamond]<close[diamond],
        "gold-axis": middle[gold]==east[gold],
        "emerald-rows": close[emerald]<=far[emerald],
        "west-cross": west[iron]>right[gold],
        "emerald-cross": right[emerald]<middle[diamond],
        "near-cross": close[diamond]==left[emerald],
        "gold-cross": left[gold]>=far[iron],
        "far-cross": far[emerald]>east[iron],
        "center-cross": middle[iron]<close[gold],
        "east-cross": east[gold]==far[diamond],
        "diamond-cross": left[diamond]<=close[emerald],
        "near-west": close_left[gold]>far_right[iron],
        "far-east": far_right[emerald]==close_left[diamond],
        "far-west": far_left[iron]<close_right[gold],
        "near-east": close_right[diamond]>=far_left[emerald],
        "striped-east": close_right[iron]>far_right[iron],
        "striped-west": close_left[emerald]==far_left[emerald],
        "near-split": close_left[gold]<close_right[gold],
        "far-split": far_right[diamond]<=far_left[diamond],
        "gold-difference": left[gold]-right[gold]==middle[iron],
        "iron-sum": close[iron]+far[iron]>left[emerald],
        "emerald-twice": right[emerald]>middle[gold]+left[diamond],
        "east-difference": east[iron]==slots[2]-close[diamond],
        "near-far": slots[1]<close[diamond]+far[gold],
        "nested-sum": close_right[gold]+far_left[emerald]>=middle[iron],
        "iron-difference": left[diamond]<=close[iron]-far[iron],
        "signed-pair": middle[iron]+right[gold]==far[emerald]+left[diamond],
    }[rule]


def satisfies(rule, group, alternatives, obs, end):
    """Check the entire endpoint against the independently measured true/false branch."""
    job = alternatives[0 if predicate(rule,obs) else 1]
    op,d = divmod(job,6)
    heading = HEADINGS.index(obs["facing"])
    cell = DIRECTIONS[(heading+d)%4] if d<4 else (0,1 if d==4 else -1,0)
    blocks = {tuple(row[:3]):block_id(row[3]) for row in obs["blocks"]}
    below = (0,-1,0)
    if obs["floor"]!="grass_block":
        blocks[below] = block_id(obs["floor"])
    stock = {slot:[material,n] for slot,material,n in obs["items"]}
    pos, fuel = (0,0,0), obs["fuel"]
    if op==0:
        if blocks.pop(cell,None)!="iron_ore":
            return False
        if cell==below:
            blocks[cell] = "air"
        stock[3] = ["raw_iron",1]
    elif op==1:
        if d>=4 or cell in blocks:
            return False
        pos, fuel = cell, fuel-1
    elif op in (2,3):
        slot = op-1
        material = ("bricks","glass")[op-2]
        if blocks.get(cell,"air")!="air" or stock[slot][0]!=material or stock[slot][1]<1:
            return False
        blocks[cell] = material
        stock[slot][1] -= 1
    else:
        return False
    actual = {tuple(row[:3]):block_id(row[3]) for row in end["blocks"]}
    return (tuple(end["pos"])==pos and end["fuel"]==fuel
            and end["slot"]==obs["slot"] and end["facing"]==obs["facing"]
            and sorted(end["items"])==[[s,*info] for s,info in sorted(stock.items()) if info[1]]
            and blocks==actual and not end["chests"] and not end["entities"])
