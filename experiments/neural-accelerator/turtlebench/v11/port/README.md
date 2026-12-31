# Onboard comparison in Minecraft

The [V11 tests](evidence/summary.json) and the [V14 tests](challenger-evidence/summary.json) used Minecraft Java 1.21.1, a CC:Tweaked turtle with a diamond pickaxe, a [mobile sensor and accelerator](../../speed/README.md), and an adjacent custom 7 MB disk at startup. The turtle loaded the encoder, tagger, slot head and movement policy locally. The host prepared the scene and checked its final state. These seven autonomous trials are separate from the [nine Harbor suites](../README.md).

## Results

| Policy | Trial | Path | Selected job | Commands | Elapsed | Outcome |
|---|---|---|---|---:|---:|---|
| V11 | [Fuel return](evidence/fuel/onboard.jsonl) | general | General | 46 | 42.738 s | Pass |
| V11 | [Two gold](evidence/pair2/onboard.jsonl) | slots | dig above | 1 | 19.103 s | Pass |
| V11 | [Three gold](evidence/pair3/onboard.jsonl) | slots | dig front | 1 | 31.991 s | Pass |
| V11 | [Center stone](evidence/spatial2/onboard.jsonl) | bound | dig above | 1 | 21.416 s | Pass |
| V11 | [Center gold](evidence/spatial3/onboard.jsonl) | bound | dig front | 1 | 13.950 s | Pass |
| V14 | [Center stone](challenger-evidence/spatial2/onboard.jsonl) | bound | dig above | 1 | 17.150 s | Pass |
| V14 | [Center gold](challenger-evidence/spatial3/onboard.jsonl) | bound | dig front | 1 | 19.296 s | Pass |

Each test started in its own disposable world. Times start at turtle startup and include loading, inference, sensing and movement. Other Minecraft worlds shared the host. Small differences in elapsed time here cannot establish a model speed advantage.

On the fuel trial V11 mined one ore, backed up to the chest, refueled, then resumed mining. It finished with 12 raw iron and 61 fuel. Of the 42.738 seconds, startup through binding took 8.196, sensing 14.826, inference 6.778 and commands 12.514. The remaining 0.424 seconds cover other work. The drive was out of reach for 43 of 47 decisions.

Python replay of recorded observations matched 55/55 V11 and 4/4 V14 action choices, including the final stops. The in-game and Python TACT encoders produced slightly different scores on the fuel task. Its peak action logit difference was 0.05989. Every other trial stayed below 0.000005.

[Both spatial tests](spatial-goal.txt) ask the same question in each scene. With two gold blocks, the middle column contains stone and the right half contains no gold. With three, the center becomes gold while the right half stays empty of gold. The correct decisions are `0 > 0` → false → `digUp` and `1 > 0` → true → `dig`. The instruction puts the false clause first and its cue after the verb. The display has only one row, and its material totals also differ. The logs show the operands the turtle actually used. The larger paired tests isolate position with totals held constant.

The startup script still emits the original V8 head label. The [V11](evidence/fuel/disk_after.json) and [V14](challenger-evidence/spatial2/disk_after.json) payload manifests identify the installed weights. Each after-run manifest matched every installed file. The two downloadable ZIPs carry a sample fuel instruction in `goal.txt`. The V14 live trials used the spatial instruction in place of that sample. Only V11 ran the fuel task onboard.

## Installed size

| Disk component | V11 | V14 |
|---|---:|---:|
| TACT weights, tokenizer, gains and license | 2,494,492 | 2,494,492 |
| Controller weights | 1,967,251 | 1,975,699 |
| Lua files, layout and sample instruction | 71,464 | 72,252 |
| File bytes | 4,533,207 | 4,542,443 |
| Additional filesystem charges | 895 | 789 |
| Installed bytes | 4,534,102 | 4,543,232 |
| Free bytes | 2,465,898 | 2,456,768 |

