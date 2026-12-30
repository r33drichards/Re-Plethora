# One V4 head for CC:Tweaked

The [Lua policy](adapter.lua) and [413,336-byte weights](adapter.f32) use the same [V4 checkpoint](../models/unified.npz) for every instruction. A frozen TACT encoder supplies 512 pooled instruction values at the dock. On every call, the head also receives 146 sensor and previous-action features, 18 odometry features, 6 inventory features and 27 features from the nine nearby cells one level down. The head maps 709 inputs through two ReLU layers of 128 and 80 units to 20 primitive scores. It always selects the highest score. There is no task ID or controller selector.

Copy `adapter.lua`, `adapter.f32`, [tact.lua](../../floppy/tact.lua) and [model/](../../floppy/model/) to the root of the same disk. The fuel test includes the [instruction](tasks/return-for-coal/instruction.md) as `goal.txt`. Those nine files use 2,922,481 bytes on an 8 MiB floppy. [startup.lua](startup.lua) lives on the turtle's internal drive. The turtle needs the mobile numerical accelerator and scanner in the right slot, a diamond pickaxe on the left and a disk drive beside it at startup.

```lua
local A = dofile("/disk/adapter.lua")
local policy = A.load("/disk", assert(peripheral.find("neural_accelerator")))
policy:bind(goal)
-- Call once per fresh observation, including after each successful command.
local action, probability, scores = policy:predict(observation)
```

Use the observation shape in [startup.lua](startup.lua). Positions are relative to the initial cell and scans use relative offsets in Minecraft world axes. Items are triples of slot, name and count. The policy accepts names with or without the Minecraft namespace. Keep the policy in memory after leaving the drive. The sample startup guard covers the mining fixture only. It can reject a command and end the episode, and never substitutes a different command.

## Parity and independent verification

[The Cobalt comparison](parity.json) uses archived inputs from 24 real Minecraft trajectories. It checks the Lua implementation against Python V4 using the same instruction vectors. All **209 decisions and 41,173 feature bits** matched, with a maximum absolute score error below 0.000033. This includes all 31 decisions on a recorded beacon-building trajectory and 47 on the fuel-return trajectory. Replaying these input frames measures numerical agreement. It does not establish success on a fresh task.

## Real Minecraft under Harbor

The live test uses a 12-block iron tunnel, 11 starting fuel and one coal eight blocks behind the turtle.

> Mine the ore straight ahead to bedrock. Stop in the last cleared block. There is a fuel chest behind you.

The GameTest reuses the fixtures and guards from the [speed trial](../speed/README.md). Inference runs on the turtle, including the encoder at startup. The host prepares the fixture and submits records to Harbor after GameTest completion. The expected frame signatures and reference scores stay off the turtle. The Docker verifier has 16 checks covering the actual disk, prompt tokens, ordered block and entity readings, feature vectors, actions, physical state transitions and final world. This comparison requires the same trajectory as the archived reference. A different successful route would need a different verifier.

### Gameplay and timing

In both worlds the turtle mined one block, moved into the gap, backed up nine blocks to the chest, took one coal with 1 fuel left and refueled to 81. It returned to the seam and mined the other 11 ore, stopping at bedrock with 12 raw iron and 61 fuel. Each run included 46 successful calls and a final stop decision, with 43 of the 47 decisions made away from the drive.

| Recorded trial | Start to stop | Encoder bind | Observation | Head inference | CC commands |
|---|---:|---:|---:|---:|---:|
| [Original reference](results/tb-onboard-v4/return-for-coal__xFK3RBS/agent/run.json) | 78.932 s | 6.563 s | 46.911 s | 3.045 s | 18.116 s |
| [Game encoder reference](results/tb-onboard-v4-native/return-for-coal__qrb9ZgF/agent/run.json) | 138.837 s | 10.902 s | 91.077 s | 2.987 s | 28.433 s |

The total starts when the turtle begins running Lua. It includes loading files, logging and overhead, and excludes JVM startup and shutdown. Observation includes time waiting for CC and the Minecraft server. Both trials shared a host with concurrent benchmark servers. One observation took 41.754 s in the second run. Treat these as measurements under load.

### Numerical reference

The [first live trial](results/tb-onboard-v4/return-for-coal__xFK3RBS/verifier/checks.json) earned **Harbor reward 0**. Minecraft passed and 15 of 16 Harbor checks passed in 78.932 seconds of turtle time. It chose the same 47 commands including stop as [PyTorch](cpu-pin.json), picked up all 12 raw iron and finished with 61 fuel. The maximum absolute score difference across 940 scores was 0.0682012, above the 0.01 tolerance. The head comparison above used identical instruction vectors. This first end-to-end comparison also changed the encoding implementation between PyTorch and the game.

For a new run we computed a [second reference](tasks/return-for-coal/tests/expected.json) before launching the server. [Standalone Cobalt](native.lua) and the [same accelerator arithmetic](NativeScores.java) supply the pooled instruction vector. A [separate PyTorch pass](native.py) over the frozen V4 checkpoint and archived sensor frames computes expected scores. These [reference calculations](native-reference.json) still agree with the original reference on all 47 fuel and 31 beacon decisions. The verifier source, 0.01 bound, archived frame signatures, world, weights and controller stay unchanged. [audit.py](audit.py) reconstructs both Harbor task digests, checks the disk against source files and verifies the original rewards.

The [second live trial](results/tb-onboard-v4-native/return-for-coal__qrb9ZgF/verifier/checks.json) earned **Harbor reward 1**. All 16 checks passed. The maximum absolute error across 940 scores was 0.00004015. This establishes agreement for the onboard fuel trajectory with the same encoder implementation and an independent PyTorch head. The first reward remains zero.

## Reproduce

Run from the repository root with Java 21, the pinned [benchmark dependencies](../README.md), the local frozen TACT sources, Cobalt, Docker and the Fabric server dependencies. A new job needs an unused name.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TACT_THREADS=1 deps/harbor/bin/python -B -m turtlebench.unified_port.check
bash turtlebench/unified_port/run.sh another-v4-run
```

The first command exports V4 and regenerates the numerical comparison and both reference files. The archived Harbor task hashes cover the exact reference bytes. Run the offline audits before regenerating if floating-point behavior may differ on your CPU. The second launches one Harbor job backed by one temporary GameTest world and checks the result. The disposable server stays under `.runtime/`. To audit the existing records using Python alone, run the following from the same directory.

```sh
python3 -B -m turtlebench.unified_port.audit tb-onboard-v4
python3 -B -m turtlebench.unified_port.audit tb-onboard-v4-native
```
