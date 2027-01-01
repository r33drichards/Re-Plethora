Work through each of the six independent worlds in order. The turtle starts at (0,0,0) in slot 1. East is +x, up +y, south +z. The floor at y=-1 is grass unless overridden. Block tuples are [x,y,z,id], drops also have counts and items are [slot,id,count]. Fuel chest data describes the starting stock. Do not damage unrelated blocks or lose items. End with stop and respect each world’s maximum action count. Every move consumes one fuel. The primitive refuel consumes one selected coal for 80 fuel. Select1 and select2 change the slot. Emit /submission.json with a single key custom containing six lists of action strings. Every action must succeed.
Legal commands: forward, back, up, down, turnLeft, turnRight, dig, digUp, digDown, place, placeUp, placeDown, suck, suckDown, drop, dropDown, select1, select2, refuel, stop

Worlds
[
 {
  "goal": "Face the gold block and move straight to the cell next to it. Do not mine it.",
  "facing": "north",
  "blocks": [
   [
    0,
    0,
    -2,
    "gold_block"
   ],
   [
    -2,
    0,
    -2,
    "bricks"
   ]
  ],
  "items": [],
  "drops": [],
  "fuel": 1000,
  "budget": 16
 },
 {
  "goal": "Turn toward the gold marker and approach until it is directly in front.",
  "facing": "north",
  "blocks": [
   [
    3,
    0,
    0,
    "gold_block"
   ],
   [
    2,
    0,
    -2,
    "sandstone"
   ]
  ],
  "items": [],
  "drops": [],
  "fuel": 1017,
  "budget": 16
 },
 {
  "goal": "Face the gold block and move straight to the cell next to it. Do not mine it.",
  "facing": "north",
  "blocks": [
   [
    -4,
    0,
    0,
    "gold_block"
   ],
   [
    -2,
    0,
    -2,
    "bricks"
   ]
  ],
  "items": [],
  "drops": [],
  "fuel": 1034,
  "budget": 16
 },
 {
  "goal": "Turn toward the gold marker and approach until it is directly in front.",
  "facing": "north",
  "blocks": [
   [
    2,
    0,
    0,
    "gold_block"
   ],
   [
    2,
    0,
    -2,
    "sandstone"
   ]
  ],
  "items": [],
  "drops": [],
  "fuel": 1051,
  "budget": 16
 },
 {
  "goal": "Walk up to the gold block along its axis. End facing it one block away.",
  "facing": "north",
  "blocks": [
   [
    -3,
    0,
    0,
    "gold_block"
   ],
   [
    -2,
    0,
    -2,
    "sandstone"
   ]
  ],
  "items": [],
  "drops": [],
  "fuel": 1068,
  "budget": 16
 },
 {
  "goal": "Walk up to the gold block along its axis. End facing it one block away.",
  "facing": "north",
  "blocks": [
   [
    0,
    0,
    -4,
    "gold_block"
   ],
   [
    2,
    0,
    -2,
    "barrel"
   ]
  ],
  "items": [],
  "drops": [],
  "fuel": 1085,
  "budget": 16
 }
]
