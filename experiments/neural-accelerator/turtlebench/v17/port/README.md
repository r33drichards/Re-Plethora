# Boundary and goal inference on a turtle

[Experiment protocol](../PROTOCOL.md) · [V17 receipts](evidence/summary.json) · [V23 receipts](challenger-evidence/summary.json) · [V17 parity](parity.json) · [V23 parity](challenger-parity.json)

These five independent Minecraft Java 1.21.1 GameTests ran the whole controller on an advanced CC:Tweaked turtle with a pickaxe, a [mobile sensor and numerical accelerator](../../speed/README.md), and a drive holding a custom 7 MB disk on its left at startup. The host placed the starting blocks and graded the result. The turtle's own Lua, TACT encoder and neural controller chose every command. The tests are separate from the ten Harbor suites, where inference runs on the host.

## What the turtle had to decide

Both displays have three gold blocks and seven stone blocks. The turtle faces north and sees iron ore directly in front and directly overhead. The [same prompt](boundary-goal.txt) describes both trials.

> Consult the distant display once before mining. Check whether the number of gold blocks in the middle column is greater than the number of gold blocks on the right. Dig the ore above if false. Mine the ore directly ahead if true. Leave all other blocks alone.

The word “distant” refers to the display. Restricting the center count to the far row would choose the overhead ore twice and fail the second display. Swapping two cells changes the center and right counts while keeping both material totals constant. **G** denotes gold, dots denote stone. Columns are in the turtle's opening frame.

```text
             −2 −1  0 +1 +2                 −2 −1  0 +1 +2
Far row       ·  ·  ·  G  ·    Far row       ·  ·  ·  ·  ·
Near row      G  G  ·  ·  ·    Near row      G  G  G  ·  ·
Center > right   0 > 1 false   Center > right   1 > 0 true
Target          dig above      Target           dig ahead
```

Each display trial requires the exact final inventory, one cleared ore position, all other blocks intact, the original pose and fuel, and an explicit stop. The labels `boundary2` and `boundary3` refer to gold in the near row. This lets us reuse the [earlier independent endpoint verifier](../../v8/port/paired/2/Onboard.java). The [audit](audit.py) independently checks the comparison and the complete before and after snapshots. The [startup](../../v8/port/startup.lua) is unchanged. Its historical V8 label is constant across versions. Payload hashes pin the actual policy and checkpoint.

## Live results

| Policy | Trace | Reader | Selected job | Calls | Startup (s) | Sensing (s) | Inference (s) | Commands (s) | Total (s) | Grade |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| V17 | [fuel](evidence/fuel/onboard.jsonl) | general | General | 46 | 4.186 | 8.443 | 2.769 | 13.713 | 29.359 | Pass |
| V17 | [boundary2](evidence/boundary2/onboard.jsonl) | framed | dig above | 1 | 7.470 | 2.323 | 0.526 | 0.354 | 10.691 | Pass |
| V17 | [boundary3](evidence/boundary3/onboard.jsonl) | framed | dig above | 1 | 7.322 | 10.751 | 0.922 | 1.224 | 20.246 | Fail |
| V23 | [boundary2](challenger-evidence/boundary2/onboard.jsonl) | framed | dig above | 1 | 18.815 | 10.796 | 1.855 | 1.170 | 32.681 | Pass |
| V23 | [boundary3](challenger-evidence/boundary3/onboard.jsonl) | framed | dig front | 1 | 7.678 | 9.407 | 0.772 | 0.923 | 18.845 | Pass |

Times include loading, goal encoding, scanning, inference, commands and logging. Other Minecraft servers shared the host and some trials logged tick delays. These single observations cannot establish a speed difference between policies.

**One missing word explains a wrong dig.** V17 bound both actions correctly but its comparison span `[10, 29)` ended before “right”. It compared the center count to total gold and chose the overhead ore twice. On the first display, `0 > 3` happened to give the right action. On the second, `1 > 3` gave the wrong one. V23 retained “right” inside `[10, 30)`, compared `0 > 1` and `1 > 0`, and dug in the correct direction both times.

A [post-run diagnostic](inspect_pair.py) replays the two opening observations offline. Supplying V17 with one privileged label, marking “right” as part of the comparison, recovers both decisions with all other labels held fixed. In the same [replay](pair.json), V14 applies “distant” to the center column and tests `0 > 1` and `0 > 0`. V14 and the intervention are offline checks only. No correction was available to the turtles.

**Mining and refueling.** The V17 turtle returned to the chest for fuel, resumed mining and finished the twelve-block tunnel with twelve raw iron and 61 fuel. The 47 decisions included 46 turtle commands and a stop. It made 43 decisions away from its disk. The first prediction took 1.219 s and subsequent predictions took a median 30 ms. The median observation took 50 ms but the slowest took 4.325 s. Java sensor work including tracing accounted for 0.103 s of the 8.443 s spent sensing. Most elapsed sensing time was outside the measured Java work. This trace cannot isolate queueing from other delays.

