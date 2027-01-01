"""Training-only variations. The two new evaluation phrasings per family live elsewhere."""
from .scenes import dataset, GOALS
from .world import World

MORE = {
'fuel-return': [
'Keep mining straight ahead until the unbreakable end. Coal is available in a fuel chest behind you under the path. Double back for it and carry on if you would run dry.',
'Watch your range as you dig through to bedrock and advance. A fuel chest is under the floor to the rear. Visit it for coal if necessary and get back to work.',
'Excavate the iron tunnel all the way to bedrock. One coal in the chest below the path back home can refuel you if needed.',
'Keep enough fuel for the trip back to the supply chest behind you. Take coal from below when short, then continue digging forward and entering each gap until bedrock.'],
'tunnel': ['Dig onward as far as bedrock and walk into the final opening.', 'Clear a corridor ahead and walk through it until you face bedrock.', 'Keep breaking and advancing until stopped by bedrock.', 'Excavate a horizontal passage. Move into each mined space, right up to bedrock.'],
'ore': ['Stay put and break just the mineral ore in front, if any.', 'Get the facing ore block. Leave plain stone intact.', 'Check the block in front. Only mine ore and stay here.', 'No movement. Take the ore ahead if there is any.'],
'repair': ['Patch the wall ahead with your current material.', 'Break the front block and put one from inventory there.', 'Swap out the bad block directly ahead with the selected material.', 'Fix this wall by replacing one block in front.'],
'column': ['Make a vertical tower in front and stay beside the final block.', 'Use every block to raise a pillar ahead, climbing alongside.', 'Place blocks one above another in front. Stay even with the highest.', 'Put the entire stack in a vertical line ahead and rise between blocks.'],
'stairs': ['Make an upward flight of steps under you. Use all the material. Climb then walk after each but the last.', 'Build steps underneath, moving higher then forward after each except the final one.', 'Make stairs that go up as you go forward. End on the last step.', 'Lay an ascending stairway below. Use every block, moving up then ahead between blocks.'],
'bridge': ['Cross the gap by placing the stack straight beneath you. Stay above the end.', 'Pave the way across using all the blocks below. Keep level.', 'Run a flat line of blocks underneath while moving forward between placements.', 'Lay a walkway over the void in front. Use the whole stack and finish on it.'],
'tree': ['Climb as you fell the trunk in front and stop at the top. Spare the foliage.', 'Get every log in the vertical tree. Remain aloft beside the canopy without breaking leaves.', 'Chop the tree upwards and stay beside the highest cut. Keep leaves.', 'Take the wood ahead as you rise. End at the top without harming foliage.'],
'timber': ['Fell the upright tree and bring its logs down to the starting chest.', 'Take the whole trunk in front. Come down and put all wood into storage underneath.', 'Climb up cutting every log. Come home and drop the logs in the chest below.', 'Gather the tree wood and return it to the lower chest.'],
'wheat': ['Reap and sow only fully grown wheat.', 'Collect mature wheat and replace it with seeds. Wait for age seven.', 'If the wheat ahead is ready then cut it and plant more.', 'Farm the wheat directly ahead when ripe and sow again.'],
'carrots': ['Pick fully grown carrots only and plant another.', 'Reap the carrot plant if ready and reseed it.', 'Farm mature carrots ahead, planting one back.', 'Pull and replant the carrots when fully ripe.'],
'pickup': ['Gather the dropped stack ahead and store it below.', 'Scoop up the loose goods in front and drop into storage underneath.', 'Put the item on the ground ahead into the lower chest.', 'Take the pile in front and stash it in the chest underneath.'],
'delivery': ['Unload just the current slot into the chest.', 'Give the contents of the active slot to the chest next to you.', 'Store the active stack nearby without disturbing other slots.', 'Empty this slot into the available chest.'],
'fuel': ['Burn one coal or charcoal if below 80 fuel.', 'If fuel is under 80 top up once from the current slot.', 'Use exactly one piece of fuel when lower than 80.', 'At 80 or higher stop. Otherwise refuel with one selected item.'],
'beacon': ['Head to the gold block and face it from next door.', 'Approach the gold in a straight line until it is right ahead.', 'Find gold, turn to face it, and stop just short of it.', 'Stand immediately beside the golden marker looking toward it.'],
'sort': ['Choose the wood logs and give them to the chest underneath.', 'Store the timber below keeping nonwood items.', 'Find the stack of logs in your slots and deposit that alone downward.', 'Put all logs in the lower chest and keep the other cargo.'],
'blocked': ['Try a single step straight ahead if free and fuel permits.', 'Check for obstacles and fuel. Move forward one safe step or stay here.', 'Without breaking anything, advance once if you can.', 'Take one step ahead unless something is in the way or fuel is empty.']
}
def wordings():
    assert set(MORE)==set(GOALS)
    result={k:[*v[:2],*MORE[k]] for k,v in GOALS.items()}
    assert not set(g[2] for g in GOALS.values()).intersection(s for ss in result.values() for s in ss)
    return result

def trajectories():
    for row in dataset('train'):
        yield row
        f=row['fixture']
        tag=row['family']
        i=int(row['id'][-2:])
        # Vary stock, fuel and height independently of instruction. In particular
        # a turtle at zero may still burn fuel. A move cannot succeed at zero.
        if tag=='fuel':
            for fuel in (0,1,79,80,81):
                yield dict(row,fixture=dict(f,fuel=fuel),plan=(['refuel'] if fuel<80 else [])+['stop'])
        elif tag=='tunnel':
            from .world import HEADINGS,DIRECTIONS
            direction=DIRECTIONS[HEADINGS.index(f['facing'])]
            size=4+i%4
            blocks=[[j*direction[0],0,j*direction[2],('stone' if j%2==0 else 'iron_ore') if j<=size else 'bedrock'] for j in range(1,size+2)]
            yield dict(row,fixture=dict(f,blocks=blocks),plan=['dig','forward']*size+['stop'])
        # Same visible start can call for different actions depending on intent.
        if tag=='timber':
            yield dict(row,family='tree',plan=row['plan'][:row['plan'].index('dropDown')-row['plan'].count('down')]+['stop'])
        if tag=='tunnel':
            yield dict(row,family='ore',plan=['dig','stop'])
        if tag=='bridge':
            n=f['items'][0][2]
            yield dict(row,family='stairs',plan=['placeDown']+['up','forward','placeDown']*(n-1)+['stop'])
