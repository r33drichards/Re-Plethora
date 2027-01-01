# Real turtle replay and interactive control

This server-side Fabric GameTest uses Minecraft Java 1.21.1, Fabric Loader 0.18.0, CC:Tweaked 1.123.0 and the project's primary scanner mod. The client and server exchange local files under `deps/bench-live`. Each fixture starts a fresh advanced turtle equipped with a diamond pickaxe and scanner. A resident Lua script accepts individual named primitives and integer arguments. All task decisions are external to that script.

## Run

Run these commands at the project root. The launcher uses Java 21, the included `bench.jar` and `jars/primary/neural-accelerator.jar`. Fetch the pinned runtime dependencies with `bash test/world/fetch.sh`. Set `TB_REBUILD=1` to rebuild the observer with this workspace’s Loom and Tiny Remapper caches. Use a disposable directory for the runtime. No live world should be attached.

```sh
bash turtlebench/live/launch.sh
```

In a second terminal, run the scripted controls, replay JSON episodes or run the Python API. Only one episode should use the server at once. Stop it after the last client finishes.

```sh
python3 turtlebench/live/smoke.py
python3 turtlebench/live/client.py episodes.json output.jsonl
python3 turtlebench/live/client.py --stop
```

`episodes.json` is an array of fixtures. Each fixture can supply `commands` as strings or arrays, such as `["dig","forward",["select",2],"suckDown",["refuel",1]]`. Each command runs once in order even when a previous action failed. End a policy rollout by ending the list. The interactive API performs one command at a time.

```python
from turtlebench.live import client

result = client.reset({
    "id": "ore",
    "blocks": [[0, 0, 1, "iron_ore"], [0, -1, -8, "chest"]],
    "fuelChest": [0, -1, -8, "coal", 1],
    "facing": "south",
    "fuel": 10,
    "items": [],
    "drops": [],
})
result = client.step("dig", session=result["session"])
print(result["steps"][0]["ok"], result["after"]["inventory"])
```

## Coordinate and observation conventions

* Fixtures use integer coordinates relative to the starting turtle. East is positive X, up is positive Y and south is positive Z. Blocks take `[x,y,z,id]`, loose items take `[x,y,z,id,count]`, and inventory takes `[slot,id,count]` with one-based slots. X and Z may range from −14 to 14, Y from −1 to 6. Describe support blocks before plants. States such as `wheat[age=7]` are supported. Random ticks and mob spawning are disabled for repeatability. The clock is held at noon.
* `before` and `after` are Java snapshots in the same start-relative coordinates. The unchanged grass floor at Y = −1 is omitted. A cleared gap there is recorded as `minecraft:air`. Above the floor, omitted cells are empty except for the turtle at `pos`. Each block's `state` string includes its properties, such as crop age. Chests include their own inventory. Entity positions are fractional.
* `initial` and each entry in `steps` include the two CC sensor responses. Those coordinates are relative to the turtle at the time of the scan. The sensor omits air, dirt, grass and bedrock, reports block IDs without properties, and floors item entity coordinates. It covers a radius of 24 on each axis. Use the separate Java snapshot when a decision depends on crop age or terrain.
* `elapsed_ms` measures the server request through receipt of the turtle's reply. Batch requests include fixture setup and boot. Step records include command start/end Unix milliseconds and the duration of the direct turtle call. A scan and a sense follow every command, outside that call duration. Timing intervals include game scheduling and server load.

## Recorded controls

All ten checks in `smoke.jsonl` passed. They include eight separate fixtures and two incremental actions in the same session. `smoke.json` contains the mature crop example extracted from that run. These are scripted checks of the fixture, command dispatch and observed outcomes. They do not measure a model.

## Optional separate fuel control

Run `python3 turtlebench/live/fuel_smoke.py` with the server idle to create `fuel-smoke.json`. This long scripted control was deferred so the interactive model could use the server. No result from the optional control is included. Its fixture has a chest eight blocks behind, ten starting fuel, eleven iron ore blocks ahead and bedrock at the end. The script submits 44 commands to check whether a turtle at zero fuel can select a slot, extract coal, refuel and finish mining.
