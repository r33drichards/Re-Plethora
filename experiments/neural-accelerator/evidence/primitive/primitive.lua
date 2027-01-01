-- A separate experiment. No route planner, compound tools or action repair.
-- At each step, show observations to TACT and run ONLY its first primitive.
-- The rig records the full scan() and sense() results separately.
local function now() return os.epoch("utc") end
local start=now()
local file=assert(fs.open("/primitive.log","w"))
local x,y,z,dir,step=0,0,0,0,0
local dx,dz={[0]=0,-1,0,1},{[0]=1,0,-1,0}
local function log(event,row)
  row.utc_ms=now()
  row.event,row.ms,row.step=event,row.utc_ms-start,step
  row.pos,row.dir={x,y,z},dir
  file.writeLine(textutils.serializeJSON(row))
  file.flush()
end

local schema=[[<tools>
forward() // Move one block forward.
back() // Move one block backward.
up() // Move one block up.
down() // Move one block down.
turnLeft() // Turn left.
turnRight() // Turn right.
dig() // Mine the block in front.
digUp() // Mine the block above.
digDown() // Mine the block below.
suck() // Pick up items in front.
suckUp() // Pick up items above.
suckDown() // Pick up items below.
select(slot:integer!) // Select inventory slot.
dropDown() // Drop the selected stack below.]]
local tools={}
for name in schema:gmatch("\n(%a+)%(") do tools[name]={} end
tools.select={{"slot",16}}
local tree={
  ["minecraft:mangrove_roots"]=true,["minecraft:muddy_mangrove_roots"]=true,
  ["minecraft:mangrove_log"]=true,["minecraft:mangrove_leaves"]=true,
  ["minecraft:mangrove_propagule"]=true,["minecraft:vine"]=true,["minecraft:moss_carpet"]=true,
}
local function inventory()
  local stacks={}
  for i=1,16 do
    local item=turtle.getItemDetail(i)
    if item then stacks[#stacks+1]={slot=i,name=item.name,count=item.count} end
  end
  return stacks
end
local function distance(b) return math.abs(b.x)+math.abs(b.y)+math.abs(b.z) end
local function nearest(a,b)
  local da,db=distance(a),distance(b)
  if da~=db then return da<db end
  if a.x~=b.x then return a.x<b.x end
  if a.y~=b.y then return a.y<b.y end
  return a.z<b.z
end
local function observation(b)
  local row=("%s %d,%d,%d"):format(b.name,b.x,b.y,b.z)
  if b.item then row=row.." "..b.item.." "..b.count end
  return row
end

local prior={}
local goal="Mine the mangrove tree, pick up all drops and put them in the chest. One action."
local function prompt(model,blocks,entities,stacks)
  table.sort(blocks,nearest)
  table.sort(entities,nearest)
  local lines={goal,("xyz=%d,%d,%d facing=%s fuel=%s slot=%d"):format(
    x,y,z,({"south +z","west -x","north -z","east +x"})[dir+1],tostring(turtle.getFuelLevel()),turtle.getSelectedSlot())}
  local stackRows={}
  for _,s in ipairs(stacks) do stackRows[#stackRows+1]=s.slot.." "..s.name.." "..s.count end
  lines[#lines+1]="Inventory: ["..table.concat(stackRows,"; ").."]"
  lines[#lines+1]="Previous: ["..table.concat(prior,"; ").."]"
  lines[#lines+1]="Relative xyz. Entities: ["..(entities[1] and observation(entities[1]) or "").."]"
  lines[#lines+1]="Blocks:"
  -- Include real, unmodified scanner rows. Prioritize the nearest tree part,
  -- chest and log, then fill with nearby cells. No path or policy hints.
  local shown={}
  local function include(b)
    if not b or shown[b] then return end
    shown[b]=true
    lines[#lines+1]=observation(b)
  end
  local part,chest,stem
  for _,b in ipairs(blocks) do
    if tree[b.name] then part=part or b end
    if b.name=="minecraft:chest" then chest=b end
    if b.name=="minecraft:mangrove_log" then stem=stem or b end
  end
  include(part)
  include(chest)
  include(stem)
  for i=1,5 do include(blocks[i]) end
  local request=table.concat(lines,"\n")
  while #model:tokenize(request)>=256 and #lines>7 do
    lines[#lines]=nil
    request=table.concat(lines,"\n")
  end
  assert(#model:tokenize(request)<256,"Observations exceed context")
  return request
end

local function execute(call)
  local name=call.name
  if name=="select" then return turtle.select(call.arguments.slot) end
  if name=="forward" or name=="back" or name=="up" or name=="down" then
    local h=name=="forward" and 1 or name=="back" and -1 or 0
    local a,b,c=x+h*dx[dir],y+(name=="up" and 1 or name=="down" and -1 or 0),z+h*dz[dir]
    if math.abs(a)>10 or b<0 or b>18 or c<0 or c>18 then return false,"Outside test plot" end
    local ok,why=turtle[name]()
    if ok then x,y,z=a,b,c end
    return ok,why
  end
  if name=="turnLeft" or name=="turnRight" then
    local ok,why=turtle[name]()
    if ok then dir=(dir+(name=="turnLeft" and -1 or 1))%4 end
    return ok,why
  end
  local suffix=name:match("Up$") or name:match("Down$") or ""
  local found,block=turtle["inspect"..suffix]()
  if name=="dropDown" then
    if not (found and block.name=="minecraft:chest" and x==0 and y==0 and z==0) then
      return false,"No test chest below"
    end
  elseif found and not tree[block.name] then
    return false,"Protected: "..block.name
  end
  -- An empty dig or pickup is intentionally attempted. Its real result is
  -- fed back, including failures. Never substitute a different operation.
  return turtle[name]()
end

local function run()
  local validate=dofile("/disk/validate.lua")
  local a=assert(peripheral.wrap("right"))
  local model=dofile("/disk/tact.lua").load("/disk/model",a)
  log("start",{goal=goal,fuel=turtle.getFuelLevel(),capacity=fs.getCapacity("/disk")})
  local ids=model:bind(schema)
  log("bound",{schema=schema,schema_ids=ids})
  local lastProgress=now()
  local repeats,errors={},0
  local deposited=false
  for i=1,1000 do
    step=i
    if now()-lastProgress>120000 then return "STOP","120 s without material progress" end
    local blocks,entities=a.scan(),a.sense()
    local stacks=inventory()
    if deposited and #stacks==0 then
      local remaining=false
      for _,b in ipairs(blocks) do if tree[b.name] then remaining=true end end
      for _,e in ipairs(entities) do if e.item then remaining=true end end
      if not remaining then return "PASS","Cleared plot and deposited" end
    end
    local request=prompt(model,blocks,entities,stacks)
    local t=now()
    local raw,output,input=model:ask(request,96)
    local elapsed=now()-t
    local accepted,calls=pcall(validate,raw,tools,8)
    log("prediction",{request=request,raw=raw,input_ids=input,output_ids=output,
      inference_ms=elapsed,accepted=accepted,reason=not accepted and tostring(calls) or nil})
    if not accepted then
      errors=errors+1
      prior={"Rejected: "..tostring(calls):sub(1,58)}
      if errors>=3 then return "STOP","Three invalid responses" end
    else
      errors=0
      local call=calls[1]
      local name=call.name
      local label=name.."("..tostring(call.arguments.slot or "")..")"
      local key=table.concat({x,y,z,dir,turtle.getSelectedSlot(),label},",")
      local ok,detail=execute(call)
      log("action",{action=name,arguments=call.arguments,ok=ok,detail=detail,
        deferred=#calls-1,fuel=turtle.getFuelLevel(),inventory=inventory()})
      prior[#prior+1]=label.." -> "..tostring(ok)..(detail and " "..tostring(detail) or "")
      if #prior>2 then table.remove(prior,1) end
      if ok and (name:match("^dig") or name:match("^suck") or name=="dropDown") then
        if name=="dropDown" then deposited=true end
        lastProgress,repeats=now(),{}
      else
        repeats[key]=(repeats[key] or 0)+1
        if repeats[key]>=3 then return "STOP","Repeated action at the same pose without progress" end
      end
    end
  end
  return "STOP","Action budget exhausted"
end
local ok,status,reason=pcall(run)
log("finish",{status=ok and status or "ERROR",reason=ok and reason or tostring(status),
  inventory=inventory(),fuel=turtle.getFuelLevel()})
file.close()
if not ok then error(status,0) end
