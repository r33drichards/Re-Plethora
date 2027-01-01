# V10 on a CC:Tweaked turtle

The full floppy takes **4,331,068 of 7,000,000 bytes**. That leaves **2,668,932 bytes** free. V10 adds 187,363 bytes to V9. The complete stack exceeds the tested turtle's 1,000,000-byte internal drive.

| Fuel trial disk contents | Bytes |
|---|---:|
| TACT weights, tokenizer, gains and license | 2,494,492 |
| Controller and reader arrays | 1,772,515 |
| Lua, layout and sample instruction | 63,166 |
| File payload | 4,330,173 |
| Additional filesystem charges | 895 |

The [payload manifest](evidence/fuel/payload.json) and [post-run hashes](evidence/fuel/disk_after.json) cover the 15 disk files. These are installed sizes. Loading weights into Lua tables and accelerator buffers uses additional memory. The internal startup script retains the constant V8 label of the original harness. The hashes identify V10.

## Five autonomous Minecraft runs

[All five GameTests](evidence/summary.json) passed in separate worlds. The encoder, reader, motor and command loop ran on the turtle with its attached accelerator. These smoke tests are excluded from the Harbor scores. The times below are measured from turtle startup while other Minecraft servers shared the machine.

| Fixture | Path | Observed result | Decisions | Elapsed |
|---|---|---|---:|---:|
| [Fuel chest](evidence/fuel/onboard.jsonl) | General | Refueled after starting to mine, resumed and finished with 12 raw iron and 61 fuel | 47 | 28.372 s |
| [Two gold blocks](evidence/pair2/onboard.jsonl) | V9 slots | `2 > 2` was false. Ran `digUp` and stopped | 2 | 6.237 s |
| [Three gold blocks](evidence/pair3/onboard.jsonl) | V9 slots | `3 > 2` was true. Ran `dig` and stopped | 2 | 8.544 s |
| [Stone at center](evidence/spatial2/onboard.jsonl) | V10 spatial | `0 > 0` was false. Ran `digUp` and stopped | 2 | 7.306 s |
| [Gold at center](evidence/spatial3/onboard.jsonl) | V10 spatial | `1 > 0` was true. Ran `dig` and stopped | 2 | 6.114 s |

The last two runs use one [instruction pinned before selection](spatial-goal.txt) asking about the middle column of the closest row. In both, the turtle computed `gold_block.near.center` from its opening scan and gave the same slot scores. Replacing the center stone with gold changed the count and branch. The plot has only one row and the overall gold count also changes. The trace demonstrates execution of the compound filter. These two outcomes alone cannot establish generalization across multiple rows.

In the fuel run the turtle made 43 decisions away from the disk. Startup through binding took 4.239 seconds, [sensing](evidence/fuel/sensors.jsonl) took 7.959, prediction took 2.226 and commands took 13.735. Replaying the recorded observations in Python matched all 55 actions across the five runs. With each runtime using its own encoder, the largest action logit difference was 0.05989 on the general path.

## Cobalt parity

[Offline Cobalt](parity.json) and the frozen PyTorch policy agreed on all **841 primitive actions** with identical observations and Python-pooled TACT vectors. The 222 spatial decisions included 112 arithmetic expressions and 2 compound region filters. The remaining 619 used the frozen stack. Every comparison, signed term, raw count, computed value, slot assignment, branch and chosen job agreed. Maximum absolute differences were below 0.000023 for action logits and 0.0000011 for slot logits.

The [checker](check.py) covers 24 archived trajectories, 48 V8 Minecraft trajectories, 24 V8 development trajectories, 32 V10 development trajectories, four smoke test openings and all 256 Spatial openings reconstructed from the frozen fixtures. V10 used its new reader on 180 of those 256 openings. The two compound expressions both came from the predeclared smoke pair. This measures inference agreement and route coverage. Minecraft completions are scored separately.

A [compiler test](test_compiler.py) checks 106 additional synthetic inputs without loading any model or benchmark. It covers six comparisons, all row and column combinations, rotations, arithmetic signs, quantity sharing, threshold placement and malformed expressions.

## Installation

Extract `TurtleBench-V10-floppy.zip` into the root of a 7,000,000-byte custom disk. The disk contains the inference module, model files and example `goal.txt`. Nothing auto-runs. The tested installation uses a Minecraft Java 1.21.1 turtle with a diamond pickaxe, the [mobile sensor and numerical accelerator](../../speed/README.md) and an adjacent drive at startup.

```lua
local policy = dofile("/disk/policy.lua")
local model = policy.load("/disk", assert(peripheral.find("neural_accelerator")))
model:bind(goal)
-- Inside a guarded loop with a fresh reading for every command
local action, confidence, logits, commit = model:predict(observation)
```

Use a new `bind` for each instruction. The [sample startup](../../v8/port/startup.lua) tracks pose, heading and last action, reads fuel and inventory, and requests blocks, dropped items and floor from the turtle's sensor. Its bounds and mining guard apply specifically to disposable north-facing plots. Weights load while docked. The model can continue after the turtle leaves the drive.

The [reader](spatial.lua) tags the words, resolves spatial filters and signed quantities, and uses V9's frozen network to assign a job to each truth value. On a compiled request it evaluates the expression once using the opening observation. The motor selects primitive commands from the committed job and fresh readings. A failed parse falls back to V9. The host supplies no actions.

For the spatial path, `commit.operands` lists the keys and signs, `commit.counts` holds their raw values and `commit.values` holds both totals. `commit.relation` is the comparison. `commit.branch` is 0 for true and 1 for false. The two job IDs and their slot scores are logged alongside the chosen job.

## Reproduce

Start from the neural-accelerator project directory with the [onboard dependencies](../../onboard/README.md) and [Cobalt runner](../../v8/port/README.md#reproduction).

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest turtlebench.v10.port.test_compiler
python -B -m turtlebench.v10.port.export --check --zip deps/TurtleBench-V10-floppy.zip
python -B -m turtlebench.v10.port.check --check
python -B -m turtlebench.v10.port.audit
```

To repeat the live tests, use the disposable Minecraft cache with the EULA accepted. The launcher hardlinks immutable JARs and creates separate worlds and computer files. Give each run a fresh name. Archive all five outcomes, including valid failures.

```sh
bash turtlebench/v10/port/launch.sh fuel-repeat fuel
bash turtlebench/v10/port/launch.sh two-repeat pair2
bash turtlebench/v10/port/launch.sh three-repeat pair3
bash turtlebench/v10/port/launch.sh center-two-repeat spatial2
bash turtlebench/v10/port/launch.sh center-three-repeat spatial3
python -B -m turtlebench.v10.port.audit --collect fuel-repeat two-repeat three-repeat center-two-repeat center-three-repeat --folder deps/v10-onboard-repeat
```
