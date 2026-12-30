"""Drive the optional Lua program in standalone Cobalt with two CC peripheral stubs."""
import json
import subprocess
from pathlib import Path

from .case import case
from .policy import Policy
from .train import Practice

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

PRELUDE = r'''
fs = {
    getDir = function() return "." end,
    combine = function(dir, path) return dir.."/"..path end,
    open = function(path, mode)
        local f = assert(io.open(path, mode))
        return {readAll=function() return f:read("*a") end, close=function() f:close() end}
    end
}
shell = {getRunningProgram=function() return "build_beacon.lua" end}
local function test(scan)
    local i = 1
    local function state() return observations[i] end
    local function action(a)
        assert(a == state().a, "Action mismatch at "..i.." got "..a)
        i = i + 1
        return true
    end
    local function block(n)
        if n and n~="air" then return {name="minecraft:"..n} end
    end
    turtle = {
        getSelectedSlot=function() return state().slot end,
        getFuelLevel=function() return state().fuel end,
        getItemDetail=function(slot) return block(state().items[slot]) end,
        getItemCount=function(slot) return state().counts[slot] or 0 end,
        detectDown=function() return state().floor~="air" end,
        inspectDown=function() return turtle.detectDown(),block(state().floor) end,
        select=function(slot) return action("select"..slot) end
    }
    for _,name in ipairs({"placeDown","forward","back","up","down","turnRight","turnLeft"}) do
        turtle[name]=function() return action(name) end
    end
    peripheral = {find = function() if scan then return {scan=function() return state().blocks end} end end}
    dofile("build_beacon.lua")
    assert(i==#observations and state().a=="stop", "Incorrect terminal action")
end
test(true)
test(false)
'''


def replay_script():
    policy = Policy()
    row = case()
    world = Practice(row["fixture"])
    entries, predictions = [], []
    for expected in row["plan"]:
        obs = world.observe()
        a, p = policy.decide([(row["fixture"]["goal"], obs)])[0]
        assert a == expected
        predictions.append((a, p))
        blocks = ",".join('{x=%d,y=%d,z=%d,name="minecraft:%s"}' % tuple(b) for b in obs["blocks"])
        items = ",".join(f'[{s}]={json.dumps(n)}' for s, n, _ in obs["items"])
        counts = ",".join(f'[{s}]={c}' for s, _, c in obs["items"])
        entries.append(f'{{a="{a}",slot={world.slot},fuel={world.fuel},floor="{obs["floor"]}",'
                       f'blocks={{{blocks}}},items={{{items}}},counts={{{counts}}}}}')
        assert world.step(a)
    return "local observations={" + ",\n".join(entries) + "}\n" + PRELUDE, predictions


def main():
    command = [str(ROOT / "deps/jdk/bin/java"), "-XX:ActiveProcessorCount=1", "-XX:TieredStopAtLevel=1",
               "-cp", str(ROOT / "upstream/wasmcraft/vendor/Cobalt-0.7.3.jar"), "CobaltRunner.java"]
    program, expected = replay_script()
    result = subprocess.run(command, cwd=HERE, input=program, text=True, stdout=subprocess.PIPE, check=True)
    observed = [line.split() for line in result.stdout.splitlines() if line and line[0].isdigit()]
    assert len(observed) == 2 * len(expected)
    err = []
    for (_, name, confidence), (a, p) in zip(observed, expected * 2):
        assert name == a
        err.append(abs(p - float(confidence)))
    assert max(err) < 0.00001
    print(f"Standalone Cobalt, scanner and placement map. {len(err)} decisions matched. "
          f"Max probability error {max(err):.8g}.")


if __name__ == "__main__":
    main()
