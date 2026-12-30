-- Sensor-only MLP, 72 inputs -> 48 ReLUs -> 20 action scores.
-- Use an empty 3 by 3 site, facing NORTH at its southwest corner. Read README.md first.
local actions = {
  "forward","back","up","down","turnLeft","turnRight","dig","digUp","digDown",
  "place","placeUp","placeDown","suck","suckDown","drop","dropDown",
  "select1","select2","refuel","stop"
}
local path = fs.combine(fs.getDir(shell.getRunningProgram()), "builder.bin")
local f = assert(fs.open(path, "rb"))
local buf = f.readAll()
f.close()
assert(#buf == 17940 and buf:sub(1,4) == "BML1", "Invalid builder.bin")
local params = {}
for i=1,(#buf-4)/4 do params[i] = string.unpack("<f", buf, 1+4*i) end
buf = nil

local function layer(offset, input, size, relu)
  local out = {}
  local bias = offset + #input*size
  for j=1,size do
    local val = params[bias+j]
    for i=1,#input do val = val + input[i]*params[offset+(i-1)*size+j] end
    out[j] = relu and math.max(val, 0) or val
  end
  return out
end

local function predict(input)
  assert(#input == 72, "Incorrect sensor dimensions")
  local hidden = layer(0, input, 48, true)
  local logits = layer(72*48+48, hidden, 20, false)
  local best = 1
  for i=2,#actions do if logits[i] > logits[best] then best = i end end
  local total = 0
  for i=1,#actions do total = total + math.exp(logits[i]-logits[best]) end
  return actions[best], 1/total
end

local function item(slot)
  local detail = turtle.getItemDetail(slot)
  return detail and detail.name
end
assert(turtle.getSelectedSlot() == 1, "Select slot 1 first")
assert(item(1) == "minecraft:iron_block" and turtle.getItemCount(1) == 9, "Need 9 iron blocks in slot 1")
assert(item(2) == "minecraft:beacon" and turtle.getItemCount(2) == 1, "Need 1 beacon in slot 2")
for i=3,16 do assert(turtle.getItemCount(i) == 0, "Clear slots 3 through 16") end
local fuel = turtle.getFuelLevel()
assert(fuel == "unlimited" or fuel >= 13, "Need at least 13 fuel")
local sensor = peripheral.find("tree_sensor")
print(sensor and "Using scanner and turtle" or "Using inspectDown and placement map")
local x,y,z,heading,previous = 0,0,0,0,"start"
local dx,dz = {[0]=0,1,0,-1},{[0]=-1,0,1,0}
local known = {}
local function key(a,b,c) return a..","..b..","..c end
local function input()
  local seen = known
  if sensor then
    seen = {}
    for _,b in ipairs(sensor.scan()) do
      if b.y == -1 then seen[key(x+b.x,y-1,z+b.z)] = b.name end
    end
  end
  local ok,block = turtle.inspectDown()
  seen[key(x,y-1,z)] = ok and block.name or nil
  local v = {}
  local function push(t) v[#v+1] = t and 1 or 0 end
  local right = (heading+1)%4
  for _,d in ipairs({right,heading}) do
    local offset = -x*dx[d]-z*dz[d]
    for k=-3,3 do push(offset==k) end
  end
  for k=0,3 do push(y==k) end
  push(previous=="start")
  for _,a in ipairs(actions) do push(previous==a) end
  for slot=1,2 do
    local name = item(slot)
    push(slot==turtle.getSelectedSlot())
    push(name=="minecraft:iron_block")
    push(name=="minecraft:beacon")
  end
  for side=-1,1 do for ahead=-1,1 do
    local name = seen[key(x+dx[right]*side+dx[heading]*ahead,y-1,z+dz[right]*side+dz[heading]*ahead)]
    push(name=="minecraft:iron_block")
    push(name=="minecraft:beacon")
    push(name==nil)
  end end
  return v
end

-- Fail closed on unexpected outputs. Never substitute an action, retry, dig or drop.
local permitted = {forward=true,back=true,up=true,down=true,turnLeft=true,turnRight=true,
                   select1=true,select2=true,placeDown=true}
local function execute(a)
  assert(permitted[a], "Unexpected model action "..a)
  local sign = a=="forward" and 1 or a=="back" and -1 or 0
  local nx, nz = x + sign*dx[heading], z + sign*dz[heading]
  local ny = y + (a=="up" and 1 or a=="down" and -1 or 0)
  assert(nx>=0 and nx<=2 and nz>=-2 and nz<=0 and ny>=0 and ny<=2, "Leaving work area")
  if a=="select1" or a=="select2" then
    assert(turtle.select(tonumber(a:sub(-1))))
  elseif a=="placeDown" then
    assert(y>0 and not turtle.detectDown(), "Occupied placement")
    local expected = assert(item(turtle.getSelectedSlot()), "Selected slot is empty")
    assert(turtle.placeDown())
    local ok,b = turtle.inspectDown()
    assert(ok and b.name==expected, "Could not verify placement")
    known[key(x,y-1,z)] = b.name
  else
    assert(turtle[a]())
  end
  heading = (heading+(a=="turnRight" and 1 or a=="turnLeft" and -1 or 0))%4
  x,y,z,previous = nx,ny,nz,a
end
for step=1,48 do
  local action,p = predict(input())
  print(("%02d %s %.6f"):format(step,action,p))
  if action=="stop" then
    assert(not item(1) and not item(2), "Stopped with unused supplies")
    assert(x==1 and y==2 and z==0 and heading==2, "Stopped in the wrong place")
    print("Stopped. Check beacon and sky after 160 ticks.")
    return
  end
  execute(action)
end
error("Decision budget exhausted")
