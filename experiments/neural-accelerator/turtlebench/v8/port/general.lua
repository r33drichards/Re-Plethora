-- V6 fallback. Bind the TACT and lexical projections once per instruction.
-- All coordinates in obs.blocks are offsets in world axes.
local M = {}
local face = {south=1, west=2, north=3, east=4}
local categories = {
  air=1, stone=3, cobblestone=3, dirt=3, grass_block=3, chest=6,
  bedrock=7, obsidian=7, barrel=7, wheat=8, carrots=8, wheat_seeds=9,
  carrot=9, coal=10, charcoal=10, gold_block=11,
}
local stockLevels = {2,3,4,5,6,8,9}
local fuelLevels = {1,2,3,5,8,12,20,40,100}

local function category(id)
  if id:sub(-4) == "_ore" then return 2 end
  if id:sub(-4) == "_log" then return 4 end
  if id:sub(-7) == "_leaves" then return 5 end
  return categories[id] or 12
end

local function readings(H, obs)
  local v = H.features(obs)
  assert(#v == 197, "expected the V4 sensor prefix")
  local function flag(b) v[#v+1] = b and 1 or 0 end
  local h = assert(face[obs.facing], "unknown facing")
  local cells = {"air","air","air","air","air",obs.floor}
  for _,r in ipairs(obs.blocks) do
    local x,y,z,name = r[1],r[2],r[3],r[4]
    if y == 0 then
      local side
      if x == 0 and z == 1 then side = 1
      elseif x == -1 and z == 0 then side = 2
      elseif x == 0 and z == -1 then side = 3
      elseif x == 1 and z == 0 then side = 4 end
      if side then cells[1+(side-h)%4] = name end
    elseif y == 1 and x == 0 and z == 0 then
      cells[5] = name
    end
  end
  for j=1,4 do flag(cells[j] ~= "air") end
  for _,name in ipairs(cells) do
    local id = name:match("^[^%[]+")
    local c = category(id)
    for j=1,12 do flag(j == c) end
    flag(name:find("age=7",1,true))
    flag(id == "farmland")
    flag(id == "bedrock")
    flag(id == "wheat")
    flag(id == "carrots")
  end
  for j=1,4 do flag(h == j) end
  local counts = {0,0}
  for _,item in ipairs(obs.items) do counts[item[1]] = item[3] end
  for s=1,2 do
    for _,k in ipairs(stockLevels) do flag(counts[s] >= k) end
  end
  for _,k in ipairs(fuelLevels) do flag(obs.fuel >= k) end
  assert(#v == 330, "unexpected V6 sensor width")
  return v
end

local function normalize(v)
  local sum = 0
  for i=1,512 do sum = sum + v[i]*v[i] end
  local scale = 3.5 / math.max(math.sqrt(sum), 1e-7)
  for i=1,512 do v[i] = v[i]*scale end
  return v
end

local function words(H, goal)
  local v = {}
  for i=1,512 do v[i] = 0 end
  local function add(s)
    -- Only the low ten bits of the little-endian digest affect this projection.
    local d = H.hash(s)
    local j = 1 + d[1] + (d[2]%2)*256
    v[j] = v[j] + (d[2]%4 >= 2 and 1 or -1)
  end
  local previous
  for token in goal:lower():gmatch("[a-z0-9]+") do
    add(token)
    if previous then add(previous.." "..token) end
    previous = token
  end
  return normalize(v)
end

local function project(H, name, width, x)
  local w,b = H.w[name..".weight"], H.w[name..".bias"]
  local active,offset = {},{}
  for j=1,512 do
    if x[j] ~= 0 then active[#active+1] = j end
  end
  for i=1,#b do
    local start = (i-1)*width
    local a = b[i]
    for k=1,#active do
      local j = active[k]
      a = a + w[start+j]*x[j]
    end
    offset[i] = a
  end
  return offset
end

function M.bind(H, goal, vector)
  assert(#vector == 512, "expected a pooled TACT instruction")
  local centered = {}
  for i=1,512 do centered[i] = vector[i] - H.w.mean[i] end
  local lexical = words(H, goal)
  return {
    prior = project(H, "prior.0", 709, normalize(centered)),
    input = project(H, "net.in_layer", 842, lexical),
    context = H.linear("net.context", lexical)
  }
end

-- Complete a bound affine layer by adding only the active binary columns.
local function sensors(w, width, base, active, count, offset)
  local out = {}
  for i=1,#base do
    local a = base[i]
    local start = (i-1)*width + offset
    for k=1,count do a = a + w[start+active[k]] end
    out[i] = a
  end
  return out
end

local function relu(x)
  for i=1,#x do if x[i] < 0 then x[i] = 0 end end
  return x
end

local function tanh(x)
  local t = math.exp(-2*math.abs(x))
  local a = (1-t)/(1+t)
  return x < 0 and -a or a
end

local function logsigmoid(x)
  return math.min(x,0) - math.log(1+math.exp(-math.abs(x)))
end

local pop = {[0]=0}
for i=1,255 do pop[i] = pop[math.floor(i/2)] + i%2 end
local xor = bit32 and bit32.bxor
if not xor then
  -- Portable fallback for Lua interpreters without ComputerCraft's bit32.
  xor = function(a,b)
    local x,mask = 0,1
    while a ~= b do
      if a%2 ~= b%2 then x = x + mask end
      a,b,mask = math.floor(a/2),math.floor(b/2),mask*2
    end
    return x
  end
end

local function distance(v, support)
  -- The 197-bit V4 vectors use numpy.packbits order, padded on the right.
  local packed = {}
  for i=1,197,8 do
    local byte = 0
    for j=i,i+7 do byte = byte*2 + (j <= 197 and v[j] or 0) end
    packed[#packed+1] = byte
  end
  local best = 198
  for start=0,#support-25,25 do
    local d = 0
    for j=1,25 do
      d = d + pop[xor(packed[j],support[start+j])]
      if d >= best then break end
    end
    if d < best then best = d end
    if best == 0 then break end
  end
  return best
end

function M.scores(H, bound, obs)
  local w,linear = H.w,H.linear
  local bits = readings(H,obs)
  local active,n = {},0
  for j=1,330 do
    if bits[j] == 1 then
      active[#active+1] = j
      if j <= 197 then n = n+1 end
    end
  end
  local p = sensors(w["prior.0.weight"],709,bound.prior,active,n,512)
  local prior = linear("prior.4",relu(linear("prior.2",relu(p))))

  local x = sensors(w["net.in_layer.weight"],842,bound.input,active,#active,512)
  local mixed = sensors(w["net.query.weight"],330,w["net.query.bias"],active,#active,0)
  for i=1,#mixed do mixed[i] = bound.context[i]*tanh(mixed[i]) end
  local h = linear("net.mid",relu(x))
  local ground = linear("net.ground",mixed)
  for i=1,#h do h[i] = math.max(0,h[i]+ground[i]) end
  local scores = linear("net.choice",h)
  local permit = linear("net.permission",h)
  for i=1,6 do scores[6+i] = scores[6+i] + 0.35*logsigmoid(permit[i]) end
  scores[20] = scores[20] + 0.4*linear("net.done",h)[1]

  local d = distance(bits,w.support)
  local weight = 1/(1+math.exp((w.center[1]-d)*1.8))
  for j=1,20 do scores[j] = prior[j] + weight*(scores[j]-prior[j]) end
  return scores
end

return M
