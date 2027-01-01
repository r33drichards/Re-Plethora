-- Print the command for one observation. This program never moves the turtle.
local path,mode=...
assert(path and (mode==nil or mode=="--reserve"),
  "Usage: /disk/recommend.lua <observation.json> [--reserve]")
local f=assert(fs.open(path,"r"))
local sample=assert(textutils.unserializeJSON(f.readAll()))
f.close()
local A=dofile("/disk/adapter.lua")
local accelerator=assert(peripheral.find("neural_accelerator"),"Missing accelerator")
local model=A.load("/disk",accelerator,mode=="--reserve")
model:bind(assert(sample.goal))
local action,confidence=model:predict(assert(sample.obs))
print(action,("%.6f"):format(confidence))
