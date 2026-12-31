-- V11 adds a new goal reader and action-slot head. The previous commit
-- function and all of its weights remain available as a fallback.
local priorCommit=M.commit

-- Resolve lateral words separately for operands and action arguments.
-- Keep both the original tags and V10's fallback reader unmodified.
local boundaries={["."]=true,[";"]=true,["!"]=true,["?"]=true,[","]=true,
                  ["if"]=true,when=true,unless=true,whether=true}
local pre={the=true,your=true,on=true,at=true,to=true,its=true,far=true,extreme=true}
local post={side=true,half=true,of=true,portion=true,columns=true,column=true,edge=true}
local edge={left="west_edge",right="east_edge"}
local truthLabels={["true"]="c.yes",yes="c.yes",["false"]="c.no",no="c.no"}
local exceptions={that=true,more=true,less=true,fewer=true}

local function scoped(tags,tokens)
  local out,inside={},false
  for i,tag in ipairs(tags) do
    local before,word,after=tokens[i-1],tokens[i],tokens[i+1]
    local prefix=tag:sub(1,2)
    out[i]=tag
    if prefix=="a." then inside=true
    elseif boundaries[word] or prefix=="q." or prefix=="o." or
           tag:sub(1,4)=="c.if" or tag:sub(1,8)=="c.unless" then
      inside=false
    end
    if inside then
      if edge[word] then out[i]="d."..word
      elseif prefix=="s." then out[i]="_" end
      if out[i]:sub(1,2)=="d." then inside=false end
    elseif edge[word] and (pre[before] or post[after]) then
      local extreme=after=="edge" or before=="far" or before=="extreme"
      out[i]="s."..(extreme and edge[word] or word)
      if before=="far" and out[i-1]=="s.far" then out[i-1]="_" end
    end
    if truthLabels[word] and before~="not" and not exceptions[after] then
      out[i]=truthLabels[word]
    end
  end
  return out
end

local function boundProgram(reader,tags,tokens)
  for _,t in ipairs(tags) do if t=="unsupported" then return end end
  tags=scoped(tags,tokens)
  local operands,relation=expression(tags)
  local jobs=operands and actionJobs(tags)
  if not jobs then return end
  local logits=bind(reader,jobs,tags,tokens)
  return jobs,operands,relation,logits
end

function M.commit(H,goal,obs)
  local reader=H.bound
  reader.w={["reader.embed.weight"]=H.w["bound.reader.embed.weight"]}
  reader.linear=function(name,x) return H.linear("bound."..name,x) end
  local tags,tokens=predict(reader,goal)
  local jobs,operands,relation,logits=boundProgram(reader,tags,tokens)
  if not jobs then return priorCommit(H,goal,obs) end
  local count=counter(obs)
  local totals,counts={0,0},{{},{}}
  for i,terms in ipairs(operands) do
    for j,item in ipairs(terms) do
      counts[i][j]=count(item[1])
      totals[i]=totals[i]+item[2]*counts[i][j]
    end
  end
  local a,b=totals[1],totals[2]
  local comparisons={gt=a>b,lt=a<b,eq=a==b,ge=a>=b,le=a<=b,ne=a~=b}
  local branch=comparisons[relation] and 0 or 1
  return {route="conditional",method="bound",job=jobs[branch+1],branch=branch,
          true_job=jobs[1],false_job=jobs[2],slot_logits=logits,operands=operands,
          relation=relation,values=totals,counts=counts}
end

return M
