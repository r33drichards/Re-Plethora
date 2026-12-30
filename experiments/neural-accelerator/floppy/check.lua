-- Separate CLI smoke world setup: facing south, dirt east, coal x1 slot 1,
-- test chest below, accelerator above and drive north. Reset before harvest.
local file = assert(fs.open("/check.log","w"))
local function log(row)
  row.utc_ms = os.epoch("utc")
  file.writeLine(textutils.serializeJSON(row))
  file.flush()
end

local function test()
  local cli = dofile("/disk/ask.lua")
  local path = "/disk/model"
  local sensor = assert(peripheral.find("tree_sensor"))
  local function state()
    local found,block = turtle.inspect()
    local item = turtle.getItemDetail(1)
    local chest
    for _,b in ipairs(sensor.scan()) do
      if b.name == "minecraft:chest" then chest={x=b.x, y=b.y, z=b.z} end
    end
    return {fuel=turtle.getFuelLevel(),selected=turtle.getSelectedSlot(),
      slot1=item or "empty",front=found and block.name or "air",chest=chest}
  end
  local model=cli.load(path)
  local function ask(request, dry)
    local before=state()
    local flag
    if not dry then flag="--execute" end
    local raw,ok,detail=cli.run(path, request, flag, model)
    local after=state()
    log({request=request,raw=raw,execute=not dry,before=before,after=after,
      success=ok,detail=type(detail)=="table" and detail.name or detail})
    return ok,after,before,raw
  end

  local ok,post,pre,raw=ask("turn left then move forward two blocks",true)
  assert(ok and #cli.parse(raw)==2 and cli.matches(cli.parse(raw),"turn left then move forward two blocks"))
  assert(post.front==pre.front and post.fuel==pre.fuel)
  for _,invalid in ipairs({
    '{bad json', '[{"name":"delete","arguments":{}}]',
    '[{"name":"select","arguments":{"slot":17}}]',
    '[{"name":"select","arguments":{"slot":1,"slot":2}}]',
    '[{"name":"turn","arguments":{"direction":"left"}},{"name":"bad","arguments":{}}]',
  }) do
    local before=state()
    assert(not pcall(cli.parse,invalid),"Invalid call accepted")
    local after=state()
    assert(before.front==after.front and before.fuel==after.fuel and before.selected==after.selected)
    log({rejected=invalid,before=before,after=after})
  end

  ok,post,pre=ask("refuel one item")
  assert(ok and post.fuel==pre.fuel+80 and post.slot1=="empty","Unexpected fuel change")
  ok,post=ask("turn left")
  assert(ok and post.front=="minecraft:dirt")
  assert(ask("inspect forward"))
  ok,post,pre=ask("move forward one block")
  assert(not ok and post.fuel==pre.fuel and post.front=="minecraft:dirt")
  ok,post=ask("dig forward")
  assert(ok and post.front=="air" and post.slot1.name=="minecraft:dirt")
  ok,post=ask("place forward")
  assert(ok and post.front=="minecraft:dirt" and post.slot1=="empty")
  ok,post=ask("turn right")
  assert(ok and post.front=="air")
  ok,post,pre=ask("move forward one block")
  assert(ok and post.fuel==pre.fuel-1)
  assert(post.chest.x==0 and post.chest.z==-1 and post.chest.y==-1)
end

local ok,err=pcall(test)
log({status=ok and "PASS" or "FAIL",reason=err and tostring(err)})
file.close()
if not ok then error(err,0) end
