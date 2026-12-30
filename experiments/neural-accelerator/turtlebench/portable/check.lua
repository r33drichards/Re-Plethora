-- Standalone Cobalt parity harness. Never ship this on a deployment disk.
local fixture,path,filename=...
local samples=dofile(fixture)
fs={open=function(name,mode)
  local f=assert(io.open(name,mode))
  return {readAll=function() return f:read("*a") end,close=function() f:close() end}
end}
local A=dofile(path.."/adapter.lua")
local model=A.head(path.."/"..filename)
for i,name in ipairs(A.actions) do assert(name==samples.actions[i]) end
assert(loadfile(path.."/recommend.lua"))
for _,variant in ipairs({"fixed","reserve"}) do
  model.reserveAware=variant=="reserve"
  for _,episode in ipairs(samples.episodes) do
    model:bindVector(samples.goals[episode.goal])
    for i,obs in ipairs(episode.snapshots) do
      local decision,probability,logits=model:predict(obs)
      local bits=table.concat(A.features(obs,model.reserveAware))
      local scores={}
      for j,v in ipairs(logits) do scores[j]=("%.12g"):format(v) end
      print(table.concat({variant,episode.id,tostring(i),decision,("%.12g"):format(probability),
                          bits,table.concat(scores,",")},"|"))
    end
  end
end