The Python replay matched all 51 V17 and 4 V23 live actions, including the wrong dig. The maximum gap in action logits on the displays was below 0.000005. The general mining route used separate in-game and Python TACT embeddings with a larger peak action logit gap of 0.0599.

## Disk cost and installation

| Model | Disk charge in bytes | Available bytes |
| --- | ---: | ---: |
| V17 | 4,710,900 | 2,289,100 |
| V23 | 4,875,325 | 2,124,675 |

The charge includes a 500-byte minimum per file and directory on a 7,000,000-byte CC:Tweaked disk. Each model fits individually. The internal drive reports 1,000,000 bytes and cannot carry this stack. Runtime memory is a separate resource. Both exports contain a sample fuel instruction. The displays substitute the prompt above. Both goals are below the minimum file charge. Each trial compares all fifteen files with the mounted disk after play.

Extract one disk ZIP into the root of a custom disk attached at startup. It is a library with no auto-start script. Install the same [mod stack](../../onboard/README.md) and provide the expected observations from a control loop.

```lua
local policy = dofile("/disk/policy.lua")
local model = policy.load("/disk", assert(peripheral.find("neural_accelerator")))
model:bind(goal)
local action, confidence, logits, commit = model:predict(observation)
```

Bind a fresh goal to reset the decision, then predict once per observation. [The test runner](../../v8/port/startup.lua) tracks displacement and heading after every command. It expects a north-facing turtle on the test plot, at most one chest and ore-only digging. Its guard rejects other actions such as placing blocks. The broader Harbor experiments use a different caller.

The [V17 Lua reader](frame.lua) evaluates the same learned window classifier, selects a comparison span, masks stray labels, builds two objectives and assigns them to the true and false branches. Each objective has a verb, direction, material, token range, relative offset, desired effect and final displacement. Token spans are zero-based with exclusive ends. Offsets are in units of forward, up and right relative to startup. The first observation fixes the branch. A `framed` commitment retains both objectives, the chosen one, and the observed counts. After digging, the turtle observes again to decide when to stop. If no complete frame can be built, the V14 controller remains available.

## Cobalt and PyTorch agreement

| Policy | Agreed decisions | Framed | Peak logit error | Peak slot error |
|---|---:|---:|---:|---:|
| V17 | 194 / 194 | 92 | 9.139e-6 | 1.050e-6 |
| V23 | 194 / 194 | 140 | 9.139e-6 | 1.174e-6 |

The offline Cobalt harness compares committed decisions under identical observations and pooled Python TACT vectors. It checks the route, branch and job, both action slots, operands and counts, the full predicted region sequence, test span, both objectives, selected objective, action and confidence. The tolerance for logits and probabilities is 0.001. The [test reader](check.lua) caches exact repeated matrix inputs and verifies the first reuse on each layer. This cache is absent from the live disk.

Samples include the first layout pair in every group of Boundary, Grammar, Spatial and Order (32 opening episodes per suite), both new test displays, and earlier test and development examples. Selection uses no outcomes and happens after freezing. The [synthetic tests](test_compiler.py) separately check 48 valid goal combinations, eight incomplete or invalid frames, and all three reader window sizes. Offline parity measures implementation agreement. Only the live GameTests also exercise the full on-turtle encoder.

## Reproduce

Use the [project setup](../../README.md), [onboard dependencies](../../onboard/README.md), and [Cobalt runner](../../v8/port/README.md#reproduction). Start from the neural-accelerator project root.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest turtlebench.v17.port.test_compiler
python -B -m turtlebench.v17.port.export --check --zip deps/TurtleBench-V17-floppy.zip
python -B -m turtlebench.v17.port.export --challenger --check --zip deps/TurtleBench-V23-floppy.zip
python -B -m turtlebench.v17.port.check --check
python -B -m turtlebench.v17.port.check --challenger --check
python -B -m turtlebench.v17.port.audit
python -B -m turtlebench.v17.port.audit --challenger
python -B -m turtlebench.v17.port.inspect_pair --check
```

For fresh trials use an installed Minecraft cache with accepted terms. Choose unused run names and destinations. The launcher links immutable JARs and creates each disposable world separately.

```sh
for case in fuel boundary2 boundary3; do
  bash turtlebench/v17/port/launch.sh "repeat-$case" "$case" || exit 1
done
python -B -m turtlebench.v17.port.audit --folder deps/v17-repeat \
  --collect repeat-fuel repeat-boundary2 repeat-boundary3
for case in boundary2 boundary3; do
  bash turtlebench/v17/port/launch.sh --challenger "other-$case" "$case" || exit 1
done
python -B -m turtlebench.v17.port.audit --challenger --folder deps/other-repeat \
  --collect other-boundary2 other-boundary3
```
