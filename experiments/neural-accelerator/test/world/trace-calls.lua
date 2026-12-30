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
