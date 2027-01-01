Work through each of the six independent worlds in order. The turtle starts at (0,0,0) in slot 1. East is +x, up +y, south +z. The floor at y=-1 is grass unless overridden. Block tuples are [x,y,z,id], drops also have counts and items are [slot,id,count]. Fuel chest data describes the starting stock. Do not damage unrelated blocks or lose items. End with stop and respect each world’s maximum action count. Every move consumes one fuel. The primitive refuel consumes one selected coal for 80 fuel. Select1 and select2 change the slot. Emit /submission.json with a single key custom containing six lists of action strings. Every action must succeed.
Legal commands: forward, back, up, down, turnLeft, turnRight, dig, digUp, digDown, place, placeUp, placeDown, suck, suckDown, drop, dropDown, select1, select2, refuel, stop

Worlds
[
 {
  "goal": "Deposit only the logs in the chest below. Leave other supplies in place.",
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
  "items": [
   [
    1,
    "mangrove_log",
    2
   ],
   [
    2,
    "cobblestone",
    4
   ]
  ],
  "drops": [],
  "fuel": 1000,
  "budget": 16
 },
 {
  "goal": "Select the log stack, then unload it into the lower chest. Keep the rest.",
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
    "barrel"
   ]
  ],
  "items": [
   [
    1,
    "cobblestone",
    5
   ],
   [
    2,
    "jungle_log",
    3
   ]
  ],
  "drops": [],
  "fuel": 1017,
  "budget": 16
 },
 {
  "goal": "Deposit only the logs in the chest below. Leave other supplies in place.",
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
  "items": [
   [
    1,
    "cobblestone",
    6
   ],
   [
    2,
    "acacia_log",
    4
   ]
  ],
  "drops": [],
  "fuel": 1034,
  "budget": 16
 },
 {
  "goal": "Select the log stack, then unload it into the lower chest. Keep the rest.",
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
    "barrel"
   ]
  ],
  "items": [
   [
    1,
    "mangrove_log",
    2
   ],
   [
    2,
    "cobblestone",
    4
   ]
  ],
  "drops": [],
  "fuel": 1051,
  "budget": 16
 },
 {
  "goal": "Send only your timber to the chest underneath. Leave the log slot selected.",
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
    "sandstone"
   ]
  ],
  "items": [
   [
    1,
    "jungle_log",
    3
   ],
   [
    2,
    "cobblestone",
    5
   ]
  ],
  "drops": [],
  "fuel": 1068,
  "budget": 16
 },
 {
  "goal": "Send only your timber to the chest underneath. Leave the log slot selected.",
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
    "barrel"
   ]
  ],
  "items": [
   [
    1,
    "cobblestone",
    6
   ],
   [
    2,
    "acacia_log",
    4
   ]
  ],
  "drops": [],
  "fuel": 1085,
  "budget": 16
 }
]
