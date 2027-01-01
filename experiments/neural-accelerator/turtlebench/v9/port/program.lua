-- V9 semantic reader, compiler and slot binding. See v9/slots.py and lab/reader.py.
-- Slot scores use only the tag sequence and sentence boundaries.
local M = {}
local abs, min, max, exp = math.abs, math.min, math.max, math.exp
local directions={front=0,right=1,back=2,left=3,above=4,below=5}
local build={bricks=2,glass=3,stone=4,cobblestone=5}
local palette={gold_block=true,iron_block=true,diamond_block=true,
               emerald_block=true,stone=true,cobblestone=true}

local function predict(H,goal)
  local width=H.reader_width/2
  local embedding=H.w["reader.embed.weight"]
  local tokens,offsets={},{0,0}
  local text=goal:lower():gsub("([.,!?;:])"," %1 ")
  for word in text:gmatch("[a-z0-9.,!?;:]+") do
    tokens[#tokens+1]=word
    offsets[#offsets+1]=(H.reader_vocab[word] or 1)*width
  end
  local n=#offsets-2
  offsets[n+3],offsets[n+4]=0,0
  local tags,window={},{}
  for i=1,n do
    -- The ignore mode suppresses only the current unknown token. Its
    -- embedding still contributes to the four overlapping neighbor windows.
    if offsets[i+2]==width then
      tags[i]="_"
    else
      for k=0,4 do
        local offset=offsets[i+k]
        for j=1,width do window[k*width+j]=embedding[offset+j] end
      end
      local hidden=H.linear("reader.net.0",window)
      for j=1,#hidden do hidden[j]=hidden[j]/(1+exp(-hidden[j])) end
      local logits=H.linear("reader.net.2",hidden)
      local best=1
      for j=2,#logits do if logits[j]>logits[best] then best=j end end
      tags[i]=H.reader_tags[best]
    end
  end
  return tags,tokens
end

-- Intervals are half open. Retaining token positions lets a modifier attach
-- to the nearest base, even when its phrase comes before the noun.
local function values(tags,prefix,first,past)
  local out={}
  for i=first,past-1 do
    local t=tags[i]
    if t:sub(1,2)==prefix then out[#out+1]={i,t:sub(3)} end
  end
  return out
end

local function operand(tags,first,past)
  local bases=values(tags,"k.",first,past)
  local ops=values(tags,"o.",first,past)
  if #bases<1 or #bases>2 or #ops~=#bases-1 then return nil end
  local scopes=values(tags,"s.",first,past)
  local terms={}
  for i,base in ipairs(bases) do
    local key=base[2]
    if palette[key] then
      local best,region=math.huge,"total"
      for _,scope in ipairs(scopes) do
        local h,name=scope[1],scope[2]
        -- Python min first breaks a base-distance tie by position, then
        -- equal distances between scopes by the lexicographic scope name.
        local owner=1
        if bases[2] and abs(h-bases[2][1])<abs(h-bases[1][1]) then owner=2 end
        local distance=abs(h-base[1])
        if owner==i and (distance<best or (distance==best and name<region)) then
          best,region=distance,name
        end
      end
      key=key.."."..region
    end
    terms[i]={key,(i==2 and ops[1][2]=="sub") and -1 or 1}
  end
  return terms
end

local function compile(tags)
  for _,t in ipairs(tags) do if t=="unsupported" then return nil end end
  local limit=#tags+1
  local verbs=values(tags,"a.",1,limit)
  local relations=values(tags,"q.",1,limit)
  if #verbs~=2 or #relations~=1 then return nil end
  local jobs={}
  for i,entry in ipairs(verbs) do
    local p,verb=entry[1],entry[2]
    local past=min(p+11,i==1 and verbs[2][1] or limit)
    local dir=values(tags,"d.",p+1,past)[1]
    if not dir then return nil end
    local op=verb=="move" and 1 or 0
    if verb=="place" then
      local mat=values(tags,"b.",p+1,past)[1]
      if not mat then return nil end
      op=build[mat[2]]
    end
    jobs[i]=6*op+directions[dir[2]]
  end
  if jobs[1]==jobs[2] then return nil end
  local split=relations[1][1]
  local a,b=operand(tags,1,split),operand(tags,split+1,limit)
  if not a or not b then return nil end
  return {jobs=jobs,relation=relations[1][2],operands={a,b}}
end

-- SYMBOLS order in v9/slots.py. One-hot contexts extend six structural
-- symbols each way around each surface action, excluding the center.
local symbols={action=1,test=2,["c.yes"]=3,["c.no"]=4,["c.if"]=5,
               ["c.unless"]=6,["c.other"]=7,stop=8,comma=9}
local function bind(H,jobs,tags,tokens)
  local stream,centers={},{}
  for i,t in ipairs(tags) do
    local prefix=t:sub(1,2)
    local symbol
    if prefix=="a." then
      centers[#centers+1]=#stream+1
      symbol="action"
    elseif prefix=="q." then symbol="test"
    elseif prefix=="c." then symbol=t
    elseif tokens[i]:find("^[.!?;]$") then symbol="stop"
    elseif tokens[i]:find("^[,:]$") then symbol="comma" end
    if symbol then stream[#stream+1]=assert(symbols[symbol],symbol) end
  end
  local scores={}
  for i,center in ipairs(centers) do
    local x={}
    for k=1,108 do x[k]=0 end
    for k=0,11 do
      local index=center+k-6+(k>=6 and 1 or 0)
      local symbol=stream[index]
      if symbol then x[k*9+symbol]=1 end
    end
    local hidden=H.linear("slot.0",x)
    for j=1,#hidden do hidden[j]=hidden[j]/(1+exp(-hidden[j])) end
    scores[i]=H.linear("slot.2",hidden)
  end
  -- Preserve surface order on a tie. World facts enter after this step.
  local a,b=scores[1],scores[2]
  if a[2]+b[1]>a[1]+b[2] then jobs[1],jobs[2]=jobs[2],jobs[1] end
  return scores
end

-- Rebuild only the quantities used by the reader. V8's scene encoder also
-- builds object embeddings, which the integer executor does not consume.
local axes={south={0,1},west={-1,0},north={0,-1},east={1,0}}
local facets={"total","left","right","center","near","far","west_edge","east_edge"}
local function quantities(obs)
  local f={first=0,second=0,inventory=0,fuel=obs.fuel,loose=0}
  for mat in pairs(build) do f[mat]=0 end
  for _,stack in ipairs(obs.items) do
    local slot,name,count=stack[1],stack[2],stack[3]
    f.inventory=f.inventory+count
    if slot==1 then f.first=count elseif slot==2 then f.second=count end
    if build[name] then f[name]=f[name]+count end
  end
  for _,drop in ipairs(obs.entities) do f.loose=f.loose+drop[5] end
  local axis=axes[obs.facing]
  local panel={}
  local near,far,left,right=math.huge,-math.huge,math.huge,-math.huge
  for _,row in ipairs(obs.blocks) do
    local m=row[4]:match("^[^%[]+")
    if palette[m] then
      local a=row[1]*axis[1]+row[3]*axis[2]
      local b=row[3]*axis[1]-row[1]*axis[2]
      panel[#panel+1]={a,b,m}
      near,far,left,right=min(near,a),max(far,a),min(left,b),max(right,b)
    end
  end
  for _,row in ipairs(panel) do
    local a,b,m=row[1],row[2],row[3]
    local mask={true,b<0,b>0,b==0,a==near,a==far,b==left,b==right}
    for i,facet in ipairs(facets) do
      if mask[i] then
        local key=m.."."..facet
        f[key]=(f[key] or 0)+1
      end
    end
  end
  return f
end

local function evaluate(side,facts)
  local sum=0
  for _,term in ipairs(side) do
    local key=term[1]
    sum=sum+term[2]*(facts[key] or tonumber(key) or 0)
  end
  return sum
end

function M.commit(H,goal,obs)
  local tags,tokens=predict(H,goal)
  local program=compile(tags)
  if not program then return nil end
  local scores=bind(H,program.jobs,tags,tokens)
  local facts=quantities(obs)
  local a=evaluate(program.operands[1],facts)
  local b=evaluate(program.operands[2],facts)
  local comparisons={gt=a>b,lt=a<b,eq=a==b,ge=a>=b,le=a<=b,ne=a~=b}
  local truth=comparisons[program.relation]
  local branch=truth and 0 or 1
  return {route="conditional",job=program.jobs[branch+1],branch=branch,
          method="slots",values={a,b},slot_logits=scores,
          true_job=program.jobs[1],false_job=program.jobs[2]}
end

return M
