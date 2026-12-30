-- CC:Tweaked inference sidecar. No file writes, movement or network calls.
-- Load at the dock and bind once per instruction. Retain this table in memory.
local M = {}
M.__index = M
M.actions = {"forward","back","up","down","turnLeft","turnRight","dig","digUp",
  "digDown","place","placeUp","placeDown","suck","suckDown","drop","dropDown",
  "select1","select2","refuel","stop"}
local headings = {south=1,west=2,north=3,east=4}
local dx,dz = {0,-1,0,1},{1,0,-1,0}
local classes = {"air","ore","rock","log","leaves","chest","barrier","plant",
  "seed","fuel","marker","other"}
local categories = {
  bedrock="barrier",obsidian="barrier",barrel="barrier",wheat="plant",carrots="plant",
  wheat_seeds="seed",carrot="seed",coal="fuel",charcoal="fuel",gold_block="marker",
  air="air",chest="chest",stone="rock",cobblestone="rock",dirt="rock",grass_block="rock"
}

local function bare(name) return (name:gsub("^minecraft:","")) end
local function category(name)
  local id = bare(name):match("^[^%[]+")
  if id:sub(-4)=="_ore" then return "ore" end
  if id:sub(-4)=="_log" then return "log" end
  if id:sub(-7)=="_leaves" then return "leaves" end
  return categories[id] or "other"
end

-- Sensor coordinates are offsets in Minecraft world axes, independent of yaw.
local function key(x,y,z)
  assert(math.abs(x)<512 and math.abs(y)<512 and math.abs(z)<512,"sensor offset out of range")
  return (x*1024+y)*1024+z
end

local minerals = {iron_block=true,gold_block=true,diamond_block=true,emerald_block=true,netherite_block=true}

