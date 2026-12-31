-- Entire controller runs inside the turtle. Only goal.txt and model files
-- are loaded from the disk, and the host never supplies the next command.
local now=function() return os.epoch("utc") end
local start=now()
local out=assert(fs.open("/onboard.jsonl","w"))
local function log(event,row)
  row.utc_ms=now()
  row.ms,row.event=row.utc_ms-start,event
  out.writeLine(textutils.serializeJSON(row))
  out.flush()
end
local function inventory()
  local items={}
  for slot=1,16 do
    local item=turtle.getItemDetail(slot)
    if item then items[#items+1]={slot,item.name,item.count} end
  end
  return items
end
local names={"north","east","south","west"}
local dx,dz={0,1,0,-1},{-1,0,1,0}
local x,y,z,h=0,0,0,1
local previous="start"
local function observe(sensor)
  local blocks,entities,chest={},{},nil
  local t=now()
  local blockRows,entityRows,floor,stats=sensor.observe()
  stats.roundtrip_ms=now()-t
  for _,row in ipairs(blockRows) do
    blocks[#blocks+1]={row.x,row.y,row.z,row.name}
    if row.name=="minecraft:chest" then
      assert(not chest,"More than one chest in sight")
      chest={row.x,row.y,row.z}
    end
  end
  for _,row in ipairs(entityRows) do
    if row.item then entities[#entities+1]={row.x,row.y,row.z,row.item,row.count} end
  end
  return {pos={x,y,z},facing=names[h],fuel=turtle.getFuelLevel(),
    slot=turtle.getSelectedSlot(),items=inventory(),previous=previous,
    blocks=blocks,entities=entities,floor=floor,fuel_chest=chest},stats
end
local function execute(action)
  -- This guard can refuse unsafe predictions. It never replaces an action.
  if action=="select1" then return turtle.select(1) end
  if action=="select2" then return turtle.select(2) end
  if action=="refuel" then return turtle.refuel(1) end
  if action=="dig" or action=="digUp" or action=="digDown" then
    local inspect=turtle["inspect"..action:sub(4)]
    local found,block=inspect()
    if not found or not block.name:match("_ore$") then return false,"Unapproved dig target" end
    return turtle[action]()
  end
  if action=="suckDown" or action=="suck" then
    local inspect=action=="suckDown" and turtle.inspectDown or turtle.inspect
    local found,block=inspect()
    if found and block.name~="minecraft:chest" then return false,"Protected inventory" end
    return turtle[action]()
  end
  if action=="turnLeft" or action=="turnRight" then
    local ok,reason=turtle[action]()
    if ok then h=(h-1+(action=="turnRight" and 1 or -1))%4+1 end
    return ok,reason
  end
  if action=="forward" or action=="back" or action=="up" or action=="down" then
    local n=action=="forward" and 1 or action=="back" and -1 or 0
    local a,b,c=x+n*dx[h],y+(action=="up" and 1 or action=="down" and -1 or 0),z+n*dz[h]
    if math.abs(a)>14 or math.abs(c)>14 or b<0 or b>6 then return false,"Outside test plot" end
    local ok,reason=turtle[action]()
    if ok then x,y,z=a,b,c end
    return ok,reason
  end
  return false,"Not allowed for mining"
end

local function run()
  local sensor
  for i=1,60 do
    sensor=peripheral.find("tree_sensor")
    if sensor and fs.exists("/disk/goal.txt") then break end
    sleep(0.1)
  end
  local drive=fs.getDrive("/disk")
  local capacity=fs.getCapacity("/disk")
  local devices={}
  for _,side in ipairs(peripheral.getNames()) do
    devices[side]={types={peripheral.getType(side)},methods=peripheral.getMethods(side)}
  end
  log("mount",{peripherals=devices,capacity=capacity,free=fs.getFreeSpace("/disk"),drive=drive,
    internal_capacity=fs.getCapacity("/"),internal_free=fs.getFreeSpace("/")})
  assert(capacity==7000000,"Expected 7,000,000-byte disk")
  local accel=assert(peripheral.find("neural_accelerator"),"No numerical accelerator")
  local f=assert(fs.open("/disk/goal.txt","r"))
  local goal=f.readAll()
  f.close()
  local A=dofile("/disk/policy.lua")
  local policy=A.load("/disk",accel)
  local ids=policy.tact:tokenize(goal)
  log("loaded",{goal=goal,input_ids=ids,actions=A.actions,head="V8"})
  local bind=now()
  local count=policy:bind(goal)
  log("bound",{tokens=count,bind_ms=now()-bind})
  local active=now()
  for step=1,64 do
    local t0=now()
    local obs,stats=observe(sensor)
    local t1=now()
    local action,confidence,logits,commit=policy:predict(obs)
    local t2=now()
    assert(type(commit)=="table" and commit.route,"Missing V8 routing record")
    if #obs.blocks==0 then obs.blocks=textutils.empty_json_array end
    if #obs.entities==0 then obs.entities=textutils.empty_json_array end
    if #obs.items==0 then obs.items=textutils.empty_json_array end
    log("prediction",{step=step,sensor_stats=stats,obs=obs,commit=commit,logits=logits,action=action,
      confidence=confidence,sensing_ms=t1-t0,inference_ms=t2-t1,mounted=fs.exists("/disk/goal.txt")})
    if action=="stop" then
      log("finish",{status="stop",commands=step-1,active_ms=now()-active,inventory=inventory(),
        fuel=turtle.getFuelLevel(),pos={x,y,z},facing=names[h]})
      return
    end
    local ts=now()
    local ok,reason=execute(action)
    local te=now()
    local items=inventory()
    log("result",{step=step,action=action,start_ms=ts,end_ms=te,duration_ms=te-ts,ok=ok,detail=reason,
        pos={x,y,z},facing=names[h],fuel=turtle.getFuelLevel(),slot=turtle.getSelectedSlot(),
        inventory=#items>0 and items or textutils.empty_json_array})
    assert(ok,reason or "Failed turtle action")
    previous=action
  end
  error("Action budget exhausted")
end
local ok,reason=pcall(run)
if not ok then log("finish",{status="failure",reason=tostring(reason)}) end
out.close()
local flag=assert(fs.open(ok and "/done" or "/failed","w"))
flag.writeLine(tostring(reason or now()))
flag.close()
