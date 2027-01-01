-- Standalone host filesystem adapters. Never copied onto the floppy.
local baselineFiles = {
  ["/disk/test/baselines.lua"]="test/baselines.lua",
  ["/disk/test/kernel.wasm"]="deps/kernel.wasm",
  ["/disk/test/runtime.lua"]="upstream/crabcraft/host/runtime.lua",
  ["/disk/test/wasmcraft.lua"]="upstream/wasmcraft/dist/wasmcraft.lua",
}
local function hostPath(path)
  if baselineFiles[path] then return baselineFiles[path] end
  if path:sub(1,6)=="/disk/" then return "floppy"..path:sub(6) end
  if path:sub(1,1)=="/" then return "test/results/cobalt"..path end
  return path
end
local hostLoad = loadfile
function loadfile(path) return hostLoad(hostPath(path)) end
function dofile(path) return assert(loadfile(path))() end
fs = {}
function fs.open(path, mode)
  local f, err = io.open(hostPath(path),mode)
  if not f then return nil,err end
  return {
    readAll=function() return f:read("*a") end,
    writeLine=function(line) f:write(line.."\n") end,
    flush=function() f:flush() end,
    close=function() f:close() end,
  }
end
local task = ...
if task=="bench" then dofile("/disk/bench.lua")
elseif task=="baselines" then dofile("/disk/test/baselines.lua")
else error("Unknown task "..tostring(task)) end
