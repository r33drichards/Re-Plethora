-- The frozen V14 reader remains available if the frame is incomplete.
local commitV14=M.commit

local function predictFrame(H,goal)
  local reader=H.framed
  local width,r=reader.reader_width/2,reader.radius
  local embedding=H.w["framed.reader.embed.weight"]
  local tokens,offsets={},{}
  local text=goal:lower():gsub("([.,!?;:])"," %1 ")
  for word in text:gmatch("[a-z0-9.,!?;:]+") do
    tokens[#tokens+1]=word
    offsets[#offsets+1]=(reader.reader_vocab[word] or 1)*width
  end
  local tags,roles,window={},{},{}
  for i,center in ipairs(offsets) do
    for k=0,2*r do
      local offset=offsets[i-r+k] or 0
      for j=1,width do window[k*width+j]=embedding[offset+j] end
    end
    local hidden=H.linear("framed.reader.net.0",window)
    for j,x in ipairs(hidden) do hidden[j]=x/(1+exp(-x)) end
    local logits=H.linear("framed.reader.net.2",hidden)
    -- Independent argmax for the four boundary labels and the semantic tags.
    local role,tag=1,5
    for j=2,4 do if logits[j]>logits[role] then role=j end end
    for j=6,#logits do if logits[j]>logits[tag] then tag=j end end
    roles[i]=role-1
    tags[i]=center==width and "_" or reader.reader_tags[tag-4]
  end
  return tags,roles,tokens
end

-- Python and the receipts use zero-based half-open spans, including for goals.
local weights={-1,2,-4,-3}
local function interval(roles)
  local score,best,start,span=0,0,0
  for i,role in ipairs(roles) do
    score=score+weights[role+1]
    if score>best then best,span=score,{start,i} end
    if score<=0 then start,score=i,0 end
  end
  return span
end

local function maskFrame(tags,tokens,roles,span)
  local labels=scoped(tags,tokens)
  for i,t in ipairs(labels) do
    local prefix=t:sub(1,2)
    local keep
    if i>span[1] and i<=span[2] then
      keep=prefix=="k." or prefix=="q." or prefix=="s." or prefix=="o." or
           t=="pivot" or t=="unsupported"
    else
      keep=(roles[i]==2 and (prefix=="a." or prefix=="b." or prefix=="d.")) or
           (roles[i]==3 and prefix=="c.")
    end
    if not keep then labels[i]="_" end
  end
  return labels
end

local relative={{1,0,0},{0,0,1},{-1,0,0},{0,0,-1},{0,1,0},{0,-1,0}}
local function objectives(labels)
  local limit=#labels+1
  local verbs=values(labels,"a.",1,limit)
  if #verbs~=2 then return end
  local jobs,goals={},{}
  for i,entry in ipairs(verbs) do
    local p,verb=entry[1],entry[2]
    local past=i==1 and verbs[2][1] or limit
    local dir=values(labels,"d.",p+1,past)
    local mats=values(labels,"b.",p+1,past)
    if #dir~=1 or (verb=="place" and #mats~=1) then return end
    local last,side=dir[1][1],dir[1][2]
    for _,m in ipairs(mats) do last=max(last,m[1]) end
    local mat=verb=="place" and mats[1][2] or ""
    local op=verb=="place" and build[mat] or (verb=="move" and 1 or 0)
    local offset=relative[directions[side]+1]
    local effect=verb=="place" and mat or (verb=="dig" and "clear" or "occupy")
    jobs[i]=6*op+directions[side]
    goals[i]={verb=verb,direction=side,material=mat,start=p-1,["end"]=last,
              offset=offset,effect=effect,finish=verb=="move" and offset or {0,0,0}}
  end
  if jobs[1]~=jobs[2] then return jobs,goals end
end

local function compileFrame(reader,tags,roles,tokens)
  local span=interval(roles)
  if not span then return end
  local labels=maskFrame(tags,tokens,roles,span)
  local operands,relation=expression(labels)
  if not operands then return end
  local jobs,goals=objectives(labels)
  if not jobs then return end
  local first=jobs[1]
  local logits=bind(reader,jobs,labels,tokens)
  if first~=jobs[1] then goals[1],goals[2]=goals[2],goals[1] end
  return {route="conditional",method="framed",span=span,regions=roles,goals=goals,
          true_job=jobs[1],false_job=jobs[2],slot_logits=logits,
          operands=operands,relation=relation}
end

-- CC's default JSON logger rejects shared table references, including
-- coincident offsets and a selected objective that also occurs in goals.
local function independent(value)
  if type(value)~="table" then return value end
  local result={}
  for k,v in pairs(value) do result[k]=independent(v) end
  return result
end

function M.commit(H,goal,obs)
  local reader=H.framed
  reader.linear=function(name,x) return H.linear("framed."..name,x) end
  local frame=compileFrame(reader,predictFrame(H,goal))
  if not frame then return commitV14(H,goal,obs) end
  local count=counter(obs)
  local totals,counts={0,0},{{},{}}
  for i,terms in ipairs(frame.operands) do
    for j,item in ipairs(terms) do
      counts[i][j]=count(item[1])
      totals[i]=totals[i]+item[2]*counts[i][j]
    end
  end
  local a,b=totals[1],totals[2]
  local truth=({gt=a>b,lt=a<b,eq=a==b,ge=a>=b,le=a<=b,ne=a~=b})[frame.relation]
  frame.branch=truth and 0 or 1
  frame.job=truth and frame.true_job or frame.false_job
  frame.objective=frame.goals[frame.branch+1]
  frame.values,frame.counts=totals,counts
  return independent(frame)
end

return M
