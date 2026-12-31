-- Offline Cobalt harness. The deployment payload excludes test frames and labels.
local path,fixture=...
local cases=dofile(fixture)
fs={open=function(name,mode)
  local f=assert(io.open(name,mode))
  return {readAll=function() return f:read("*a") end,close=function() f:close() end}
end}
local model=dofile(path.."/policy.lua").head(path)
for i,item in ipairs(cases) do
  model:bindVector(item.goal,item.vector)
  for j,obs in ipairs(item.snapshots) do
    local action,p,logits,c=model:predict(obs)
    local w={}
    for k,s in ipairs(logits) do w[k]=("%.12g"):format(s) end
    print(table.concat({i,j,c.route,c.job or -1,c.branch or -1,("%.12g"):format(c.probability or -1),
                        action,("%.12g"):format(p),table.concat(w,",")},"|"))
  end
end
