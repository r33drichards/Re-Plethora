"""Independent arithmetic labels from world coordinates and actual stock."""
from collections import Counter

from ...world import DIRECTIONS, HEADINGS, block_id


def reference(rule, obs):
    heading = HEADINGS.index(obs["facing"])
    fx,_,fz = DIRECTIONS[heading]
    rx,_,rz = DIRECTIONS[(heading+1)%4]
    marks = [(x*fx+z*fz,x*rx+z*rz,block_id(m)) for x,y,z,m in obs["blocks"]
             if not y and block_id(m) in ("iron_block","diamond_block","gold_block","emerald_block")]
    if len({r for r,_,_ in marks})!=3 or len({c for _,c,_ in marks})!=5:
        raise ValueError("Incomplete panel")
    left = Counter(m for _,c,m in marks if c<0)
    right = Counter(m for _,c,m in marks if c>0)
    center = Counter(m for _,c,m in marks if c==0)
    near = Counter(m for r,_,m in marks if r==3)
    far = Counter(m for r,_,m in marks if r==5)
    # Weight outer columns twice by adding one extra count per outer cell.
    west = left + Counter(m for _,c,m in marks if c==-2)
    east = right + Counter(m for _,c,m in marks if c==2)
    stock = {slot:n for slot,_,n in obs["items"]}
    g,d,i,e = "gold_block","diamond_block","iron_block","emerald_block"

    def gap(a,b):
        return max(a,b)-min(a,b)

    return {
        "gold-double": (left[g]+left[g],">",right[i]),
        "triple-row": (3*far[d],"<=",near[e]),
        "double-right": (right[e]+right[e],"=",stock[1]),
        "iron-triple": (3*left[i],"<",stock[2]),
        "product-sides": (right[g]*left[d],">=",stock[1]),
        "product-front": (near[e]*far[i],">",stock[2]),
        "product-axis": (center[d]*left[g],"=",stock[1]),
        "product-flanks": (right[i]*left[e],"<",stock[2]),
        "iron-spread": (gap(left[i],right[i]),">",1),
        "gold-spread": (gap(near[g],far[g]),"<=",1),
        "diamond-spread": (gap(right[d],left[e]),"=",2),
        "emerald-spread": (gap(right[e],left[i]),">=",2),
        "gap-stock": (gap(center[g],stock[1]),"<",2),
        "stock-spread": (gap(stock[2],left[d]),">",1),
        "display-spread": (gap(left[e],right[g]),"<",far[i]),
        "iron-diamond-gap": (gap(near[i],far[d]),">=",center[g]),
        "gold-reach": (west[g],">",east[g]),
        "iron-reach": (east[i],"=",west[i]),
        "emerald-reach": (west[e],"<",east[e]),
        "diamond-reach": (west[d],"=",east[d]),
        "emerald-balance": (east[e],"<=",west[e]),
        "diamond-balance": (east[d],">=",west[d]),
        "iron-balance": (west[i],">",east[i]),
        "gold-balance": (east[g],"<",west[g]),
        "old-iron": None, "old-gold": None,
        "future-diamond": None, "future-emerald": None,
        "remote-iron": None, "remote-diamond": None,
        "undefined-gold": None, "undefined-emerald": None,
    }[rule]


def predicate(rule, obs):
    measurement = reference(rule,obs)
    if measurement is None:
        return None
    a,op,b = measurement
    return {"=":a==b,"<":a<b,">":a>b,">=":a>=b,"<=":a<=b}[op]


def satisfies(rule, group, alternatives, obs, end):
    """Check the entire endpoint against the independently measured true/false branch."""
    truth = predicate(rule,obs)
    if (group=="unsupported")!=(truth is None):
        return False
    job = -1 if truth is None else alternatives[0 if truth else 1]
    op,d = divmod(job,6)
    heading = HEADINGS.index(obs["facing"])
    cell = DIRECTIONS[(heading+d)%4] if d<4 else (0,1 if d==4 else -1,0)
    blocks = {tuple(row[:3]):block_id(row[3]) for row in obs["blocks"]}
    below = (0,-1,0)
    if obs["floor"]!="grass_block":
        blocks[below] = block_id(obs["floor"])
    stock = {slot:[material,n] for slot,material,n in obs["items"]}
    pos, fuel = (0,0,0), obs["fuel"]
    if job==-1:
        pass
    elif op==0:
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
