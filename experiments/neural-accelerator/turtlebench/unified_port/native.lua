-- Independent offline Cobalt run of the frozen game encoder. Output pooled vectors only.
local samples=dofile(...)
fs={open=function(name,mode)
  local f=assert(io.open(name,mode))
  return {readAll=function() return f:read("*a") end,close=function() f:close() end}
end}
local A=dofile("turtlebench/unified_port/adapter.lua")
local model=A.head("turtlebench/unified_port/adapter.f32")
model.tact=dofile("floppy/tact.lua").load("floppy/model",cobaltPeripheral)
function model:bindVector(mean)
  local row={}
  for i,v in ipairs(mean) do row[i]=("%.17g"):format(v) end
  print(table.concat(row,","))
end
for _,goal in ipairs(samples) do model:bind(goal) end
