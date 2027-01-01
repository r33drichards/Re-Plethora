"""Seeded miniature worlds. Only instruction and sensor observations reach the policy."""
from .world import World, HEADINGS, DIRECTIONS, add, compact, verify
from random import Random
from hashlib import sha256
from collections import Counter

GOALS={
'fuel-return':("Mine straight through the ore to bedrock. There is a fuel chest behind you below the floor with one coal. Return for fuel before you get stranded, then resume mining. Finish in the last cleared cell.",
               "Tunnel ahead to bedrock. There is one coal in a fuel chest under the passage behind you. Go back for fuel when needed and continue the tunnel.",
               "Finish mining the ore seam up to bedrock. A fuel chest behind the start contains one coal. Keep enough range to get back, refuel if needed and resume the job."),
'tunnel':("Tunnel straight through the seam to bedrock. Enter each space you clear.",
          "Bore ahead through every stone and ore block, moving into each opening. Stop at bedrock.",
          "Dig a straight tunnel. Finish in the last open cell before bedrock."),
'ore':("Mine the block ahead only if it is ore. Do not move.",
       "Dig the exposed ore in front if present. Leave all other rock alone.",
       "Extract only an ore directly ahead without moving."),
'repair':("Replace the damaged block ahead with one selected block.",
          "Repair the wall by swapping the front block for a block from slot one.",
          "Remove the block in front and install one selected block in its place."),
'column':("Build a column in front using the selected stack. Rise only between placements.",
          "Stack the selected blocks vertically ahead. Finish level with the top.",
          "Construct a pillar in front using all your blocks. Stay beside its highest block."),
'bridge':("Lay a straight bridge underfoot from the full selected stack. Finish over the last block.",
          "Build a level path below you, advancing between blocks until the selected stack is empty.",
          "Span the gap in a straight line with all selected blocks below you. End above the last one."),
'stairs':("Build rising stairs underfoot with every selected block. Rise then advance between steps.",
          "Place the whole stack as an ascending staircase below, moving up then forward between placements.",
          "Construct stairs below you. Use all blocks and climb before advancing between steps."),
'tree':("Cut the straight tree trunk in front from bottom to top. Leave leaves. Finish beside the top log space.",
        "Harvest all upright logs ahead as you climb. Stop after the highest log and spare the canopy.",
        "Chop each log in the trunk while rising. Stay level with the last cut and preserve the leaves."),
'timber':("Cut all trunk logs ahead from bottom to top, return down and deposit them in the chest below.",
          "Climb and harvest the vertical trunk. Descend to the starting chest and unload all logs.",
          "Harvest this tree trunk, then come back down and deliver the timber into the chest under the start."),
'wheat':("Harvest ripe wheat in front and replant. Leave immature plants untouched.",
         "Reap and reseed the wheat ahead only at age 7.",
         "If the wheat is mature, harvest it and plant a seed in its place."),
'carrots':("Harvest ripe carrots in front and replant. Leave immature plants untouched.",
           "Pick and replant carrots ahead only at age 7.",
           "If the carrot crop is mature, harvest it and plant a carrot in its place."),
'pickup':("Collect the loose stack ahead and deposit it into the chest below.",
          "Pick up the dropped items in front and unload them down into the chest.",
          "Transfer the loose items ahead into the chest underneath without moving."),
'delivery':("Deliver the selected stack into the adjacent chest. Keep the other items.",
            "Put the selected cargo into the chest in front or underneath.",
            "Deposit the selected items in the nearby chest and keep your other stack."),
'fuel':("Consume one selected coal if fuel is below 80. Otherwise do nothing.",
        "Refuel once only when fuel is less than 80.",
        "Use a single fuel item if the tank holds under 80 units."),
'beacon':("Face the gold block and move straight to the cell next to it. Do not mine it.",
          "Turn toward the gold marker and approach until it is directly in front.",
          "Walk up to the gold block along its axis. End facing it one block away."),
'sort':("Deposit only the logs in the chest below. Leave other supplies in place.",
        "Select the log stack, then unload it into the lower chest. Keep the rest.",
        "Send only your timber to the chest underneath. Leave the log slot selected."),
'blocked':("Move one block forward only if there is clear space and enough fuel.",
           "Advance one cell if unobstructed and fueled. Never dig.",
           "Go forward once if possible. Stay still if blocked or out of fuel.")
}
# Evaluation always faces north. Training sees south and west, development faces east.
def make(family,split,i):
    rng=Random(f'turtlebench-mc1/{family}/{split}/{i}')
    test=split=='test'
    face=2 if test else 3 if split=='dev' else i%2
    goal=GOALS[family][2 if test and i>=4 else (i//2 if not test else i)%2]
    n=([2,3,4,2,3,4][i] if test else 1+(i//2)%3)
    fuel=(1000+i*17 if test else rng.randrange(200,990))
    wood=rng.choice(['oak_log','spruce_log','birch_log']) if not test else ['mangrove_log','jungle_log','acacia_log'][i%3]
    mat=rng.choice(['cobblestone','bricks','oak_planks']) if not test else ['polished_andesite','glass','spruce_planks'][i%3]
    ore=rng.choice(['iron_ore','coal_ore','gold_ore']) if not test else ['copper_ore','diamond_ore'][i%2]
    blocks=[];items=[];drops=[];plan=[]
    def loc(d=1,h=0,side=0):
        return list(add((0,h,0),DIRECTIONS[(face+side)%4],d))
    def put(name,*args):
        blocks.append(loc(*args)+[name])
    if family=='fuel-return':
        distance=[8,8,9,7,8,9][i] if test else 2+i%5
        n=distance+4+(1 if test and i==4 else 0)
        fuel=80 if (i==1 if test else i%5==1) else distance+3
        put('chest',-distance,-1)
        for j in range(n):put('iron_ore',j+1)
        put('bedrock',n+1)
        plan=['dig','forward']
        if fuel<n:
            plan+=['back']*(distance+1)+['select2','suckDown','refuel','select1']+['forward']*(distance+1)
        plan+=['dig','forward']*(n-1)
    elif family=='tunnel':
        for j in range(n):
            put(ore if j%2==0 else 'stone',j+1)
            plan+=['dig','forward']
        put('bedrock',n+1)
    elif family=='ore':
        yes=(i%4 in (0,3))
        put(ore if yes else rng.choice(['stone','cobblestone','obsidian']))
        put(ore,1,0,1)
        if yes:plan=['dig']
    elif family=='repair':
        put('dirt' if i%2 else 'stone')
        items=[[1,mat,n]]
        plan=['dig','place']
    elif family in ('column','bridge','stairs'):
        items=[[1,mat,n]]
        if family=='column':
            plan=['place']+['up','place']*(n-1)
        else:
            for j in range(n if family=='bridge' else 1):put('air',j,-1)
            plan=['placeDown']+((['forward'] if family=='bridge' else ['up','forward'])+['placeDown'])*(n-1)
    elif family in ('tree','timber'):
        for h in range(n):put(wood,1,h)
        put(wood.replace('_log','_leaves')+'[persistent=true]',1,n)
        plan=['dig']+['up','dig']*(n-1)
        if family=='timber':
            put('chest',0,-1)
            plan+=['down']*(n-1)+['dropDown']
    elif family in ('wheat','carrots'):
        age=7 if i%4 in (0,3) else (6 if i%4==1 else 3)
        put('farmland[moisture=7]',1,-1)
        put(f'{family}[age={age}]')
        items=[[1,'wheat_seeds' if family=='wheat' else 'carrot',n]]
        if age==7:plan=['dig','place']
    elif family=='pickup':
        put('chest',0,-1)
        drops=[loc()+[wood if i%2 else 'apple',n]]
        plan=['suck','dropDown']
    elif family=='delivery':
        below=i%4 in (0,3)
        put('chest',0,-1) if below else put('chest')
        items=[[1,mat,n],[2,'apple',2]]
        plan=['dropDown' if below else 'drop']
    elif family=='fuel':
        fuel=([0,80,79,150,43,81][i] if test else (rng.randrange(80) if i%4 in (0,3) else rng.randrange(80,185)))
        items=[[1,'coal' if i%2 else 'charcoal',n]]
        if fuel<80:plan=['refuel']
    elif family=='beacon':
        direction=(0,1,-1,1,-1,0)[i%6]
        put('gold_block',n,0,direction)
        plan=({1:['turnRight'],-1:['turnLeft'],0:[]}[direction]+['forward']*(n-1))
    elif family=='sort':
        slot=1 if i%4 in (0,3) else 2
        items=sorted([[slot,wood,n],[3-slot,'cobblestone',n+2]])
        put('chest',0,-1)
        plan=([] if slot==1 else ['select2'])+['dropDown']
    elif family=='blocked':
        if i%3==1:put(rng.choice(['stone','bedrock',wood]))
        elif i%3==2:fuel=0
        else:plan=['forward']
    else:raise KeyError(family)
    # Untouched background block at an off-axis location, never a goal marker.
    blocks.append([2 if i%2 else -2,0,-2 if test else 2,rng.choice(['barrel','sandstone','bricks'])])
    fixture=dict(goal=goal,facing=HEADINGS[face],blocks=blocks,items=items,drops=drops,fuel=fuel,budget=16)
    if family=='fuel-return':
        fixture['fuelChest']=loc(-distance,-1)+['coal',1]
        fixture['budget']=64
    plan+=['stop']
    w=World(fixture)
    for a in plan:
        assert w.step(a),(family,split,i,w.errors)
    target={'state':w.state(),'allowed':[[op,list(p)] for op,p in w.edits]}
    assert verify(fixture,target,plan)['success']
    return fixture,plan,target

def dataset(split):
    for family in GOALS:
        for i in range({'train':36,'dev':8,'test':6}[split]):
            fixture,plan,target=make(family,split,i)
            yield {'id':f'{split}-{family}-{i:02d}','family':family,'fixture':fixture,'plan':plan,'target':target,
                   'new_wording':split=='test' and i>=4}

def print_splits():
    previous=set()
    for split in ('train','dev','test'):
        rows=list(dataset(split))
        keys={sha256(compact(r['fixture']).encode()).hexdigest() for r in rows}
        assert not keys.intersection(previous)
        previous|=keys
        print(split,len(rows),len(keys),sum(len(r['plan']) for r in rows),Counter(x for r in rows for x in r['plan']))
if __name__=='__main__':print_splits()
