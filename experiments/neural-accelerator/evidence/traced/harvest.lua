-- Prefix for the instrumented harvest only. Real CC API calls pass through unchanged.
local native=turtle
local turtle=setmetatable({}, {__index=native})
local calls=assert(fs.open('/commands.jsonl','w'))
local seq=0
for _,name in ipairs({'turnLeft','turnRight','forward','back','up','down','dig','digUp','digDown',
    'detect','detectUp','detectDown','inspect','inspectUp','inspectDown','suck','suckUp','suckDown',
    'select','dropDown'}) do
  local f=native[name]
  turtle[name]=function(...)
    local t=os.epoch("utc")
    local result=table.pack(f(...))
    seq=seq+1
    local args={...}
    calls.writeLine(textutils.serializeJSON({seq=seq,command=name,args=#args>0 and args or textutils.empty_json_array,
      start_ms=t,end_ms=os.epoch("utc"),ok=result[1],detail=result[2],fuel=native.getFuelLevel(),slot=native.getSelectedSlot()}))
    calls.flush()
    return table.unpack(result,1,result.n)
  end
end

-- Single-tree benchmark. Start at (0,0,0) facing south (+Z) with an empty
-- chest below, drive behind, accelerator above, pick and tree sensor equipped.
-- TACT issues the macro calls at the dock. Only this Lua program uses turtle
-- movement, inspects each target, follows item entities and transfers stacks.
local function now() return os.epoch("utc") end
local start = now()
local out = assert(fs.open("/harvest.log","w"))
local x,y,z,dir = 0,0,0,0
local function log(event, fields)
  local row=fields or {}
  row.event,row.ms,row.pos,row.dir=event,now()-start,{x,y,z},dir
  out.writeLine(textutils.serializeJSON(row))
  out.flush()
end

