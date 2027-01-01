# V8 on a 7 MB CC:Tweaked disk

The [onboard test](evidence/summary.json) measured **3,933,898 bytes charged** and **3,066,102 bytes free** on a 7,000,000-byte custom floppy. The current payload fits with the full TACT distribution, including unused decoder tensors. A 7 MB model file by itself would leave no room for the rest of the disk.

| Item | Bytes |
|---|---:|
| TACT model directory, tokenizer, gains and license | 2,494,492 |
| V6 and V8 controller arrays, mean and packed support | 1,400,139 |
| TACT and policy Lua, layout and example goal | 38,372 |
| File payload | 3,933,003 |
| Additional filesystem charges | 895 |
| Reported free space | 3,066,102 |

The [manifest](evidence/payload.json) records all 14 files. The startup program lives on the turtle’s internal disk. The disk budget measures file storage. Lua expands weights into tables in memory and the accelerator keeps its own buffers. Peak RAM was not measured.

## Load the policy

Extract the contents of the V8 floppy ZIP at the root of a custom disk, such that `/disk/policy.lua` exists. It contains model data, inference code and a sample `goal.txt`. It does not auto-run. The tested setup used Minecraft Java 1.21.1, CC:Tweaked, a turtle with a diamond pickaxe and the mobile neural accelerator with the tree sensor. The model loads into memory before the turtle leaves the drive.

```lua
local A = dofile("/disk/policy.lua")
local model = A.load("/disk", assert(peripheral.find("neural_accelerator")))
model:bind(goal)
-- Call once on each fresh observation until the model chooses stop.
local action, confidence, scores, job = model:predict(observation)
```

Bind again when changing instructions. The [sample startup](startup.lua) shows how to supply the goal and track position, facing, previous action and sensor readings. It assumes a specific disposable north-facing mining fixture. Its guard blocks unsupported calls, non-ore digging and out-of-bounds movement. It is a test harness and should only run in that fixture. Supply a suitable action loop and permissions when integrating the inference module into another world. Disk and policy code are separate from the [mobile upgrade](../../speed/README.md).

## What ran on the turtle

The three additional GameTests below used autonomous inference inside CC:Tweaked with no host action selection. They are separate from the five Harbor benchmarks. The V8 files, including the V6 fallback, were identical except for the text of the requested goal.

* **Return for coal.** Starting with 11 fuel and a chest eight blocks behind it, the turtle dug the first ore, backed up nine squares, drew one coal and refueled. It finished the twelve-block seam with 12 raw iron and 61 fuel. It chose the general route. Of 47 decisions including stop, 43 occurred without access to the drive. Elapsed time was 23.728 seconds, including 1.150 seconds to bind the goal, 6.479 seconds sensing, 0.791 seconds scoring and 14.780 seconds executing commands. See the [trace](evidence/onboard.jsonl), [server sensors](evidence/sensors.jsonl) and [world state](evidence/after.json).
* **Change one material.** The [pair](paired/summary.json) used a familiar training form. The turtle had to mine the ore ahead if there were more than two gold blocks, otherwise mine the ore above. With three gold blocks it chose the front job, dug forward and stopped. With two it selected the correct upward job, turned right and tried a horizontal dig. The mining guard blocked it. The [failure](paired/2/onboard.jsonl) and [success](paired/3/onboard.jsonl) are both retained. Python replay of the four observations agreed with all actions and had a maximum logit error below 0.000003. These two illustrative tests do not constitute another holdout.

In a separate [offline comparison](parity.json), Cobalt and PyTorch agreed on **465/465** actions using identical pooled TACT vectors, including all 170 decisions routed to the new controller in the five live suites. The other frames came from 24 archived trajectories and 24 synthetic development tasks. The largest score difference was 0.0000222. This checks the controller code. The onboard runs above also exercised the in-game encoder.

## Reproduction

Start at the neural-accelerator project root with the [benchmark environment](../../README.md#regenerate-models-and-tasks). Cobalt replay additionally uses the pinned wasmcraft JAR and runner from the [V4 port](../../unified_port/README.md).

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m turtlebench.v8.port.export --check --zip deps/TurtleBench-V8-floppy.zip
python -B -m turtlebench.v8.port.audit
python -B -m turtlebench.v8.port.pair_audit
python -B -m turtlebench.v8.port.check --check
```

To run fresh GameTests, use the disposable-server prerequisites and cache from [the original onboard trial](../../onboard/README.md). These commands use new worlds, a 7,000,000-byte item capacity and a 1,000,000-byte internal quota. Use a new name for each launch. A failed GameTest exits nonzero. The two-gold case below is expected to fail with these weights. Run the second case and audit both.

```sh
bash turtlebench/v8/port/launch.sh fuel-repeat
bash turtlebench/v8/port/launch.sh two-repeat pair2
bash turtlebench/v8/port/launch.sh three-repeat pair3
python -B -m turtlebench.v8.port.pair_audit --collect two-repeat three-repeat --folder deps/pair-audit
```
