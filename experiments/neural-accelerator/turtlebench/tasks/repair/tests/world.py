"""Deterministic CC subset for fast evaluation. No model, task IDs or target states here."""
from copy import deepcopy
from collections import Counter
import json
HEADINGS = ['south','west','north','east']
DIRECTIONS = [(0,0,1),(-1,0,0),(0,0,-1),(1,0,0)]
ACTIONS = ['forward','back','up','down','turnLeft','turnRight','dig','digUp','digDown',
           'place','placeUp','placeDown','suck','suckDown','drop','dropDown','select1','select2','refuel','stop']
def add(p,v,n=1): return tuple(x+n*y for x,y in zip(p,v))
def block_id(s): return s.split('[')[0]
def compact(obj): return json.dumps(obj,separators=(',',':'),sort_keys=True)
def command(a): return ['select',int(a[-1])] if a.startswith('select') else ['refuel',1] if a=='refuel' else a

class World:
    def __init__(self, fixture):
        self.pos=(0,0,0)
        self.face=HEADINGS.index(fixture['facing'])
        self.fuel=fixture['fuel']
        self.blocks={(x,y,z):name for x,y,z,name in fixture['blocks']}
        self.drops={(x,y,z):[n,c] for x,y,z,n,c in fixture['drops']}
        self.items={s:[n,c] for s,n,c in fixture['items']}
        self.cargo={}
        self.depot=None
        if 'fuelChest' in fixture:
            x,y,z,name,count=fixture['fuelChest']
            self.depot=(x,y,z)
            self.cargo[self.depot]=Counter({name:count})
        self.slot=1
        self.previous='start'
        self.edits=[]
        self.stopped=False
        self.errors=[]

    def block(self,p):
        return self.blocks.get(p,'grass_block' if p[1]==-1 else 'air')

    def receive(self,name,count=1):
        order=[self.slot]+[i for i in range(1,17) if i!=self.slot]
        for s in order:
            if s not in self.items or self.items[s][0]==name:
                n=self.items.get(s,[name,0])[1]+count
                assert n<=64
                self.items[s]=[name,n]
                return
        raise ValueError("no space")

    def consume(self):
        self.items[self.slot][1]-=1
        if not self.items[self.slot][1]:del self.items[self.slot]

    def step(self,a):
        if a not in ACTIONS or self.stopped or self.errors:raise ValueError("invalid action or terminal state")
        self.previous=a
        forward=DIRECTIONS[self.face]
        offset=(0,1,0) if a.endswith('Up') else (0,-1,0) if a.endswith('Down') else forward
        p=add(self.pos,offset)
        value=self.block(p)
        name=block_id(value)
        selected=self.items.get(self.slot,['',0])[0]
        def fail(reason):
            self.errors.append(reason)
            return False
        if a=='stop':self.stopped=True
        elif a.startswith('select'):self.slot=int(a[-1])
        elif a.startswith('turn'):self.face=(self.face+(1 if a=='turnRight' else -1))%4
        elif a in ['forward','back','up','down']:
            dst=add(self.pos,{'forward':forward,'back':tuple(-v for v in forward),'up':(0,1,0),'down':(0,-1,0)}[a])
            if self.fuel<=0:return fail('no fuel')
            if max(abs(dst[0]),abs(dst[2]))>14 or dst[1]<0 or dst[1]>6:return fail('outside fixture')
            if self.block(dst)!='air':return fail('blocked')
            self.pos=dst
            self.fuel-=1
        elif a.startswith('dig'):
            if name in ('air','bedrock','chest','farmland','grass_block','gold_block','barrel','obsidian'):
                return fail('missing or protected block')
            self.edits.append(('dig',p))
            self.blocks[p]='air'
            if name in ('wheat','carrots'):
                if 'age=7' not in value:return fail('immature crop')
                self.receive('wheat' if name=='wheat' else 'carrot',1 if name=='wheat' else 2)
            else:
                self.receive({'stone':'cobblestone','iron_ore':'raw_iron','coal_ore':'coal','copper_ore':'raw_copper',
                              'gold_ore':'raw_gold','diamond_ore':'diamond'}.get(name,name))
        elif a.startswith('place'):
            if not selected or name!='air':return fail('no material or occupied')
            placed=selected
            if selected in ('wheat_seeds','carrot'):
                if block_id(self.block(add(p,(0,-1,0))))!='farmland':return fail('not farmland')
                placed=('wheat' if selected=='wheat_seeds' else 'carrots')+'[age=0]'
            elif selected not in ('bricks','cobblestone','stone','oak_planks','spruce_planks','glass','sandstone','polished_andesite','dirt'):
                return fail('not a building item')
            self.edits.append(('place',p))
            self.blocks[p]=placed
            self.consume()
        elif a.startswith('drop'):
            if name!='chest' or not selected:return fail('missing chest or stack')
            out=self.cargo.setdefault(p,Counter())
            out[selected]+=self.items.pop(self.slot)[1]
        elif a.startswith('suck'):
            if name=='chest':
                if not self.cargo.get(p):return fail('empty chest')
                item,count=self.cargo[p].popitem()
                self.receive(item,count)
            else:
                if p not in self.drops:return fail('no loose items')
                self.receive(*self.drops.pop(p))
        elif a=='refuel':
            if selected not in ('coal','charcoal'):return fail('not fuel')
            self.consume()
            self.fuel+=80
        return True

    def observe(self):
        # Same relative coordinates as the CC sensor, plus crop age and immediate floor type.
        offset=lambda p:[a-b for a,b in zip(p,self.pos)]
        return dict(pos=list(self.pos),facing=HEADINGS[self.face],fuel=self.fuel,slot=self.slot,
            fuel_chest=offset(self.depot) if self.depot else None,
            items=[[s,n,c] for s,(n,c) in sorted(self.items.items())],
            blocks=[[*offset(p),n] for p,n in sorted(self.blocks.items()) if n!='air'],
            floor=self.block(add(self.pos,(0,-1,0))),
            entities=[[*offset(p),n,c] for p,(n,c) in sorted(self.drops.items())],previous=self.previous)

    def state(self):
        return dict(pos=list(self.pos),facing=HEADINGS[self.face],fuel=self.fuel,slot=self.slot,
            items=[[s,n,c] for s,(n,c) in sorted(self.items.items())],
            blocks=[[*p,n] for p,n in sorted(self.blocks.items()) if n!=('grass_block' if p[1]==-1 else 'air')],
            entities=[[*p,n,c] for p,(n,c) in sorted(self.drops.items())],
            chests=[[*p,dict(v)] for p,v in sorted(self.cargo.items())])

