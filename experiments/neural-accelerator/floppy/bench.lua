-- Run at the dock. This benchmark dispatches no model predictions.
local now = cobaltMilliseconds or function() return os.epoch("utc") end
local function log(...)
  local line = table.concat({...}, " ")
  print(line)
  local f = assert(fs.open("/bench.log", "a"))
  f.writeLine(line)
  f.close()
end
local function read(path)
  local f = assert(fs.open("/disk/test/"..path, "rb"))
  local data = f.readAll()
  f.close()
  return data
end
local function compare(where, actual, expected)
  for i=1, math.max(#actual, #expected) do
    if actual[i] ~= expected[i] then
      log("Mismatch", where, "token", i, tostring(actual[i]), "vs", tostring(expected[i]))
      return false
    end
  end
  return true
end
local function pause()
  if not cobaltMilliseconds then sleep(0) end
end
local function summary(name, times)
  table.sort(times)
  local n = #times
  local median = (times[math.floor((n+1)/2)] + times[math.ceil((n+1)/2)]) / 2
  log(("%s n=%d ms min=%.6f median=%.6f p95=%.6f max=%.6f"):format(
    name,n,times[1],median,times[math.ceil(n*0.95)],times[n]))
end
local a = cobaltPeripheral
if a then
  log("Standalone Cobalt reflection adapter")
else
  a = assert(peripheral.find("neural_accelerator"), "Need accelerator at dock")
  local name = peripheral.getName(a)
  local methods = peripheral.getMethods(name)
  table.sort(methods)
  log("Peripheral",name,peripheral.getType(name),table.concat(methods,","))
  log("Disk",fs.getDrive("/disk"),"capacity",fs.getCapacity("/disk"),
    "free",fs.getFreeSpace("/disk"),"weights",fs.getSize("/disk/model/tact.safetensors"))
end
local w,x,expected = read("kernel.weights"),read("kernel.input"),read("kernel.expected")
assert(#w==65536 and #x==512 and #expected==2048)
assert(w:find("\0",1,true) and x:byte(1)>127)
local function project() return a.project(w,x,512,512) end
local csv = assert(fs.open("/projection.csv","w"))
csv.writeLine("phase,index,calls,elapsed_ms")
local samples = {}
for i=1,100 do
  local start = now()
  local output = project()
  local elapsed = now()-start
  assert(output==expected, "Projection differs from NumPy")
  csv.writeLine(("%s,%d,1,%.6f"):format(i<=20 and "warm" or "trial",i,elapsed))
  if i>20 then samples[#samples+1] = elapsed end
end
log("512/512 int32 exact (2048 bytes) every trial")
summary("project",samples)
pause()
-- Per-batch means reduce quantisation from CC's millisecond UTC clock.
local batches, outputs = {},{}
for i=1,10 do
  local start = now()
  for j=1,20 do outputs[j] = project() end
  local elapsed = now()-start
  for j=1,20 do assert(outputs[j]==expected) end
  csv.writeLine(("batch,%d,20,%.6f"):format(i,elapsed))
  batches[i]=elapsed/20
end
csv.close()
summary("project per call in batches of 20",batches)
for _,bad in ipairs({{w:sub(2),x,512,512}, {w,x:sub(2),512,512}, {w,x,0,512}}) do
  local ok,err = pcall(a.project,table.unpack(bad))
  assert(not ok, "Malformed request succeeded")
  log("Rejected",tostring(err))
end
pause()
local T = dofile("/disk/tact.lua")
local cases = dofile("/disk/test/cases.lua")
local tools = dofile("/disk/tools.lua")
local start = now()
local m = T.load("/disk/model",a)
log("Load ms",now()-start)
start = now()
local bound = m:bind(tools)
log("Bind ms",now()-start,"tokens",#bound)
assert(compare("schema",bound,cases.schema),"Schema tokens differ")
local results = assert(fs.open("/bench.csv","w"))
results.writeLine("case,request,input_tokens,output_tokens,encode_ms,generate_ms,request_ms,output_tokens_per_s,input_exact,output_exact,semantic,prediction")
local exact, correct, requests = 0,0,{}
for i,c in ipairs(cases) do
  pause()
  start = now()
  local ids = m:tokenize(c.request)
  local mem = m:encode(ids)
  local encoded = now()
  local out = m:generate(mem,256)
  local finish = now()
  local text = m:decode(out)
  local inp, gen = compare("input",ids,c.ids), compare("output",out,c.out)
  local verdict = "unscored"
  if inp and gen then
    exact = exact + 1
    verdict = tostring(c.correct)
    if c.correct then correct = correct+1 end
  end
  requests[i] = finish-start
  log(i, c.request, finish-start,"ms",text,verdict)
  results.writeLine(('%d,"%s",%d,%d,%.6f,%.6f,%.6f,%.2f,%s,%s,%s,"%s"'):format(i,c.request,#ids,#out,
    encoded-start,finish-encoded,finish-start,#out*1000/(finish-encoded),tostring(inp),tostring(gen),verdict,
    (text:gsub('"','""'))))
  results.flush()
end
results.close()
summary("request",requests)
log("JS-exact",exact,"of",#cases,"semantically correct",correct,"of",exact,"scored")
assert(exact==#cases,"Token mismatch")
