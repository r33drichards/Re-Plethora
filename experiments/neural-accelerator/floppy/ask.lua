-- Usage: /disk/ask.lua /disk/model "turn left" [--execute]
-- Calls without --execute only display the model's raw response.
local validate = dofile("/disk/validate.lua")
local T = dofile("/disk/tact.lua")
local tools = dofile("/disk/tools.lua")
local sides = {forward=true,up=true,down=true}
local schema = {
  move={{"direction",{forward=true,back=true,up=true,down=true}},{"blocks",8}},
  turn={{"direction",{left=true,right=true}}},
  inspect={{"direction",sides}}, dig={{"direction",sides}}, place={{"direction",sides}},
  select={{"slot",16}}, refuel={{"count",64}},
}

local function parse(raw)
  return validate(raw, schema, 4)
end

-- Deliberately restrict physical execution to explicit, unambiguous commands.
-- This gate can veto predictions, but cannot add, remove or change calls.
local function matches(calls, request)
  local commands = {}
  local words = {"one","two","three","four","five","six","seven","eight"}
  for i,call in ipairs(calls) do
    local name, a = call.name, call.arguments
    if name == "move" then
      commands[i] = "move "..a.direction.." "..words[a.blocks]..(a.blocks == 1 and " block" or " blocks")
    elseif name == "refuel" then
      commands[i] = a.count == 1 and "refuel one item" or "refuel "..a.count.." items"
    elseif name == "select" then
      commands[i] = "select slot "..a.slot
    else
      commands[i] = name.." "..a.direction
    end
  end
  return table.concat(commands, " then ") == request:lower()
end

local function execute(call)
  local name, a = call.name, call.arguments
  if name == "move" then
    for i=1,a.blocks do
      local ok,reason = turtle[a.direction]()
      if not ok then return false,reason end
    end
    return true
  elseif name == "turn" then
    local turn = a.direction == "left" and turtle.turnLeft or turtle.turnRight
    return turn()
  elseif name == "refuel" then
    return turtle.refuel(a.count)
  elseif name == "select" then
    return turtle.select(a.slot)
  end
  local suffix = ({forward="",down="Down",up="Up"})[a.direction]
  if name == "dig" then
    local ok,block = turtle["inspect"..suffix]()
    if not ok or block.name ~= "minecraft:dirt" then return false,"Expected test dirt" end
  elseif name == "place" then
    local item = turtle.getItemDetail()
    if not item or item.name ~= "minecraft:dirt" then return false,"Expected dirt in selected slot" end
  end
  return turtle[name..suffix]()
end

local function loadModel(path)
  local m = T.load(path, assert(peripheral.find("neural_accelerator")))
  m:bind(tools)
  return m
end

local function run(path, request, flag, resident)
  assert(path and request and (not flag or flag == "--execute"), "Usage: ask /disk/model \"command\" [--execute]")
  local model = resident or loadModel(path)
  local raw = model:ask(request, 96)
  print(raw)
  local calls = parse(raw)
  if not flag then return raw,true end
  assert(matches(calls, request), "Semantic mismatch, execution refused")
  local ok,detail
  for _,call in ipairs(calls) do
    ok,detail = execute(call)
    if not ok then break end
  end
  print(ok and "OK" or "FAILED", type(detail)=="table" and detail.name or detail or "")
  return raw,ok,detail
end

-- Smoke tests reuse the bound schema when a turn disconnects the drive.
if ... == nil then return {run=run,load=loadModel,parse=parse,matches=matches} end
return run(...)
