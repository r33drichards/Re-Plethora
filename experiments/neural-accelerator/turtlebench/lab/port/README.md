# TurtleLab on a CC:Tweaked disk

The independently running turtle used **4,097,715 bytes** of 7,000,000 on its custom floppy, up 163,817 from V8. It had 2,902,285 bytes left. This is file storage. Loading weights into Lua tables uses additional RAM. The ZIP size and the Python checkpoint size do not describe disk usage.

| Contents in the fuel trial | Bytes |
|---|---:|
| TACT model, tokenizer, gains and license | 2,494,492 |
| Controller and reader arrays | 1,554,131 |
| Lua, layout and sample instruction | 48,197 |
| Payload across 15 files | 4,096,820 |
| Filesystem overhead | 895 |

The [manifest](evidence/fuel/payload.json) covers every file. The sample [startup](../../v8/port/startup.lua) is on the internal disk. It is specific to the disposable north-facing mining fixtures. It guards digging, movement and allowed calls. Its V8 log label is inherited from the harness. [Disk hashes](evidence/fuel/disk_after.json) identify the experimental controller.

## Loading the inference module

Extract `TurtleLab-floppy.zip` into the root of a custom 7 MB disk. The ZIP does not auto-run. The setup uses Minecraft Java 1.21.1, CC:Tweaked, a drive, a diamond pickaxe and the [mobile sensor and neural accelerator upgrade](../../speed/README.md). The block and entity sensors are on the turtle. The drive is needed at load time.

```lua
local A = dofile("/disk/policy.lua")
local model = A.load("/disk", assert(peripheral.find("neural_accelerator")))
model:bind(goal)
-- Repeat with a fresh observation after each command, until stop.
local action, confidence, scores, job = model:predict(observation)
```

Supply a goal string, a fresh sensor observation including pose and previous command, and an action loop appropriate to your own world. Bind a new instruction before starting the next task. The model chooses one primitive at a time. The attached accelerator performs numerical operations. The CC:Tweaked program handles the job choice, controller and API calls. The tested mining fixture does not authorize arbitrary autonomous edits.

## What actually ran

| Autonomous trial | Outcome | From startup | Decisions |
|---|---|---:|---:|
| [Fuel chest](evidence/fuel/onboard.jsonl) | Backed up to the coal chest, refueled and finished with 12 raw iron and 61 fuel | 55.870 s | 47 |
| [Two gold blocks](evidence/pair2/onboard.jsonl) | `digUp`, then stop | 11.221 s | 2 |
| [Three gold blocks](evidence/pair3/onboard.jsonl) | `dig`, then stop | 9.322 s | 2 |

All three GameTests passed. The same gold-count instruction required the opposite action once the material changed. The fuel run made 43 decisions away from the drive. It spent 24.834 seconds sensing, 5.510 in prediction and 13.661 on commands. Startup through binding took 10.961 seconds. Concurrent Harbor servers contended for the machine, so these times cannot establish a speed improvement. See the [audit](evidence/summary.json), [fuel sensor frames](evidence/fuel/sensors.jsonl) and [world state](evidence/fuel/after.json).

Python replay agreed on all 51 argmax choices. Scores differed by up to 0.05989 on the general route. A [separate Cobalt comparison](parity.json) supplied identical pooled Python TACT vectors to both implementations, matching 677/677 choices with maximum logit error below 0.000019. That check isolates downstream calculations. Only the three GameTests above use the onboard encoder and controller end to end.

## Verify or repeat

From the project root, prepare the [onboard dependencies](../../onboard/README.md) and [Cobalt runner](../../v8/port/README.md#reproduction) first.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m turtlebench.lab.port.export --zip deps/TurtleLab-floppy.zip
python -B -m turtlebench.lab.port.check --check
python -B -m turtlebench.lab.port.audit
```

Fresh GameTests require the disposable Minecraft server cache and EULA acceptance. Each launch creates a new world. Use fresh names and an unused audit directory.

```sh
bash turtlebench/lab/port/launch.sh fuel-new fuel
bash turtlebench/lab/port/launch.sh two-new pair2
bash turtlebench/lab/port/launch.sh three-new pair3
python -B -m turtlebench.lab.port.audit --collect fuel-new two-new three-new --folder deps/lab-onboard-repeat
```
