-- Positive control only. Two stacks are placed by the dedicated server's console.
-- Run atop the exact scan, sense, movement, pickup, and deposit code from harvest.lua.
local function run()
  sensor=assert(peripheral.find("tree_sensor"))
  log("start",{utc_ms=start,fuel=turtle.getFuelLevel(),capacity=fs.getCapacity("/disk"),http_disabled=(http==nil)})
  local n,_,chests=scan()
  local drops,items=sense()
  assert(n==0 and chests==1 and items==7 and #drops==2 and not next(inventory()))
  local validate=dofile("/disk/validate.lua")
  local model=dofile("/disk/tact.lua").load("/disk/model",assert(peripheral.find("neural_accelerator")))
  local bound=model:bind(tools)
  log("bound",{schema=tools,schema_tokens=#bound})
  local plan
  for _,task in ipairs({"Pickup all items then deposit.","Pick up the items and deposit them in the chest."}) do
    local request=("Block sensor: %d chest. Entity sensor: %d items. "):format(chests,items)..task
    local t=now()
    local raw,outIds,inIds=model:ask(request,96)
    local ok,calls=pcall(validate,raw,{pickup={},deposit={}},2)
    local accept=ok and #calls==2 and calls[1].name=="pickup" and calls[2].name=="deposit"
    log("prediction",{request=request,raw=raw,input_ids=inIds,output_ids=outIds,inference_ms=now()-t,accepted=accept})
    if accept then plan=calls;break end
  end
  assert(plan,"Pickup prediction rejected")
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
