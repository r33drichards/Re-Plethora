Work through each of the six independent worlds in order. The turtle starts at (0,0,0) in slot 1. East is +x, up +y, south +z. The floor at y=-1 is grass unless overridden. Block tuples are [x,y,z,id], drops also have counts and items are [slot,id,count]. Fuel chest data describes the starting stock. Do not damage unrelated blocks or lose items. End with stop and respect each world’s maximum action count. Every move consumes one fuel. The primitive refuel consumes one selected coal for 80 fuel. Select1 and select2 change the slot. Emit /submission.json with a single key custom containing six lists of action strings. Every action must succeed.
Legal commands: forward, back, up, down, turnLeft, turnRight, dig, digUp, digDown, place, placeUp, placeDown, suck, suckDown, drop, dropDown, select1, select2, refuel, stop

Worlds
[
 {
  "goal": "Build rising stairs underfoot with every selected block. Rise then advance between steps.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "air"
   ],
   [
    -2,
    0,
    -2,
    "bricks"
   ]
  ],
  "items": [
   [
    1,
    "polished_andesite",
    2
   ]
  ],
  "drops": [],
  "fuel": 1000,
  "budget": 16
 },
 {
  "goal": "Place the whole stack as an ascending staircase below, moving up then forward between placements.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "air"
   ],
   [
    2,
    0,
    -2,
    "sandstone"
   ]
  ],
  "items": [
   [
    1,
    "glass",
    3
   ]
  ],
  "drops": [],
  "fuel": 1017,
  "budget": 16
 },
 {
  "goal": "Build rising stairs underfoot with every selected block. Rise then advance between steps.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "air"
   ],
   [
    -2,
    0,
    -2,
    "sandstone"
   ]
  ],
  "items": [
   [
    1,
    "spruce_planks",
    4
   ]
  ],
  "drops": [],
  "fuel": 1034,
  "budget": 16
 },
 {
  "goal": "Place the whole stack as an ascending staircase below, moving up then forward between placements.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "air"
   ],
   [
    2,
    0,
    -2,
    "barrel"
   ]
  ],
  "items": [
   [
    1,
    "polished_andesite",
    2
   ]
  ],
  "drops": [],
  "fuel": 1051,
  "budget": 16
 },
 {
  "goal": "Construct stairs below you. Use all blocks and climb before advancing between steps.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "air"
   ],
   [
    -2,
    0,
    -2,
    "sandstone"
   ]
  ],
  "items": [
   [
    1,
    "glass",
    3
   ]
  ],
  "drops": [],
  "fuel": 1068,
  "budget": 16
 },
 {
  "goal": "Construct stairs below you. Use all blocks and climb before advancing between steps.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "air"
   ],
   [
    2,
    0,
    -2,
    "bricks"
   ]
  ],
  "items": [
   [
    1,
    "spruce_planks",
    4
   ]
  ],
  "drops": [],
  "fuel": 1085,
  "budget": 16
 }
]