local tools = [[<tools>
mine_tree(tree:enum[mangrove|oak|birch|spruce]!) // Mine a tree.
pickup() // Pick up all dropped items.
deposit() // Return all items to the chest.
inspect() // Inspect the block in front.
refuel() // Refuel the turtle.]]
local allowed = {
  ["minecraft:mangrove_roots"]=true, ["minecraft:muddy_mangrove_roots"]=true,
  ["minecraft:mangrove_log"]=true, ["minecraft:mangrove_leaves"]=true,
  ["minecraft:mangrove_propagule"]=true, ["minecraft:moss_carpet"]=true,
  ["minecraft:vine"]=true,
}
local function count(t,key,n) t[key]=(t[key] or 0)+(n or 1) end
local function inventory()
  local totals={}
  for i=1,16 do
    local stack=turtle.getItemDetail(i)
    if stack then count(totals,stack.name,stack.count) end
  end
  return totals
end

-- All map coordinates are world axes relative to the dock. The controller
-- owns only the test plot in front of it and never digs terrain/station blocks.
local function key(a,b,c) return (a*64+b)*64+c end
local sensor
local pending,digs,actions,moves,turns={}, {},0,0,0
local function scan()
  local totals,n,chests={},0,0
  pending={}
  for _,block in ipairs(sensor.scan()) do
    local a,b,c=x+block.x,y+block.y,z+block.z
    if allowed[block.name] then
      assert(math.abs(a)<20 and b>=-1 and b<23 and c>0 and c<22, "Tree beyond test plot")
      pending[key(a,b,c)]={x=a,y=b,z=c}
      count(totals,block.name)
      n=n+1
    elseif block.name=="minecraft:chest" and a==0 and b==-1 and c==0 then
      chests=chests+1
    elseif block.name=="minecraft:bee_nest" then
      error("Occupied tree: bee nest")
    end
  end
  log("scan",{blocks=totals,remaining=n,chests=chests,inventory=inventory(),fuel=turtle.getFuelLevel()})
  assert(chests==1,"Cannot locate test chest")
  return n,totals,chests
end
local function sense()
  local drops,entities,total={},{},0
  for _,e in ipairs(sensor.sense()) do
    count(entities,e.name)
    if e.name=="minecraft:item" then
      local a,b,c=x+e.x,y+e.y,z+e.z
      assert(math.abs(a)<=21 and b>=-1 and b<=22 and c>=1 and c<=23,"Drop beyond test plot")
      drops[#drops+1]={x=a,y=b,z=c,item=e.item,count=e.count}
      total=total+e.count
    end
  end
  log("sense",{entities=entities,drops=drops,items=total})
  return drops,total
end

local function predict(n,totals,chests,items)
  local validate=dofile("/disk/validate.lua")
  local T=dofile("/disk/tact.lua")
  local model=T.load("/disk/model",assert(peripheral.find("neural_accelerator")))
  local t=now()
  log("loaded")
  local schemaTokens=model:bind(tools)
  log("bound",{schema=tools,schema_tokens=#schemaTokens,bind_ms=now()-t})
  local species=totals["minecraft:mangrove_log"] and "mangrove" or "unknown"
  assert(species=="mangrove" and chests==1 and items==1,"Expected the single test item")
  local function check(raw)
    local calls=validate(raw,{mine_tree={{"tree",{mangrove=true}}},pickup={},deposit={}},3)
    assert(#calls==3 and calls[1].name=="mine_tree" and calls[2].name=="pickup"
      and calls[3].name=="deposit", "Unsafe order or incomplete plan")
    return calls
  end
  local contexts={
    ("%d %s blocks, %d chest. Entity sensor: %d item"):format(n,species,chests,items),
    species..", "..(chests==1 and "chest" or "no chest")..". Entity sensor: "
      ..(items==0 and "no items" or "items")
  }
  for _,context in ipairs(contexts) do
    local prompt="Block sensor: "..context..". Mine the mangrove tree then pickup and deposit."
    local t0=now()
    local raw,outputIds,inputIds=model:ask(prompt,96)
    local ok,result=pcall(check,raw)
    log("prediction",{request=prompt,raw=raw,input_ids=inputIds,output_ids=outputIds,
      inference_ms=now()-t0,accepted=ok,reason=not ok and tostring(result) or nil})
    if ok then return result end
  end
  error("Unsafe inference. No motion authorized")
end

local dx,dz={[0]=0,-1,0,1},{[0]=1,0,-1,0}
local function turn(target)
  while dir~=target do
    if (target-dir)%4==3 then
      assert(turtle.turnLeft())
      dir=(dir+3)%4
    else
      assert(turtle.turnRight())
      dir=(dir+1)%4
    end
    turns=turns+1
    log("turn")
  end
end

local function clear(a,b,c,suffix)
  local id=key(a,b,c)
  if not pending[id] then return end
  local present,block=turtle["inspect"..suffix]()
  if present then
    assert(allowed[block.name],"Unexpected block "..block.name)
    local ok,reason=turtle["dig"..suffix]()
    if ok then
      count(digs,block.name)
      log("dig",{target={a,b,c},block=block.name})
    elseif turtle["detect"..suffix]() then
      error(reason or "Dig failed")
    end
  end
  pending[id]=nil -- unsupported decorations or leaves can disappear on their own
end

local function move(vertical)
  local a,b,c=x,y,z
  local step,suffix
  if vertical==0 then
    step,suffix=turtle.forward,""
    a,c=a+dx[dir],c+dz[dir]
  else
    step=vertical>0 and turtle.up or turtle.down
    suffix=vertical>0 and "Up" or "Down"
    b=b+vertical
  end
  assert(b>=0 and b<=23 and math.abs(a)<=21 and c>=0 and c<=23,"Unsafe move")
  clear(a,b,c,suffix)
  local ok,reason=step()
  if not ok then
    -- Vines can grow between scans. Recheck the block and its type before
    -- retrying, so an unexpected obstruction can never widen the dig list.
    scan()
    if pending[key(a,b,c)] then
      clear(a,b,c,suffix)
      ok,reason=step()
    end
  end
  if not ok then error(("Move blocked to %d,%d,%d: %s"):format(a,b,c,tostring(reason))) end
  x,y,z=a,b,c
  moves=moves+1
  log("move")
end
local function verticalTo(b)
  while y~=b do move(b>y and 1 or -1) end
end
local function horizontalTo(a,c)
  if x~=a then
    turn(a>x and 3 or 1)
    while x~=a do move(0) end
  end
  if z~=c then
    turn(c>z and 0 or 2)
    while z~=c do move(0) end
  end
end

-- Minimize moves by harvesting three faces from each position. Use the
-- closest remaining cell, preferring paths with fewer turns. Before each
-- movement, the next block must either be open or a validated dig target.
local function mineStep()
  clear(x,y+1,z,"Up")
  clear(x,y-1,z,"Down")
  clear(x+dx[dir],y,z+dz[dir],"")
  local best,score,heading
  for _,cell in pairs(pending) do
    local a,b,c=cell.x-x,cell.y-y,cell.z-z
    local d=math.abs(a)+math.abs(b)+math.abs(c)
    local face
    if a*dx[dir]+c*dz[dir]>0 then face=dir
    elseif a~=0 then face=a>0 and 3 or 1
    elseif c~=0 then face=c>0 and 0 or 2 end
    if face and face~=dir then d=d+((face-dir)%4==2 and 2 or 1) end
    if not score or d<score then best,score,heading=cell,d,face end
  end
  if best then
    if math.max(0,best.y)~=y then move(best.y>y and 1 or -1)
    elseif heading and heading~=dir then turn(heading)
    else move(0) end
  end
end

local function pickup()
  -- Most dig drops go directly into the turtle. For loose entities, approach
  -- from above and re-sense after each suction, as stacks may fall or merge.
  local empty,misses=0,0
  for pass=1,256 do
    local drops=sense()
    if #drops==0 then
      empty=empty+1
      if empty>=2 then return end
      sleep(0.6)
    else
      empty=0
      local chosen,distance
      for _,drop in ipairs(drops) do
        local d=math.abs(x-drop.x)+math.abs(z-drop.z)+math.abs(y-drop.y-1)
        if not distance or d<distance then chosen,distance=drop,d end
      end
      local height=chosen.y+1
      if height>y then verticalTo(height) end
      horizontalTo(chosen.x,chosen.z)
      verticalTo(height)
      local before=inventory()
      local ok,reason=turtle.suckDown()
      log("suck",{target=chosen,ok=ok,reason=reason,before=before,inventory=inventory()})
      misses=ok and 0 or misses+1
      assert(misses<6,"Cannot collect a detected item")
      if not ok then sleep(0.5) end
    end
  end
  error("Too many items")
end

local function mineTree(species)
  assert(species=="mangrove")
  move(0) -- leave the dock before changing altitude
  local firstDrop
  while next(pending) do
    mineStep()
    actions=actions+1
    assert(actions<3000,"Mining bound exceeded")
    if actions%20==0 or not next(pending) then
      scan()
      local _,total=sense()
      if total==0 then firstDrop=nil
      elseif not firstDrop then firstDrop=now()
      elseif now()-firstDrop>=150000 then
        log("early_pickup",{reason="Protect loose drops from despawn"})
        pickup()
        firstDrop=nil
        scan()
      end
    end
  end
end

local function deposit()
  horizontalTo(0,1)
  verticalTo(0)
  horizontalTo(0,0)
  turn(0)
  local ok,block=turtle.inspectDown()
  assert(ok and block.name=="minecraft:chest","Wrong deposit block")
  local cargo=inventory()
  assert(cargo["minecraft:mangrove_log"],"No logs")
  log("returned",{items=cargo})
  local transferUTC
  for i=1,16 do
    if turtle.getItemCount(i)>0 then
      turtle.select(i)
      assert(turtle.dropDown())
      transferUTC=now()
      assert(turtle.getItemCount(i)==0,"Incomplete transfer")
    end
  end
  local delivered=transferUTC-start
  log("delivered",{delivery_ms=delivered,utc_ms=transferUTC,items=cargo})
  turtle.select(1)
  return delivered,cargo
end

local function run()
  log("start",{utc_ms=start,fuel=turtle.getFuelLevel(),capacity=fs.getCapacity("/disk")})
  sensor=assert(peripheral.find("tree_sensor"))
  local fuel=turtle.getFuelLevel()
  assert(not next(inventory()) and (fuel=="unlimited" or fuel>=1000),"Check inventory and fuel")
  local n,initial,chests=scan()
  local found,items=sense()
  assert(#found==1 and found[1].item=="minecraft:apple" and found[1].count==1,"Wrong test entity")
  local plan=predict(n,initial,chests,items)
  local begin=now()-start
  local delivery,cargo
  for _,call in ipairs(plan) do
    log("call",{name=call.name,arguments=call.arguments})
    if call.name=="mine_tree" then mineTree(call.arguments.tree)
    elseif call.name=="pickup" then pickup()
    elseif call.name=="deposit" then delivery,cargo=deposit() end
  end
  local remaining=scan()
  local _,loose=sense()
  assert(remaining==0 and loose==0 and not next(inventory()),"Final check failed")
  assert(cargo["minecraft:mangrove_log"]==initial["minecraft:mangrove_log"],"Missing logs")
  assert(cargo["minecraft:apple"]==1,"Missing control apple")
  log("finish",{status="PASS",delivery_ms=delivery,physical_ms=delivery-begin,
    setup_and_inference_ms=begin,initial=initial,dug=digs,moves=moves,turns=turns,
    items=cargo,remaining=remaining,loose=loose,fuel=turtle.getFuelLevel()})
end
local ok,err=pcall(run)
if not ok then log("finish",{status="FAIL",reason=tostring(err),inventory=inventory()}) end
out.close()
if not ok then error(err,0) end

calls.close()
