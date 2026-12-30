-- GameTest only. No loadstring, shell, HTTP or scripted navigation.
-- Dispatch exactly the commands received in the job, even when a step fails.
local function now() return os.epoch("utc") end
local function list(t) return #t>0 and t or textutils.empty_json_array end
local function read(path)
  local f=assert(fs.open(path,"r"))
  local text=f.readAll()
  f.close()
  return text
end
local function send(payload)
  local text=textutils.serializeJSON(payload,{allow_repetitions=true})
  local f=assert(fs.open("/reply.tmp","w"))
  f.write(text)
  f.close()
  fs.move("/reply.tmp","/response.json")
end
local allowed={}
for name in ("forward back up down turnLeft turnRight dig digUp digDown place placeUp placeDown "
  .."inspect inspectUp inspectDown detect detectUp detectDown suck suckUp suckDown drop dropUp dropDown "
  .."select refuel transferTo compare compareUp compareDown compareTo"):gmatch("%S+") do allowed[name]=true end

-- Rotating these local coordinates to the initial compass direction is
-- unnecessary for a square test plot. The server records world coordinates.
local x,y,z,dir=0,0,0,0
local dx,dz={[0]=0,-1,0,1},{[0]=1,0,-1,0}
local function invoke(name,args)
  assert(allowed[name],"Unknown primitive")
  local distance=name=="forward" and 1 or name=="back" and -1 or 0
  local a,b,c=x+dx[dir]*distance,y+(name=="up" and 1 or name=="down" and -1 or 0),z+dz[dir]*distance
  if math.abs(a)>14 or math.abs(c)>14 or b>9 or b< -1 then return false,"Outside test plot" end
  local ok,detail=turtle[name](table.unpack(args))
  if ok then
    x,y,z=a,b,c
    if name=="turnRight" then dir=(dir+1)%4 end
    if name=="turnLeft" then dir=(dir+3)%4 end
  end
  return ok,detail
end
local function observe(sensor)
  local inv={}
  for i=1,16 do
    local item=turtle.getItemDetail(i)
    if item then
      item.slot=i
      inv[#inv+1]=item
    end
  end
  local blocks,entities,floor,stats
  if sensor.observe then
    blocks,entities,floor,stats=sensor.observe()
  else
    blocks,entities=sensor.scan(),sensor.sense()
  end
  return {inventory=list(inv),slot=turtle.getSelectedSlot(),fuel=turtle.getFuelLevel(),
    blocks=list(blocks),entities=list(entities),floor=floor,stats=stats,utc_ms=now()}
end
local function run()
  local commands=assert(textutils.unserializeJSON(read("/job.json")))
  fs.delete("/job.json")
  local sensor=assert(peripheral.find("tree_sensor"),"Missing tree_sensor peripheral")
  -- The interactive loop already has a fresh scan from the previous call.
  -- Legacy batch jobs continue to include a separate initial observation.
  local initial
  if commands.actions then commands=commands.actions else initial=observe(sensor) end
  local steps={}
  for i,entry in ipairs(commands) do
    local args,name={},entry
    if type(entry)=="table" then
      name=entry[1]
      for j=2,#entry do args[#args+1]=entry[j] end
    end
    local start=now()
    local ran,ok,detail=pcall(invoke,name,args)
    local stopped=now()
    if not ran then detail,ok=tostring(ok),false end
    local row=observe(sensor)
    row.command,row.args,row.ok,row.detail=name,list(args),ok,detail
    row.start_ms,row.end_ms,row.duration_ms=start,stopped,stopped-start
    steps[i]=row
  end
  return {initial=initial,steps=list(steps)}
end
while true do
  if fs.exists("/job.json") then
    local ok,result=pcall(run)
    send(ok and result or {error=tostring(result)})
  end
  sleep(0.05)
end
