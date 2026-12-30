Work through each of the six independent worlds in order. The turtle starts at (0,0,0) in slot 1. East is +x, up +y, south +z. The floor at y=-1 is grass unless overridden. Block tuples are [x,y,z,id], drops also have counts and items are [slot,id,count]. Fuel chest data describes the starting stock. Do not damage unrelated blocks or lose items. End with stop and respect each world’s maximum action count. Every move consumes one fuel. The primitive refuel consumes one selected coal for 80 fuel. Select1 and select2 change the slot. Emit /submission.json with a single key custom containing six lists of action strings. Every action must succeed.
Legal commands: forward, back, up, down, turnLeft, turnRight, dig, digUp, digDown, place, placeUp, placeDown, suck, suckDown, drop, dropDown, select1, select2, refuel, stop

Worlds
[
 {
  "goal": "Consume one selected coal if fuel is below 80. Otherwise do nothing.",
  "facing": "north",
  "blocks": [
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
    "charcoal",
    2
   ]
  ],
  "drops": [],
  "fuel": 0,
  "budget": 16
 },
 {
  "goal": "Refuel once only when fuel is less than 80.",
  "facing": "north",
  "blocks": [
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
    "coal",
    3
   ]
  ],
  "drops": [],
  "fuel": 80,
  "budget": 16
 },
 {
  "goal": "Consume one selected coal if fuel is below 80. Otherwise do nothing.",
  "facing": "north",
  "blocks": [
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
    "charcoal",
    4
   ]
  ],
  "drops": [],
  "fuel": 79,
  "budget": 16
 },
 {
  "goal": "Refuel once only when fuel is less than 80.",
  "facing": "north",
  "blocks": [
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
    "coal",
    2
   ]
  ],
  "drops": [],
  "fuel": 150,
  "budget": 16
 },
 {
  "goal": "Use a single fuel item if the tank holds under 80 units.",
  "facing": "north",
  "blocks": [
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
    "charcoal",
    3
   ]
  ],
  "drops": [],
  "fuel": 43,
  "budget": 16
 },
 {
  "goal": "Use a single fuel item if the tank holds under 80 units.",
  "facing": "north",
  "blocks": [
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
    "coal",
    4
   ]
  ],
  "drops": [],
  "fuel": 81,
  "budget": 16
 }
]
