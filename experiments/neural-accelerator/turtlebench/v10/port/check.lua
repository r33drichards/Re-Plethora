-- Offline harness. The installed floppy excludes this file and all test frames.
local path,fixture=...
local cases=dofile(fixture)
fs={open=function(name,mode)
  local f=assert(io.open(name,mode))
  return {readAll=function() return f:read("*a") end,close=function() f:close() end}
end}
local model=dofile(path.."/policy.lua").head(path)
local function format(s) return ("%.12g"):format(s) end
local function row(v)
  local w={}
  for i,x in ipairs(v) do w[i]=format(x) end
  return table.concat(w,",")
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
        terms[#terms+1]=table.concat({k,item[1],item[2],c.counts[k][t]},":")
      end
    end
    print(table.concat({i,j,c.route,c.job or -1,c.branch or -1,c.method or "v8",
                        c.true_job or -1,c.false_job or -1,row(c.values or {}),action,
                        format(c.probability or -1),format(p),row(logits),row(slots),
                        c.relation or "",table.concat(terms,",")},"|"))
  end
end
