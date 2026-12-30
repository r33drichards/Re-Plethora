Work through each of the six independent worlds in order. The turtle starts at (0,0,0) in slot 1. East is +x, up +y, south +z. The floor at y=-1 is grass unless overridden. Block tuples are [x,y,z,id], drops also have counts and items are [slot,id,count]. Fuel chest data describes the starting stock. Do not damage unrelated blocks or lose items. End with stop and respect each world’s maximum action count. Every move consumes one fuel. The primitive refuel consumes one selected coal for 80 fuel. Select1 and select2 change the slot. Emit /submission.json with a single key custom containing six lists of action strings. Every action must succeed.
Legal commands: forward, back, up, down, turnLeft, turnRight, dig, digUp, digDown, place, placeUp, placeDown, suck, suckDown, drop, dropDown, select1, select2, refuel, stop

Worlds
[
 {
  "goal": "Collect the loose stack ahead and deposit it into the chest below.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "chest"
   ],
   [
    -2,
    0,
    -2,
    "barrel"
   ]
  ],
  "items": [],
  "drops": [
   [
    0,
    0,
    -1,
    "apple",
    2
   ]
  ],
  "fuel": 1000,
  "budget": 16
 },
 {
  "goal": "Pick up the dropped items in front and unload them down into the chest.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "chest"
   ],
   [
    2,
    0,
    -2,
    "bricks"
   ]
  ],
  "items": [],
  "drops": [
   [
    0,
    0,
    -1,
    "jungle_log",
    3
   ]
  ],
  "fuel": 1017,
  "budget": 16
 },
 {
  "goal": "Collect the loose stack ahead and deposit it into the chest below.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "chest"
   ],
   [
    -2,
    0,
    -2,
    "bricks"
   ]
  ],
  "items": [],
  "drops": [
   [
    0,
    0,
    -1,
    "apple",
    4
   ]
  ],
  "fuel": 1034,
  "budget": 16
 },
 {
  "goal": "Pick up the dropped items in front and unload them down into the chest.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "chest"
   ],
   [
    2,
    0,
    -2,
    "sandstone"
   ]
  ],
  "items": [],
  "drops": [
   [
    0,
    0,
    -1,
    "mangrove_log",
    2
   ]
  ],
  "fuel": 1051,
  "budget": 16
 },
 {
  "goal": "Transfer the loose items ahead into the chest underneath without moving.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "chest"
   ],
   [
    -2,
    0,
    -2,
    "bricks"
   ]
  ],
  "items": [],
  "drops": [
   [
    0,
    0,
    -1,
    "apple",
    3
   ]
  ],
  "fuel": 1068,
  "budget": 16
 },
 {
  "goal": "Transfer the loose items ahead into the chest underneath without moving.",
  "facing": "north",
  "blocks": [
   [
    0,
    -1,
    0,
    "chest"
   ],
   [
    2,
    0,
    -2,
    "sandstone"
   ]
  ],
  "items": [],
  "drops": [
   [
    0,
    0,
    -1,
    "acacia_log",
    4
   ]
  ],
  "fuel": 1085,
  "budget": 16
 }
]
