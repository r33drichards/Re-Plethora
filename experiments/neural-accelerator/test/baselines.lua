-- Matched single-call kernel trials. All inputs preloaded, all outputs verified.
-- Run separately from bench.lua and from any physical trial.
local root = "/disk/test/"
local function read(name)
  local f = assert(fs.open(root..name,"rb"))
  local data = f.readAll()
  f.close()
  return data
end
local now = cobaltMilliseconds or function() return os.epoch("utc") end
local w,x,expected = read("kernel.weights"),read("kernel.input"),read("kernel.expected")
local byte, floor, pack = string.byte,math.floor,string.pack
local function signed(code)
  if code>=2 then return code-4 end
  return code
end
local last = now()
local function watchdog(r)
  if not cobaltMilliseconds and r%16 == 0 and now()-last > 750 then
    sleep(0)
    last = now()
  end
end
local function direct()
  local rows = {}
  for r=0,511 do
    local total = 0
    for c=0,511 do
      local v = byte(w,1+r*128+floor(c/4))
      local q = signed(floor(v/4^(c%4))%4)
      local a = byte(x,c+1)
      if a>=128 then a=a-256 end
      total = total + q*a
    end
    rows[r+1] = pack("<i4",total)
    watchdog(r)
  end
  return table.concat(rows)
end
local lut = {}
for p=0,255 do
  lut[p] = { signed(p%4), signed(floor(p/4)%4), signed(floor(p/16)%4), signed(floor(p/64)) }
end
local function lookup()
  local rows, values = {},{}
  for i=1,512 do
    local a = byte(x,i)
    values[i] = a>=128 and a-256 or a
  end
  for r=0,511 do
    local total = 0
    for c=1,128 do
      local q = lut[byte(w,r*128+c)]
      local j = 4*c
      total = total + q[1]*values[j-3] + q[2]*values[j-2] + q[3]*values[j-1] + q[4]*values[j]
    end
    rows[r+1] = pack("<i4",total)
    watchdog(r)
  end
  return table.concat(rows)
end
local rt = dofile(root.."runtime.lua")
rt.engine_path = root.."wasmcraft.lua"
local wc = rt.engine()
local wasm = read("kernel.wasm")
local start = now()
local module = wc.load(wasm)
local decoded = now()
local cache,n,fb = wc.precompile_cache(module,"transpile")
local compiled = now()
assert(n==2 and fb==0)
local reactor = rt.load_reactor(wasm, {mode="transpile", module=module, chunk_cache=cache})
local loaded = now()
local inst = reactor.inst
assert(inst.mode=="transpile" and next(inst.fallbacks)==nil)
local mem = inst.memory
mem:storestr(0,w)
mem:storestr(65536,x)
local function transpiled()
  inst:call("project")
  return mem:loadstr(66048,2048)
end
local a = cobaltPeripheral or assert(peripheral.find("neural_accelerator"))
local function native() return a.project(w,x,512,512) end
local csv = assert(fs.open("/baselines.csv","w"))
csv.writeLine("kernel,phase,trial,elapsed_ms")
local function record(kernel,phase,i,elapsed)
  csv.writeLine(("%s,%s,%d,%.6f"):format(kernel,phase,i,elapsed))
  csv.flush()
end
record("wasm","decode",0,decoded-start)
record("wasm","transpile",0,compiled-decoded)
record("wasm","load_reactor",0,loaded-compiled)
print("compiled",n,"fallbacks",fb,"mode",inst.mode)
local tests = {{"native",native},{"lua",direct},{"lua_lut",lookup},{"wasm",transpiled}}
for i=1,10 do
  for _,test in ipairs(tests) do
    if not cobaltMilliseconds then sleep(0) end
    last = now()
    local before = now()
    local result = test[2]()
    local elapsed = now()-before
    assert(result==expected,test[1].." mismatch in 2048-byte output")
    assert(next(inst.fallbacks)==nil,"Unexpected interpreter fallback")
    record(test[1],i<=3 and "warm" or "trial",i,elapsed)
    print(test[1],i,elapsed,"ms, exact")
  end
end
csv.close()
