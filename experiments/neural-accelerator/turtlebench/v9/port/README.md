# V9 on a CC:Tweaked turtle

The CC:Tweaked drive reported **4,143,705 bytes used and 2,856,295 free** on the 7,000,000-byte custom disk. This exceeds the tested turtle's 1,000,000-byte internal drive. The [fuel disk manifest](evidence/fuel/payload.json) covers 15 files.

| Fuel fixture contents | Bytes |
|---|---:|
| TACT model, tokenizer, gains and license | 2,494,492 |
| Controller, reader and slot arrays | 1,596,987 |
| Lua, layout and sample goal | 51,331 |
| Raw file payload | 4,142,810 |
| Additional filesystem charges | 895 |

These are installed sizes. Loading the weights into tables and accelerator buffers takes additional memory. The [startup script](../../v8/port/startup.lua) lives on the internal drive. Its constant V8 log label comes from the reused harness. The [disk hashes](evidence/fuel/disk_after.json) identify the V9 implementation.

## Autonomous Minecraft checks

All three [GameTests](evidence/summary.json) passed. Each ran on a separate Minecraft server with the encoder, controller and turtle API loop onboard. The fixtures reuse earlier smoke tests and are excluded from Harbor totals.

| Trial | Outcome | Decisions | From startup |
|---|---|---:|---:|
| [Fuel chest](evidence/fuel/onboard.jsonl) | Began mining, backed up for coal, refueled and resumed. Finished with 12 raw iron and 61 fuel. | 47 | 31.244 s |
| [Two gold blocks](evidence/pair2/onboard.jsonl) | `2 > 2` was false. Executed `digUp`, then stopped. | 2 | 5.324 s |
| [Three gold blocks](evidence/pair3/onboard.jsonl) | `3 > 2` was true. Executed `dig`, then stopped. | 2 | 4.102 s |

The gold tests use the same instruction and one material substitution. Slot scores were identical. The branch changed with the count. On the fuel run, 43 decisions happened away from the drive. Startup through binding took 6.202 seconds, [sensing](evidence/fuel/sensors.jsonl) took 8.721, prediction took 2.199 and commands took 13.904. Other Minecraft servers shared the machine, so timings are illustrative.

Replaying the recorded readings in Python agreed with the turtle on 51 of 51 actions. Feeding each runtime its own encoder output yielded a maximum logit difference of 0.05989 on the general route. Both conditional runs had maximum slot logit error below 0.000001.

## Offline Cobalt check

Using the same Python-pooled TACT vectors and observations in both runtimes, [Cobalt and PyTorch](parity.json) agreed on **1,065 of 1,065** primitive actions. All routes, jobs, branches, both slot assignments and predicate arguments agreed. Of those decisions, 434 used the slot path. The maximum absolute differences were 0.0000222 for action logits and 0.00000104 for slot logits, rounded up.

The [checker](check.py) covers 24 archived trajectories, 48 V8 Minecraft trajectories, 24 V8 development cases, 96 V9 development cases covering 24 four-episode groups, and all 256 opening observations reconstructed from the frozen Order fixtures. The last group checks one prediction each. These are parity comparisons. Only the three GameTests above used the in-game encoder and controller end to end.

## Install and run

Unpack `TurtleBench-V9-floppy.zip` at the root of a custom 7,000,000-byte disk. The disk carries the models, inference code and an example instruction. It does not auto-run. The tested setup uses a Minecraft Java 1.21.1 turtle, a diamond pickaxe, the [combined sensor and accelerator upgrade](../../speed/README.md) and a disk drive at startup.

```lua
local policy = dofile("/disk/policy.lua")
local model = policy.load("/disk", assert(peripheral.find("neural_accelerator")))
model:bind(goal)
-- Inside a guarded action loop, with a new observation after each call
local action, confidence, scores, commit = model:predict(observation)
```

Bind once per instruction. The encoder and weights load while docked. The turtle can keep running away from the drive. Each prediction consumes a new [observation](../../v8/port/startup.lua) with the tracked pose, heading, fuel, selected slot, inventory, previous action, block and entity readings, floor and visible fuel chest. The mining example uses a north-facing origin, limits movement and rejects unsafe digs. Its allowed actions are specific to the disposable fixtures.

The [Lua reader](program.lua) predicts token roles. When those roles compile, a shared network scores which action belongs to each outcome. The two action slots are fixed from the text before the opening readings determine the branch. A failed parse delegates to V8. The motor receives the committed job and updated observations. The host never supplies the next action. For a compiled instruction, `commit` includes both zero-based job IDs, slot scores, evaluated integers, selected branch and job. Branch 0 denotes true and 1 denotes false on the slots path.

## Reproduce

Start in the neural-accelerator directory with the [onboard prerequisites](../../onboard/README.md) and [Cobalt runner](../../v8/port/README.md#reproduction).

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m turtlebench.v9.port.export --check --zip deps/TurtleBench-V9-floppy.zip
python -B -m turtlebench.v9.port.check --check
python -B -m turtlebench.v9.port.audit
```

For new GameTests use a disposable server cache with the Minecraft EULA accepted. Each invocation uses a fresh name and world. Archive all three runs together, including valid failures.

```sh
bash turtlebench/v9/port/launch.sh fuel-repeat fuel
bash turtlebench/v9/port/launch.sh two-repeat pair2
bash turtlebench/v9/port/launch.sh three-repeat pair3
python -B -m turtlebench.v9.port.audit --collect fuel-repeat two-repeat three-repeat --folder deps/v9-onboard-repeat
```