def request(goal,obs):
    def coords(rows):
        return ';'.join(','.join(map(str,r)) for r in rows) or '-'
    if obs['fuel_chest'] is not None:
        goal+=f" Fuel chest offset {coords([obs['fuel_chest']])}."
    return (goal+' One action.\n'+f"xyz {coords([obs['pos']])} {obs['facing']} fuel {obs['fuel']} slot {obs['slot']} last {obs['previous']}\n"
        f"inventory {coords(obs['items'])}\nbelow {obs['floor']}\nblocks dx,dy,dz,id {coords(obs['blocks'])}\nitems {coords(obs['entities'])}")

def verify(fixture,target,commands):
    w=World(fixture)
    legal=isinstance(commands,list) and 0<len(commands)<=fixture['budget']
    if legal:
        for a in commands:
            if not isinstance(a,str) or a not in ACTIONS or w.stopped:
                legal=False
                break
            if not w.step(a):break
    result=w.state()
    differences=[k for k in target['state'] if result[k]!=target['state'][k]]
    unauthorized=any([op,list(p)] not in target['allowed'] for op,p in w.edits)
    ok=legal and not w.errors and w.stopped and not differences and not unauthorized
    return dict(success=ok,legal=legal,errors=w.errors,stopped=w.stopped,diff=differences,
        unauthorized_edit=unauthorized,steps=len(commands) if isinstance(commands,list) else 0,end=result)
