local n = assert(peripheral.wrap("back"))
local function record(s)
  local f = fs.open("report", "a")
  f.writeLine(tostring(s))
  f.close()
  print(s)
end

local ok, err = pcall(function()
  n.disableAI()
  n.look(-90, 0)
  record("ready")
  sleep(1.15)
  local started, why = n.walk(5, 0, 0)
  record(started and "started" or why)
  record(n.isWalking() and "moving" or "idle")
  for i = 1, 50 do
    if not n.isWalking() then break end
    sleep(0.1)
  end
  record(n.isWalking() and "still moving" or "stopped")
end)
if not ok then record(err) end
