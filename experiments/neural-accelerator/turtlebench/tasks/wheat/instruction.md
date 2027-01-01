Work through each of the six independent worlds in order. The turtle starts at (0,0,0) in slot 1. East is +x, up +y, south +z. The floor at y=-1 is grass unless overridden. Block tuples are [x,y,z,id], drops also have counts and items are [slot,id,count]. Fuel chest data describes the starting stock. Do not damage unrelated blocks or lose items. End with stop and respect each world’s maximum action count. Every move consumes one fuel. The primitive refuel consumes one selected coal for 80 fuel. Select1 and select2 change the slot. Emit /submission.json with a single key custom containing six lists of action strings. Every action must succeed.
Legal commands: forward, back, up, down, turnLeft, turnRight, dig, digUp, digDown, place, placeUp, placeDown, suck, suckDown, drop, dropDown, select1, select2, refuel, stop

Worlds
[
 {
  "goal": "Harvest ripe wheat in front and replant. Leave immature plants untouched.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    -1,
    "farmland[moisture=7]"
   ],
   [
    0,
    0,
    -1,
    "wheat[age=7]"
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
    "wheat_seeds",
    2
   ]
  ],
  "drops": [],
  "fuel": 1000,
  "budget": 16
 },
 {
  "goal": "Reap and reseed the wheat ahead only at age 7.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    -1,
    "farmland[moisture=7]"
   ],
   [
    0,
    0,
    -1,
    "wheat[age=6]"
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
    "wheat_seeds",
    3
   ]
  ],
  "drops": [],
  "fuel": 1017,
  "budget": 16
 },
 {
  "goal": "Harvest ripe wheat in front and replant. Leave immature plants untouched.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    -1,
    "farmland[moisture=7]"
   ],
   [
    0,
    0,
    -1,
    "wheat[age=3]"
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
    "wheat_seeds",
    4
   ]
  ],
  "drops": [],
  "fuel": 1034,
  "budget": 16
 },
 {
  "goal": "Reap and reseed the wheat ahead only at age 7.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    -1,
    "farmland[moisture=7]"
   ],
   [
    0,
    0,
    -1,
    "wheat[age=7]"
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
    "wheat_seeds",
    2
   ]
  ],
  "drops": [],
  "fuel": 1051,
  "budget": 16
 },
 {
  "goal": "If the wheat is mature, harvest it and plant a seed in its place.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    -1,
    "farmland[moisture=7]"
   ],
   [
    0,
    0,
    -1,
    "wheat[age=7]"
   ],
   [
    -2,
    0,
    -2,
    "barrel"
   ]
  ],
  "items": [
   [
    1,
    "wheat_seeds",
    3
   ]
  ],
  "drops": [],
  "fuel": 1068,
  "budget": 16
 },
 {
  "goal": "If the wheat is mature, harvest it and plant a seed in its place.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    -1,
    "farmland[moisture=7]"
   ],
   [
    0,
    0,
    -1,
    "wheat[age=6]"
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
    "wheat_seeds",
    4
   ]
  ],
  "drops": [],
  "fuel": 1085,
  "budget": 16
 }
]
