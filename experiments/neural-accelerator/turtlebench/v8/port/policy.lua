-- Load once while docked. All files are closed before the first action.
local A={}
A.__index=A

local function read(name)
  local h=assert(fs.open(name,"rb"))
  local data=h.readAll()
  h.close()
  return data
end

local function normalize(obs)
  local out={}
  for k,v in pairs(obs) do out[k]=v end
  for k,col in pairs({items=2,blocks=4,entities=4}) do
    out[k]={}
    for i,r in ipairs(obs[k]) do
      local a={}
      for j,v in ipairs(r) do a[j]=v end
      a[col]=a[col]:gsub("^minecraft:","")
      out[k][i]=a
    end
  end
  out.floor=obs.floor:gsub("^minecraft:","")
  return out
end

-- Public only for independent replay with an externally supplied encoder vector.
function A.head(path)
  local H=dofile(path.."/layout.lua")
  local V=dofile(path.."/features.lua")
  A.actions=V.actions
  H.actions,H.features,H.hash=V.actions,V.features,dofile(path.."/hash.lua")
  local bytes=read(path.."/controllers.bin")
  local pos=1
  H.w={}
  for _,r in ipairs(H.fields) do
    local name,format,n=r[1],r[2],r[3]
    local row={}
    H.w[name]=row
    for i=1,n do row[i],pos=string.unpack(format,bytes,pos) end
  end
  assert(pos==#bytes+1,"wrong controller length")
  function H.linear(name,x)
    local w=assert(H.w[name..".weight"],"unknown layer "..name)
    local bias=H.w[name..".bias"]
    local count=#w/#x
    assert(count==math.floor(count) and (not bias or #bias==count),name)
    local y={}
    for i=1,count do
      local s=bias and bias[i] or 0
      local offset=(i-1)*#x
      for j=1,#x do s=s+x[j]*w[offset+j] end
      y[i]=s
    end
    return y
  end
  local self=setmetatable({H=H},A)
  self.choice=dofile(path.."/choice.lua")
  self.general=dofile(path.."/general.lua")
  return self
end

function A.load(path,accelerator)
  local self=A.head(path)
  self.tact=dofile(path.."/tact.lua").load(path.."/model",assert(accelerator))
  return self
end

function A:bindVector(goal,vector)
  self.goal,self.vector=goal,vector
  self.commit,self.opening,self.bound=nil,nil,nil
end

function A:bind(goal)
  local ids=self.tact:tokenize(goal)
  local enc=self.tact:encode(ids)
  assert(#enc==#ids*512*4,"unexpected TACT vector shape")
  local pooled,pos={},1
  for j=1,512 do pooled[j]=0 end
  for i=1,#ids do
    for j=1,512 do
      local x
      x,pos=string.unpack("<f",enc,pos)
      pooled[j]=pooled[j]+x
    end
  end
  for j=1,512 do pooled[j]=pooled[j]/#ids end
  self:bindVector(goal,pooled)
  return #ids
end

function A:predict(reading)
  assert(self.goal,"bind the instruction first")
  local obs=normalize(reading)
  if not self.commit then
    self.opening=obs
    self.commit=self.choice.commit(self.H,self.goal,obs)
    if self.commit.route=="general" then
      self.bound=self.general.bind(self.H,self.goal,self.vector)
    end
  end
  local scores
  if self.bound then
    scores=self.general.scores(self.H,self.bound,obs)
  else
    scores=self.choice.scores(self.H,self.commit,self.opening,obs)
  end
  assert(#scores==20)
  local best,total=1,0
  for j=2,20 do if scores[j]>scores[best] then best=j end end
  for j=1,20 do total=total+math.exp(scores[j]-scores[best]) end
  return A.actions[best],1/total,scores,self.commit
end

return A