function M.features(obs)
  local v,items,blocks,loose = {},{},{},{}
  local function flag(x) v[#v+1]=x and 1 or 0 end
  local function class(name)
    local c=category(name)
    for _,k in ipairs(classes) do flag(k==c) end
  end
  for _,r in ipairs(obs.items) do items[r[1]]=r end
  for _,r in ipairs(obs.blocks) do blocks[key(r[1],r[2],r[3])]=bare(r[4]) end
  for _,r in ipairs(obs.entities) do loose[key(r[1],r[2],r[3])]=true end
  local h=assert(headings[obs.facing],"unknown heading")
  local x,z=dx[h],dz[h]
  local front,under=key(x,0,z),key(0,-1,0)
  blocks[under]=bare(obs.floor)
  for _,p in ipairs({front,key(0,1,0),under,key(x,1,z),key(x,-1,z)}) do
    local b=blocks[p] or "air"
    class(b)
    flag(b:find("age=7",1,true))
    flag(b=="air")
  end
  for slot=1,2 do
    local s=items[slot]
    class(s and s[2] or "air")
    local n=s and s[3] or 0
    flag(n>0); flag(n==1); flag(n>1)
  end
  flag(obs.slot==1); flag(obs.slot==2); flag(next(items)==nil)
  flag(obs.pos[2]==0); flag(obs.pos[2]>0)
  flag(obs.fuel==0); flag(obs.fuel<80); flag(obs.fuel>=80)
  for _,delta in ipairs({0,1,3,2}) do
    local j=(h-1+delta)%4+1
    local seen=false
    for k=1,24 do
      if blocks[key(dx[j]*k,0,dz[j]*k)]=="gold_block" then seen=true; break end
    end
    flag(seen)
    flag(blocks[key(dx[j],0,dz[j])]=="gold_block")
  end
  flag(loose[front]); flag(loose[under]); flag(next(loose)==nil)
  local chest=obs.fuel_chest
  local distance=chest and math.abs(chest[1])+math.abs(chest[3]) or 0
  local margin=obs.fuel-distance
  flag(chest); flag(chest and distance==0)
  flag(chest and margin<=1); flag(chest and margin>1)
  local threshold=0
  if chest then
    for k=1,24 do
      local block=blocks[key(dx[h]*k,0,dz[h]*k)] or "air"
      if block:match("^[^%[]+")=="bedrock" then threshold=k-1; break end
    end
  end
  flag(chest and obs.fuel<threshold); flag(chest and obs.fuel>=threshold)
  flag(obs.previous=="start")
  for _,action in ipairs(M.actions) do flag(obs.previous==action) end
  -- Spatial channels are present on every decision. Previous action is already encoded.
  local right=h%4+1
  for _,j in ipairs({right,h}) do
    local offset=-obs.pos[1]*dx[j]-obs.pos[3]*dz[j]
    for k=-3,3 do flag(offset==k) end
  end
  for k=0,3 do flag(obs.pos[2]==k) end
  for slot=1,2 do
    local item=items[slot]
    local name=item and item[3]>0 and bare(item[2]) or "air"
    flag(obs.slot==slot)
    flag(minerals[name])
    flag(name=="beacon")
  end
  for sideways=-1,1 do
    for ahead=-1,1 do
      local p=key(sideways*dx[right]+ahead*x,-1,sideways*dz[right]+ahead*z)
      local name=blocks[p] or "air"
      flag(minerals[name])
      flag(name=="beacon")
      flag(name=="air")
    end
  end
  assert(#v==197,"unexpected sensor vector size")
  return v
end

-- The exporter stores each weight matrix row-major, followed by its bias.
function M.head(path)
  local f=assert(fs.open(path,"rb"))
  local data=f.readAll()
  f.close()
  assert(#data==413336 and data:sub(1,8)=="TBHEAD04","invalid adapter.f32")
  local pos=9
  local function read(n)
    local t={}
    for i=1,n do t[i],pos=string.unpack("<f",data,pos) end
    return t
  end
  local function layer(width,height)
    local w={}
    for i=1,height do w[i]=read(width) end
    return {w=w,b=read(height)}
  end
  local self=setmetatable({},M)
  self.mean=read(512)
  self.first=layer(709,128)
  self.second=layer(128,80)
  self.last=layer(80,20)
  assert(pos==#data+1)
  return self
end

function M.load(folder,accelerator)
  local self=M.head(folder.."/adapter.f32")
  self.tact=dofile(folder.."/tact.lua").load(folder.."/model",assert(accelerator))
  return self
end

-- Public for parity tests and cached instructions. The same 512 values are
-- used in every timestep, so cache their first-layer contribution once.
function M:bindVector(mean)
  assert(#mean==512,"expected a pooled TACT instruction")
  local norm,centered=0,{}
  for j=1,512 do
    local x=mean[j]-self.mean[j]
    centered[j]=x
    norm=norm+x*x
  end
  norm=math.max(math.sqrt(norm),1e-7)
  for j=1,512 do centered[j]=centered[j]*3.5/norm end
  self.offset={}
  for i,row in ipairs(self.first.w) do
    local a=self.first.b[i]
    for j=1,512 do a=a+row[j]*centered[j] end
    self.offset[i]=a
  end
end

function M:bind(goal)
  -- TACT's public tokenize adds <q> and wraps the unmodified goal in newlines.
  local ids=self.tact:tokenize(goal)
  local enc=self.tact:encode(ids)
  assert(#enc==#ids*512*4,"unexpected encoder output")
  local mean,pos={},1
  for j=1,512 do mean[j]=0 end
  for i=1,#ids do
    for j=1,512 do
      local x
      x,pos=string.unpack("<f",enc,pos)
      mean[j]=mean[j]+x
    end
  end
  for j=1,512 do mean[j]=mean[j]/#ids end
  self:bindVector(mean)
  return #ids
end

local function linear(layer,x,relu)
  local y={}
  for i,row in ipairs(layer.w) do
    local a=layer.b[i]
    for j=1,#x do a=a+row[j]*x[j] end
    y[i]=relu and math.max(0,a) or a
  end
  return y
end

function M:predict(obs)
  assert(self.offset,"bind an instruction first")
  local active={}
  for j,f in ipairs(M.features(obs)) do
    if f==1 then active[#active+1]=512+j end
  end
  local h={}
  for i,row in ipairs(self.first.w) do
    local a=self.offset[i]
    for j=1,#active do a=a+row[active[j]] end
    h[i]=math.max(0,a)
  end
  local logits=linear(self.last,linear(self.second,h,true),false)
  local best=1
  for i=2,#logits do if logits[i]>logits[best] then best=i end end
  local sum=0
  for _,v in ipairs(logits) do sum=sum+math.exp(v-logits[best]) end
  return M.actions[best],1/sum,logits
end

return M
