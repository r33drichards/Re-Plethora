-- This file lives in the turtle's local filesystem. All inference is on /disk.
local function write(path,s)
  local f=assert(fs.open(path,"w"))
  f.writeLine(s)
  f.close()
end
local function run()
  local f=assert(fs.open("/mode","r"))
  local mode=f.readAll()
  f.close()
  local report={utc_ms=os.epoch("utc"),mode=mode}
  for i=1,40 do
    if fs.exists("/disk") and peripheral.find("neural_accelerator") then break end
    sleep(0.1)
  end
  report.peripherals={}
  for _,name in ipairs(peripheral.getNames()) do
    report.peripherals[name]={type=peripheral.getType(name),methods=peripheral.getMethods(name)}
  end
  report.root=fs.list("/")
  if fs.exists("/disk") then
    report.capacity=fs.getCapacity("/disk")
    report.free=fs.getFreeSpace("/disk")
    report.contents=fs.list("/disk")
    report.disk=fs.getDrive("/disk")
  end
  write("/"..mode.."-mount.json",textutils.serializeJSON(report))
  assert(report.capacity==8388608, "8 MiB floppy not mounted")
  assert(peripheral.find("neural_accelerator") and peripheral.find("tree_sensor"), "Missing peripheral")
  if mode=="probe" then
    local s=peripheral.find("tree_sensor")
    write("/probe.json",textutils.serializeJSON({blocks=s.scan(),entities=s.sense()}))
  else
    local file=mode=="baselines" and "test/baselines" or mode
    dofile("/disk/"..file..".lua")
  end
end
local ok,err=pcall(run)
write(ok and "/ok" or "/failed",tostring(err or os.epoch("utc")))
