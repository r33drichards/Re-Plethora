-- Offline harness. The installed floppy excludes this file and all test frames.
local path,fixture=...
local cases=dofile(fixture)
fs={open=function(name,mode)
  local f=assert(io.open(name,mode))
  return {readAll=function() return f:read("*a") end,close=function() f:close() end}
end}
local model=dofile(path.."/policy.lua").head(path)
-- The offline test repeatedly encounters the same local word window. Cache
-- the exact product for one frozen layer and one bit-identical input vector.
-- SiLU updates its input in place, so never hand a cached row back directly.
-- Check the first reuse of every layer against an uncached recomputation.
local H=model.H
local linear=H.linear
local cache,checked,formats={},{},{}
function H.linear(name,x)
  if not name:find("reader.net.",1,true) then return linear(name,x) end
  local rows=cache[name]
  if not rows then rows={} cache[name]=rows end
  if not formats[#x] then formats[#x]="<"..string.rep("d",#x) end
  local key=string.pack(formats[#x],table.unpack(x))
  local row=rows[key]
  if not row then
    row=linear(name,x)
    rows[key]=row
  elseif not checked[name] then
    local direct=linear(name,x)
    assert(#row==#direct)
    for i,n in ipairs(row) do assert(n==direct[i]) end
    checked[name]=true
  end
  return {table.unpack(row)}
end

local function format(s) return ("%.12g"):format(s) end
local function row(v)
  local w={}
  for i,x in ipairs(v) do w[i]=format(x) end
  return table.concat(w,",")
end
local function goal(g)
  return table.concat({g.verb,g.direction,g.material,g.start,g["end"],g.effect,
                       table.concat(g.offset,","),table.concat(g.finish,",")},":")
end
local function frame(c)
  if c.method~="framed" and c.method~="math" then return "" end
  return table.concat({table.concat(c.span,","),table.concat(c.regions),
                       goal(c.goals[1]),goal(c.goals[2]),goal(c.objective)},";")
end
for i,item in ipairs(cases) do
  model:bindVector(item.goal,item.vector)
  for j,obs in ipairs(item.snapshots) do
    local action,p,logits,c=model:predict(obs)
    local slots={}
    for _,v in ipairs(c.slot_logits or {}) do
      for _,score in ipairs(v) do slots[#slots+1]=score end
    end
    local terms={}
    for k,side in ipairs(c.operands or {}) do
      for t,item in ipairs(side) do
        if c.method=="math" then item={item,1} end
        terms[#terms+1]=table.concat({k,item[1],item[2],c.counts[k][t]},":")
      end
    end
    print(table.concat({i,j,c.route,c.job or -1,c.branch or -1,c.method or "v8",
                        c.true_job or -1,c.false_job or -1,row(c.values or {}),action,
                        format(c.probability or -1),format(p),row(logits),row(slots),
                        c.relation or "",table.concat(terms,","),frame(c),
                        table.concat(c.operators or {},","),c.reason or ""},"|"))
  end
end
