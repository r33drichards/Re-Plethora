-- The frozen V23 path handles requests outside the arithmetic reader.
local commitV23=M.commit
local binary={mul=true,gap=true,min=true,max=true,div=true,mod=true,add=true,sub=true}
local scale={double="2",triple="3",quad="4"}

local function arithmeticLabels(H,goal)
  -- The two models share the boundary architecture but not the reader weights.
  local w={["framed.reader.embed.weight"]=H.w["arithmetic.reader.embed.weight"]}
  local reader={framed=H.arithmetic,w=w}
  reader.linear=function(name,x) return H.linear("arithmetic."..name:sub(8),x) end
  return predictFrame(reader,goal)
end

local function mathSide(seq,shared)
  local op,current,keys=nil,{},{}
  local hasBase=false
  local function finish()
    local key=term(current,1,#current+1,shared)
    if not key then return false end
    keys[#keys+1]=key
    current,hasBase={},false
    return true
  end
  for _,t in ipairs(seq) do
    local prefix,name=t:sub(1,2),t:sub(3)
    if prefix=="m." then
      if op and op~=name then return end
      op=name
    end
    if prefix=="s." or prefix=="k." then
      if prefix=="k." and hasBase and not finish() then return end
      current[#current+1]=t
      if prefix=="k." then hasBase=true end
    elseif #current>0 and (t=="sep" or binary[name]) and not finish() then return end
  end
  if #current>0 and not finish() then return end
  op=op or "id"
  if scale[op] then
    table.insert(keys,1,scale[op])
    op="mul"
  end
  if #keys~=(binary[op] and 2 or 1) then return end
  if op=="dist" and not keys[1]:find(".",1,true) then return end
  return op,keys
end

local function mathExpression(labels)
  local left,right,sides,materials={},{},{},{}
  local relation,dist,extra=nil,false,false
  for _,t in ipairs(labels) do
    local prefix=t:sub(1,2)
    if prefix=="q." then
      if relation then return end
      relation=t:sub(3)
    elseif prefix=="m." or prefix=="s." or prefix=="k." or t=="sep" then
      if prefix=="k." then
        if palette[t:sub(3)] then materials[t:sub(3)]=true else extra=true end
      elseif prefix=="s." then
        if t=="s.left" or t=="s.right" then sides[#sides+1]=t else extra=true end
      elseif t=="m.dist" then dist=true end
      local side=relation and right or left
      side[#side+1]=t
    end
  end
  if not relation then return end
  local shared=next(materials)
  if shared and next(materials,shared) then shared=nil end
  if shared and dist and not extra and #sides==2 and sides[1]~=sides[2] then
    left={"m.dist","k."..shared,sides[1]}
    right={"m.dist","k."..shared,sides[2]}
  end
  local a,x=mathSide(left,shared)
  local b,y=mathSide(right,shared)
  if not a or not b or (a=="id" and b=="id") then return end
  return {a,b},{x,y},relation
end

local function abstain(reason)
  return {route="abstain",method="abstain",reason=reason}
end

local function compileMath(H,tags,roles,tokens)
  local span=interval(roles)
  if not span then return end
  local found,missing,cues,verbs=false,false,false,0
  local labels=scoped(tags,tokens)
  for i,t in ipairs(labels) do
    local active=(i>span[1] and i<=span[2]) or roles[i]==1
    if active and tags[i]:sub(1,2)=="m." then found=true end
    if active and tags[i]=="unsupported" then missing=true end
    local p=t:sub(1,2)
    local keep=(active and (p=="s." or p=="m." or p=="k." or p=="q." or t=="sep"))
             or (roles[i]==2 and (p=="a." or p=="b." or p=="d."))
             or (roles[i]==3 and p=="c.")
    if not keep then labels[i]="_"
    elseif p=="a." then verbs=verbs+1
    elseif p=="c." then cues=true end
  end
  if not (found or missing) or (not cues and verbs<2) then return end
  if missing then return abstain("unsupported") end
  local operators,operands,relation=mathExpression(labels)
  if not operators then return abstain("incomplete_expression") end
  local jobs,goals=objectives(labels)
  if not jobs then return abstain("incomplete_goals") end
  local first=jobs[1]
  local head={linear=function(name,x) return H.linear("framed."..name,x) end}
  local logits=bind(head,jobs,labels,tokens)
  if first~=jobs[1] then goals[1],goals[2]=goals[2],goals[1] end
  return {route="conditional",method="math",span=span,regions=roles,goals=goals,
          true_job=jobs[1],false_job=jobs[2],slot_logits=logits,
          operators=operators,operands=operands,relation=relation}
end

local function reduce(op,a,b)
  if op=="id" or op=="dist" then return a end
  if op=="mul" then return a*b end
  if op=="gap" then return abs(a-b) end
  if op=="min" then return min(a,b) end
  if op=="max" then return max(a,b) end
  if op=="div" then return math.floor(a/b) end
  if op=="mod" then return a%b end
  if op=="add" then return a+b end
  if op=="sub" then return a-b end
  error("Unknown operator: "..op)
end

local function executeMath(frame,obs)
  local count=counter(obs)
  local totals,counts={},{{},{}}
  for i,keys in ipairs(frame.operands) do
    local op=frame.operators[i]
    local read=op=="dist" and counter(obs,true) or count
    for j,key in ipairs(keys) do counts[i][j]=read(key) end
    local a,b=counts[i][1],counts[i][2]
    if (op=="div" or op=="mod") and b==0 then return abstain("zero_divisor") end
    totals[i]=reduce(op,a,b)
  end
  local a,b=totals[1],totals[2]
  local truth=({gt=a>b,lt=a<b,eq=a==b,ge=a>=b,le=a<=b,ne=a~=b})[frame.relation]
  frame.branch=truth and 0 or 1
  frame.job=truth and frame.true_job or frame.false_job
  frame.objective=frame.goals[frame.branch+1]
  frame.values,frame.counts=totals,counts
  return independent(frame)
end

function M.commit(H,goal,obs)
  local frame=compileMath(H,arithmeticLabels(H,goal))
  if not frame then return commitV23(H,goal,obs) end
  if frame.route=="abstain" then return frame end
  return executeMath(frame,obs)
end

return M
