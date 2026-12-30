Work through each of the six independent worlds in order. The turtle starts at (0,0,0) in slot 1. East is +x, up +y, south +z. The floor at y=-1 is grass unless overridden. Block tuples are [x,y,z,id], drops also have counts and items are [slot,id,count]. Fuel chest data describes the starting stock. Do not damage unrelated blocks or lose items. End with stop and respect each world’s maximum action count. Every move consumes one fuel. The primitive refuel consumes one selected coal for 80 fuel. Select1 and select2 change the slot. Emit /submission.json with a single key custom containing six lists of action strings. Every action must succeed.
Legal commands: forward, back, up, down, turnLeft, turnRight, dig, digUp, digDown, place, placeUp, placeDown, suck, suckDown, drop, dropDown, select1, select2, refuel, stop

Worlds
[
 {
  "goal": "Mine the block ahead only if it is ore. Do not move.",
  "facing": "north",
  "blocks": [
   [
    0,
    0,
    -1,
    "copper_ore"
   ],
   [
    1,
    0,
    0,
    "copper_ore"
   ],
   [
    -2,
    0,
    -2,
    "barrel"
   ]
  ],
  "items": [],
  "drops": [],
  "fuel": 1000,
  "budget": 16
 },
 {
  "goal": "Dig the exposed ore in front if present. Leave all other rock alone.",
  "facing": "north",
  "blocks": [
   [
    0,
    0,
    -1,
    "obsidian"
   ],
   [
    1,
    0,
    0,
    "diamond_ore"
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
  "fuel": 1017,
  "budget": 16
 },
 {
  "goal": "Mine the block ahead only if it is ore. Do not move.",
  "facing": "north",
  "blocks": [
   [
    0,
    0,
    -1,
    "obsidian"
   ],
   [
    1,
    0,
    0,
    "copper_ore"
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
  "fuel": 1034,
  "budget": 16
 },
 {
  "goal": "Dig the exposed ore in front if present. Leave all other rock alone.",
  "facing": "north",
  "blocks": [
   [
    0,
    0,
    -1,
    "diamond_ore"
   ],
   [
    1,
    0,
    0,
    "diamond_ore"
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
  "goal": "Extract only an ore directly ahead without moving.",
  "facing": "north",
  "blocks": [
   [
    0,
    0,
    -1,
    "copper_ore"
   ],
   [
    1,
    0,
    0,
    "copper_ore"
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
  "fuel": 1068,
  "budget": 16
 },
 {
  "goal": "Extract only an ore directly ahead without moving.",
  "facing": "north",
  "blocks": [
   [
    0,
    0,
    -1,
    "cobblestone"
   ],
   [
    1,
    0,
    0,
    "diamond_ore"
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
