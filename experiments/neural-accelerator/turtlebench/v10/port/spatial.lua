-- Appended to V9's program.lua by export.py. Reuse its five-token SiLU
-- forward pass, slot binding and fallback. Only the new reader is added.
local fallback=M.commit
local dimensions={{"near","far","midrow"},{"left","right","center","west_edge","east_edge"}}

local function actionJobs(tags)
  local limit=#tags+1
  local verbs=values(tags,"a.",1,limit)
  if #verbs~=2 then return nil end
  local jobs={}
  for i,entry in ipairs(verbs) do
    local p,verb=entry[1],entry[2]
    local past=min(p+13,i==1 and verbs[2][1] or limit)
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
  if jobs[1]~=jobs[2] then return jobs end
end

local function term(marks,start,past,shared)
  local key,masks=nil,{}
  for i=start,past-1 do
    local t=marks[i]
    if t:sub(1,2)=="k." then
      if key then return nil end
      key=t:sub(3)
    elseif t:sub(1,2)=="s." then
      masks[t:sub(3)]=true
    end
  end
  if not key and next(masks) then key=shared end
  if not palette[key] then
    if not next(masks) then return key end
    return nil
  end
  local regions={}
  for _,axis in ipairs(dimensions) do
    local found
    for _,region in ipairs(axis) do
      if masks[region] then
        if found then return nil end
        found=region
      end
    end
    if found then regions[#regions+1]=found end
  end
  return key.."."..(#regions==0 and "total" or table.concat(regions,"."))
end

local function side(marks,shared)
  local result,start,sign={},1,1
  for i=1,#marks+1 do
    local t=marks[i]
    if not t or t:sub(1,2)=="o." then
      local key=term(marks,start,i,shared)
      if not key or #result>=3 then return nil end
      result[#result+1]={key,sign}
      start,sign=i+1,t=="o.sub" and -1 or 1
    end
  end
  return result
end

local function expression(tags)
  local marks,materials={},{}
  local active,relation,split,pivot
  for _,tag in ipairs(tags) do
    local prefix=tag:sub(1,2)
    if tag=="unsupported" then return nil end
    if prefix=="q." then
      if relation then return nil end
      split,relation=#marks,tag:sub(3)
    elseif tag=="pivot" then
      if pivot then return nil end
      pivot=#marks
    elseif prefix=="k." then
      local key=tag:sub(3)
      if palette[key] then materials[key]=true end
      marks[#marks+1]=tag
    elseif prefix=="s." or prefix=="o." then
      active=true
      marks[#marks+1]=tag
    end
  end
  if not active or not relation then return nil end
  local shared=next(materials)
  if shared and next(materials,shared) then shared=nil end
  local left,right={},{}
  local hasBase=false
  for i,t in ipairs(marks) do
    if i<=(pivot or split) then
      left[#left+1]=t
      if t:sub(1,2)=="k." then hasBase=true end
    else
      right[#right+1]=t
    end
  end
  -- A threshold can precede its material. An explicit pivot wins over
  -- this inference even at the very start of the marked sequence.
  if not pivot and not hasBase then
    local digits,other={},false
    for _,t in ipairs(right) do
      if t:find("^k%.%d+$") then digits[#digits+1]=t
      elseif t:sub(1,2)=="k." then other=true end
    end
    if #digits==1 and other then
      for _,t in ipairs(right) do
        if t~=digits[1] then left[#left+1]=t end
      end
      right=digits
    end
  end
  local a,b=side(left,shared),side(right,shared)
  if not a or not b then return nil end
  local same,hasReading=#a==#b,false
  for i,item in ipairs(a) do
    if not b[i] or item[1]~=b[i][1] or item[2]~=b[i][2] then same=false end
  end
  for _,terms in ipairs({a,b}) do
    for _,item in ipairs(terms) do
      if not item[1]:find("^%d+$") then hasReading=true end
    end
  end
  if not same and hasReading then return {a,b},relation end
end

-- Only y=0 palette blocks belong to a spatial panel. Compute extrema
-- over the whole panel, before restricting the count to a material.
local function counter(obs)
  local facts={first=0,second=0,bricks=0,glass=0,inventory=0,fuel=obs.fuel}
  for _,stack in ipairs(obs.items) do
    local slot,name,n=stack[1],stack[2],stack[3]
    if slot==1 then facts.first=n elseif slot==2 then facts.second=n end
    if build[name] then facts[name]=(facts[name] or 0)+n end
    facts.inventory=facts.inventory+n
  end
  local axis,panel=axes[obs.facing],{}
  local lo,hi,west,east=math.huge,-math.huge,math.huge,-math.huge
  for _,block in ipairs(obs.blocks) do
    local m=block[4]:match("^[^%[]+")
    if block[2]==0 and palette[m] then
      local d=block[1]*axis[1]+block[3]*axis[2]
      local x=block[3]*axis[1]-block[1]*axis[2]
      panel[#panel+1]={d,x,m}
      lo,hi,west,east=min(lo,d),max(hi,d),min(west,x),max(east,x)
    end
  end
  for _,cell in ipairs(panel) do
    local d,x=cell[1],cell[2]
    cell.mask={total=true,left=x<0,right=x>0,center=x==0,west_edge=x==west,
               east_edge=x==east,near=d==lo,far=d==hi,midrow=2*d==lo+hi}
  end
  return function(key)
    if facts[key] then return facts[key] end
    if tonumber(key) then return tonumber(key) end
    local mat=key:match("^[^.]+")
    local n=0
    for _,cell in ipairs(panel) do
      if cell[3]==mat then
        local match=true
        for region in key:gmatch("%.([^.]+)") do
          if not cell.mask[region] then match=false end
        end
        if match then n=n+1 end
      end
    end
    facts[key]=n
    return n
  end
end

function M.commit(H,goal,obs)
  local reader=H.spatial
  reader.w={["reader.embed.weight"]=H.w["spatial.reader.embed.weight"]}
  reader.linear=function(name,x) return H.linear("spatial."..name,x) end
  local tags,tokens=predict(reader,goal)
  local sides,relation=expression(tags)
  local jobs=sides and actionJobs(tags)
  if not jobs then return fallback(H,goal,obs) end
  local logits=bind(H,jobs,tags,tokens)
  local count=counter(obs)
  local totals,counts={0,0},{{},{}}
  for i,terms in ipairs(sides) do
    for j,item in ipairs(terms) do
      counts[i][j]=count(item[1])
      totals[i]=totals[i]+item[2]*counts[i][j]
    end
  end
  local a,b=totals[1],totals[2]
  local comparisons={gt=a>b,lt=a<b,eq=a==b,ge=a>=b,le=a<=b,ne=a~=b}
  local branch=comparisons[relation] and 0 or 1
  return {route="conditional",method="spatial",job=jobs[branch+1],branch=branch,
          true_job=jobs[1],false_job=jobs[2],slot_logits=logits,operands=sides,
          relation=relation,values=totals,counts=counts}
end

return M