The table uses the fuel manifest for V11 and the spatial manifest for V14. The V14 ZIP’s sample instruction is 106 bytes shorter. Both instructions are under the 500-byte minimum, so installed charges stay identical. The controller file includes frozen fallback weights. The tested turtle's internal disk holds 1,000,000 bytes. These sizes are filesystem charges for a custom 7,000,000-byte floppy, including minimum per-file costs and directory overhead. Runtime memory and compressed ZIP size are separate.

## Install and inspect

Extract one floppy ZIP into the root of the custom disk. The archive does not start itself. The [sample startup](../../v8/port/startup.lua) shows a guarded loop on a disposable north-facing plot. Its movement limits and mining guard are specific to that fixture.

```lua
local policy = dofile("/disk/policy.lua")
local model = policy.load("/disk", assert(peripheral.find("neural_accelerator")))
model:bind(goal)
-- Call again with a fresh observation for each action
local action, confidence, logits, commit = model:predict(observation)
```

Use a fresh `bind` per goal. The model reads its files once while docked. The [Lua reader](binding.lua) uses the [same scoping rules](../binding.py) as the Python policy. A command like “move right” consumes a direction, while “gold on the right” restricts a quantity. For a `bound` decision, inspect `commit.operands`, `counts`, `values`, `relation`, `true_job`, `false_job` and `slot_logits`. The slot head binds both actions before the opening scan resolves the comparison. Branch 0 means true and branch 1 means false. Failed compilation falls back to the unchanged V10 stack.

## Runtime agreement

| Policy | Actions agreed | New path | Max action logit difference | Max slot logit difference |
|---|---:|---:|---:|---:|
| [V11](parity.json) | 160 / 160 | 62 | 9.139e-6 | 7.663e-7 |
| [V14](challenger-parity.json) | 160 / 160 | 86 | 9.139e-6 | 1.050e-6 |

The [Cobalt check](check.py) uses identical observations and pooled Python TACT vectors for both runtimes. It compares every action, route, branch, selected job and both slots, along with the comparisons and signed terms on the spatial paths. After the freeze, it samples the first complete layout pair from each group on Grammar, Spatial and Order. This covers 32 of 256 openings per suite, including both assignments, both wording orders and both readings on each pair. It also checks four earlier development quartets, the four paired fixture openings and 12 historical openings. In this offline harness only, repeated matrix-vector products in a reader layer are reused when all input doubles are bit-identical. Each layer’s first cache hit is compared with a fresh calculation. The disk code runs without this test accelerator. These checks measure implementation agreement. They do not measure success. The live tests also run the encoder on the turtle. [Standalone compiler checks](test_compiler.py) exercise 96 synthetic programs with conflicting direction labels and 14 additional fragments.

## Reproduce

Start in the neural-accelerator directory with [onboard dependencies](../../onboard/README.md) and the [Cobalt runner](../../v8/port/README.md#reproduction).

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest turtlebench.v11.port.test_compiler
python -B -m turtlebench.v11.port.export --check --zip deps/TurtleBench-V11-floppy.zip
python -B -m turtlebench.v11.port.export --challenger --check --zip deps/TurtleBench-V14-floppy.zip
python -B -m turtlebench.v11.port.check --check
python -B -m turtlebench.v11.port.check --challenger --check
python -B -m turtlebench.v11.port.audit
python -B -m turtlebench.v11.port.audit --challenger
```

For new live trials, use the cached installation with accepted Minecraft terms. The launcher links the immutable JARs and creates fresh game files. Supply a new run name each time. Keep valid failures alongside passes.

```sh
for case in fuel pair2 pair3 spatial2 spatial3; do
  bash turtlebench/v11/port/launch.sh "repeat-$case" "$case"
done
python -B -m turtlebench.v11.port.audit --folder deps/v11-repeat \
  --collect repeat-fuel repeat-pair2 repeat-pair3 repeat-spatial2 repeat-spatial3
for case in spatial2 spatial3; do
  bash turtlebench/v11/port/launch.sh --challenger "other-$case" "$case"
done
python -B -m turtlebench.v11.port.audit --challenger --folder deps/other-repeat \
  --collect other-spatial2 other-spatial3
```
