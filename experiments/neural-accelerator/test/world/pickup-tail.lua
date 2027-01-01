-- Positive control only. Two stacks are placed by the dedicated server's console.
-- Run atop the exact scan, sense, movement, pickup, and deposit code from harvest.lua.
local function run()
  sensor=assert(peripheral.find("tree_sensor"))
  log("start",{utc_ms=start,fuel=turtle.getFuelLevel(),capacity=fs.getCapacity("/disk"),http_global_absent=(http==nil)})
  local n,_,chests=scan()
  local drops,items=sense()
  assert(n==0 and chests==1 and items==7 and #drops==2 and not next(inventory()))
  local validate=dofile("/disk/validate.lua")
  local model=dofile("/disk/tact.lua").load("/disk/model",assert(peripheral.find("neural_accelerator")))
  -- Do not advertise a mining action without a tree.
  if n==0 then tools=tools:gsub("mine_tree[^\n]*\n","") end
  local bound=model:bind(tools)
  log("bound",{schema=tools,schema_tokens=#bound})
  local plan
  local context=("Block sensor: %d chest. Entity sensor: %d items."):format(chests,items)
  for _,request in ipairs({context.." Pickup all items then deposit.",
    context.." Pick up the items and deposit them in the chest.",
    "Pickup then deposit. "..context,
    ("Pick up %d items then deposit them in %d chest."):format(items,chests)}) do
    local t=now()
    local raw,outIds,inIds=model:ask(request,96)
    local ok,calls=pcall(validate,raw,{pickup={},deposit={}},2)
    local accept=ok and #calls==2 and calls[1].name=="pickup" and calls[2].name=="deposit"
    log("prediction",{request=request,raw=raw,input_ids=inIds,output_ids=outIds,inference_ms=now()-t,accepted=accept})
    if accept then plan=calls;break end
  end
  if not plan then
    -- A hardware-only diagnostic cannot count as a model pass.
    log("refused",{reason="No validated plan. Starting separate sensor diagnostic."})
    local t=now()
    move(0)
    pickup()
    local taken=inventory()
    deposit()
    local _,left=sense()
    log("diagnostic",{ms_used=now()-t,cargo=taken,loose=left})
    error("All pickup predictions rejected")
  end
  local begin=now()-start
  local delivery,cargo
  for _,call in ipairs(plan) do
    log("call",call)
    if call.name=="pickup" then
      move(0) -- clear the accelerator overhead
      pickup()
    elseif call.name=="deposit" then delivery,cargo=deposit() end
  end
  local _,left=sense()
  assert(left==0 and not next(inventory()) and cargo["minecraft:mangrove_log"]==3 and cargo["minecraft:mangrove_roots"]==4)
  log("finish",{status="PASS",delivery_ms=delivery,physical_ms=delivery-begin,moves=moves,turns=turns,items=cargo})
end
local ok,err=pcall(run)
if not ok then log("finish",{status="FAIL",reason=tostring(err)}) end
out.close()
if not ok then error(err,0) end
