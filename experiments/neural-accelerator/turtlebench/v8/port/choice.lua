-- Native V8 decision and motor networks. All tensor indices are Lua indices.
-- Word IDs, predicted jobs and branch IDs retain their zero-based wire values.
local M = {}
local exp, sqrt, floor, abs = math.exp, math.sqrt, math.floor, math.abs
local min, max, log = math.min, math.max, math.log

local function sigmoid(x) return 1 / (1 + exp(-x)) end
local function silu(v)
  for i=1,#v do v[i] = v[i] * sigmoid(v[i]) end
  return v
end

local function argmax(v,first,last)
  local k = first or 1
  for i=k+1,last or #v do if v[i] > v[k] then k=i end end
  return k
end

local function softmax(v,first,last)
  local a,b = first or 1,last or #v
  local peak = v[argmax(v,a,b)]
  local result,total = {},0
  for i=a,b do
    local p = exp(v[i]-peak)
    total = total+p
    result[i-a+1] = p
  end
  for i=1,#result do result[i]=result[i]/total end
  return result
end

local function dot(a,b)
  local sum=0
  for j=1,#a do sum=sum+a[j]*b[j] end
  return sum
end

-- Encode each word with the same five-wide cross-correlation as Conv1d.
-- Pool over real tokens only. The maximum channel has a zero lower bound.
local function encode(H,goal)
  local weights,bias=H.w["choice.encode.weight"],H.w["choice.encode.bias"]
  local width=#bias
  local d=width/2
  local emb=H.w["choice.words.weight"]
  local x={}
  for token in goal:lower():gmatch("[a-z0-9]+") do
    local vector,offset={},(H.vocab[token] or 1)*d
    for i=1,d do vector[i]=emb[offset+i] end
    x[#x+1]=vector
  end
  local pooled,pad,window={},{},{}
  for i=1,2*width do pooled[i]=0 end
  for i=1,d do pad[i]=0 end
  x[-1],x[0]=pad,pad
  local n=#x
  for i=n+1,max(n,2)+6 do x[i]=pad end
  for p=1,n do
    -- Kernels have shape [output channel, embedding channel, offset].
    local a,b,c,e,f=x[p-2],x[p-1],x[p],x[p+1],x[p+2]
    for i=1,d do
      local j=(i-1)*5
      window[j+1],window[j+2],window[j+3],window[j+4],window[j+5]=a[i],b[i],c[i],e[i],f[i]
    end
    local k=0
    for out=1,width do
      local v=bias[out]
      for j=1,5*d do
        k=k+1
        v=v+window[j]*weights[k]
      end
      v=v*sigmoid(v)
      if v>pooled[out] then pooled[out]=v end
      pooled[width+out]=pooled[width+out]+v
    end
  end
  local scale=sqrt(max(1,n))
  for j=width+1,2*width do pooled[j]=pooled[j]/scale end
  local text=silu(H.linear("choice.summary.0",pooled))
  return text,softmax(H.linear("choice.route",text)),x,n,d
end

-- Token at the start of a span, sum of its next three words, then the next
-- three after that. Keep the two highest scores in original sentence order.
local function jobs(H,x,n,d,direct)
  local best,second = -math.huge,-math.huge
  local p,q,firstJob,secondJob
  local context={}
  for i=1,max(2,n) do
    for j=1,d do
      context[j]=x[i][j]
      context[d+j]=x[i+1][j]+x[i+2][j]+x[i+3][j]
      context[d*2+j]=x[i+4][j]+x[i+5][j]+x[i+6][j]
    end
    local span=silu(H.linear("choice.span",context))
    local verb=H.linear("choice.command",span)
    local k=argmax(verb,2)
    local sum=0
    for j=2,#verb do sum=sum+exp(verb[j]-verb[k]) end
    local score=i<=n and verb[k]+log(sum)-verb[1] or -1e6
    if score>second then
      local direction=argmax(H.linear("choice.direction",span))-1
      local job=(k-2)*6+direction
      if score>best then
        q,second,secondJob=p,best,firstJob
        p,best,firstJob=i,score,job
      else
        q,second,secondJob=i,score,job
      end
    end
  end
  if not direct and q<p then return secondJob,firstJob end
  return firstJob,secondJob
end

local headings={south=0,west=1,north=2,east=3}
local dx,dz={[0]=0,-1,0,1},{[0]=1,0,-1,0}
local function relative(x,y,z,base)
  local right=(base+1)%4
  return x*dx[base]+z*dz[base],y,x*dx[right]+z*dz[right]
end
local function block(name) return name:match("^[^%[]+") end
local function bit(v) return v and 1 or 0 end
local palette={gold_block=true,iron_block=true,diamond_block=true,emerald_block=true,
               stone=true,cobblestone=true}
local facets={"total","left","right","center","near","far","west_edge","east_edge"}

-- Each observed block, loose stack, inventory slot and floor gets its own
-- token. Histograms refer to the bounds of all palette blocks in this frame.
local function scene(H,obs)
  local base=assert(headings[obs.facing],"unknown facing")
  local counts={fuel=obs.fuel,inventory=0,loose=0}
  local panel,objects,hashes={},{},{}
  local near,far,left,right=math.huge,-math.huge,math.huge,-math.huge
  local function add(kind,x,y,z,name,count,slot)
    local f,h,r=relative(x,y,z,base)
    local material=block(name)
    local age=tonumber(name:match("age=(%d+)"))
    local v={bit(kind==0),bit(kind==1),bit(kind==2),bit(kind==3),
             x/12,y/6,z/12,f/12,h/6,r/12,count/16,slot/16,age and (age+1)/8 or 0}
    for i=1,#H.mats do v[#v+1]=bit(material==H.mats[i]) end
    local hash=hashes[name] or H.hash(name)
    hashes[name]=hash
    for i=1,4 do v[#v+1]=hash[i]/255 end
    objects[#objects+1]=silu(H.linear("choice.sensor",v))
    if kind==0 and palette[material] then
      panel[#panel+1]={f,r,material}
      near,far,left,right=min(near,f),max(far,f),min(left,r),max(right,r)
    end
  end
  for _,b in ipairs(obs.blocks) do add(0,b[1],b[2],b[3],b[4],1,0) end
  for _,e in ipairs(obs.entities) do
    add(1,e[1],e[2],e[3],e[4],e[5],0)
    counts.loose=counts.loose+e[5]
  end
  for _,s in ipairs(obs.items) do
    add(2,0,0,0,s[2],s[3],s[1])
    counts.inventory=counts.inventory+s[3]
    if s[1]==1 then counts.first=s[3] elseif s[1]==2 then counts.second=s[3] end
  end
  add(3,0,-1,0,obs.floor,1,0)
  for _,row in ipairs(panel) do
    local f,r,m=row[1],row[2],row[3]
    local present={true,r<0,r>0,r==0,f==near,f==far,r==left,r==right}
    for i=1,#facets do
      if present[i] then
        local key=m.."."..facets[i]
        counts[key]=(counts[key] or 0)+1
      end
    end
  end
  local facts={}
  for i,key in ipairs(H.keys) do facts[i]=counts[key] or tonumber(key) or 0 end
  return objects,facts
end

local function reason(H,text,obs)
  local objects,facts=scene(H,obs)
  local focus=H.linear("choice.focus",text)
  local scores={}
  for i=1,#objects do scores[i]=dot(objects[i],focus)/sqrt(#focus) end
  local weights=softmax(scores)
  local fused={}
  for j=1,#focus do
    local pooled=0
    for i=1,#objects do pooled=pooled+objects[i][j]*weights[i] end
    fused[j]=pooled*(2*sigmoid(2*text[j])-1)
  end
  local residual=H.linear("choice.fuse.2",silu(H.linear("choice.fuse.0",fused)))[1]
  local query=H.linear("choice.attribute",text)
  local a=dot(softmax(query,1,#facts),facts)
  local b=dot(softmax(query,#facts+1),facts)
  local delta=max(-12,min(12,a-b))
  local features={delta,abs(delta),min(30,a+b)/10}
  local tests=H.linear("choice.test.2",silu(H.linear("choice.test.0",features)))
  local comp=dot(tests,softmax(H.linear("choice.relation",text)))
  local inverse=softmax(H.linear("choice.reverse",text))[2]
  return (1-2*inverse)*(comp+residual)
end

function M.commit(H,goal,obs)
  local text,prob,x,n,d=encode(H,goal)
  local route=argmax(prob)
  if route==1 or (route==2 and prob[2]<.97) then return {route="general"} end
  local a,b=jobs(H,x,n,d,route==2)
  if route==2 then return {route="direct",job=a} end
  local z=reason(H,text,obs)
  return {route="conditional",job=z<0 and b or a,branch=bit(z<0),probability=sigmoid(z)}
end

local build={"bricks","glass","stone","cobblestone"}
local isBuild={bricks=true,glass=true,stone=true,cobblestone=true}

-- Use the opening heading for local coordinates even after a turn.
function M.scores(H,commit,opening,obs)
  local job=assert(commit.job,"V8 motor requires a job")
  local op,dir=floor(job/6),job%6
  local base=headings[opening.facing]
  local state={}
  local function flags(k,n)
    for i=0,n-1 do state[#state+1]=bit(i==k) end
  end
  flags(op,6)
  flags(dir,6)
  flags((headings[obs.facing]-base)%4,4)
  flags(obs.slot-1,2)
  state[#state+1]=bit(obs.previous=="start")
  for _,action in ipairs(H.actions) do state[#state+1]=bit(obs.previous==action) end
  local p,q=obs.pos,opening.pos
  local f,h,r=relative(p[1]-q[1],p[2]-q[2],p[3]-q[3],base)
  state[#state+1]=f
  state[#state+1]=h
  state[#state+1]=r
  state[#state+1]=bit(f~=0 or h~=0 or r~=0)
  local inventory={}
  for _,s in ipairs(obs.items) do if s[3]>0 then inventory[s[1]]=s[2] end end
  for slot=1,2 do
    for _,m in ipairs(build) do state[#state+1]=bit(inventory[slot]==m) end
  end
  state[#state+1]=bit(op>=2 and inventory[obs.slot]==build[op-1])
  local cells={[6]=block(obs.floor)}
  for _,b in ipairs(obs.blocks) do
    local x,y,z=relative(b[1],b[2],b[3],base)
    if abs(x)+abs(y)+abs(z)==1 and y~=-1 then
      local k=x==1 and 1 or z==1 and 2 or x==-1 and 3 or z==-1 and 4 or 5
      cells[k]=block(b[4])
    end
  end
  for j=1,6 do
    local m=cells[j] or "air"
    state[#state+1]=bit(m=="air")
    state[#state+1]=bit(isBuild[m])
    state[#state+1]=bit(m=="wheat" or m=="carrots")
    state[#state+1]=bit(m:sub(-4)=="_ore")
  end
  local hidden=silu(H.linear("motor.net.0",state))
  return H.linear("motor.net.4",silu(H.linear("motor.net.2",hidden)))
end

return M
