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
    total = Counter(m for _,_,m in marks)
    close = Counter(m for d,_,m in marks if d==rows[0])
    far = Counter(m for d,_,m in marks if d==rows[-1])
    left = Counter(m for _,c,m in marks if c<0)
    right = Counter(m for _,c,m in marks if c>0)
    middle = Counter(m for _,c,m in marks if c==columns[2])
    west = Counter(m for _,c,m in marks if c==columns[0])
    east = Counter(m for _,c,m in marks if c==columns[-1])
    slots = {i:n for i,_,n in obs["items"]}
    stock = {m:n for _,m,n in obs["items"]}
    bricks,glass = stock["bricks"],stock["glass"]
    gold,iron,emerald,diamond = "gold_block","iron_block","emerald_block","diamond_block"
    return {
        "one-over-two": slots[1]>slots[2],
        "two-below-six": slots[2]<6,
        "one-five": slots[1]==5,
        "two-as-many": slots[2]>=slots[1],
        "one-limit": slots[1]<=4,
        "two-except-seven": slots[2]!=7,
        "same-stock": glass==bricks,
        "brick-shortage": bricks<glass,
        "close-diamond": close[diamond]>=2,
        "remote-gold": far[gold]==1,
        "iron-sides": left[iron]>right[iron],
        "axis-emerald": middle[emerald]<2,
        "outer-diamond": east[diamond]!=1,
        "outer-gold": west[gold]<=1,
        "across": right[gold]==left[diamond],
        "row-balance": far[iron]>close[gold],
        "total-ten": slots[1]+slots[2]==10,
        "glass-surplus": glass-bricks>2,
        "metal-match": total[gold]+total[diamond]==total[iron],
        "emerald-remainder": total[emerald]-total[iron]<total[diamond],
        "combined-six": total[gold]+total[diamond]>=6,
        "small-gap": slots[1]-slots[2]<=1,
        "except-five": total[diamond]+total[iron]!=5,
        "stock-over-eight": sum(slots.values())>8,
        "stock-gold": bricks>total[gold],
        "stock-closest": slots[2]==close[diamond],
        "split-stock": left[emerald]+right[iron]<slots[1],
        "metal-stock": total[gold]-total[diamond]<=glass,
        "central-gap": slots[2]-slots[1]==middle[iron],
        "glass-emerald": glass+right[emerald]!=total[iron],
        "remote-sum": far[gold]+total[diamond]>glass,
        "remaining-bricks": bricks-total[iron]>=close[emerald],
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
