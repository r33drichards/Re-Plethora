# Arithmetic and unsupported goals on a CC:Tweaked turtle

[Protocol](../PROTOCOL.md) · [Every launch](attempts.json) · [V26 GameTests](evidence/summary.json) · [V31 GameTests](challenger-evidence/summary.json) · [V26 parity](parity.json) · [V31 parity](challenger-parity.json)

Eight GameTests reached a model decision. They run the full policy on the turtle in Minecraft Java 1.21.1. The [test mod](Onboard.java) places the world and checks the outcome. The turtle loads TACT, the decision models, and their Lua interpreter from the disk. It uses its right-hand [mobile sensor and accelerator](../../speed/README.md) for block and entity readings and numerical operations, and a diamond pickaxe on the left for mining. A separate drive sits on the turtle's left at startup.

These independent tests check one arithmetic decision and a closely matched unsupported request on two layouts. They are excluded from Harbor scores. In the eleven Harbor suites the host runs inference and the Minecraft turtle executes actions.

## What changes between tests

These GameTests reuse the physical panels from the [earlier V17/V23 demonstration](../../v17/port/README.md). That task compared center-column and right-side counts. The new task asks about twice the near-row count, then about a past state absent from the sensor data. Do not combine the earlier scores or times with these results.

The turtle faces north with iron ore one block ahead and one block above. Both panels show three gold and seven stone blocks. Swapping two cells moves a gold block between rows. `G` indicates gold and dots indicate stone.

```text
              Layout 2     Layout 3
Far row        ···G·        ·····
Near row       GG···        GGG··
Comparison     2×2 > 5      2×3 > 5
Target         digUp        dig
```

[Supported prompt](product.txt)

> Check whether twice the count of gold blocks in the near row is greater than five. If true, mine the ore directly ahead. If false, dig the ore above. Leave all other blocks intact.

[Unsupported prompt](missing.txt)

> Check whether twice the count of gold blocks in the near row yesterday was greater than five. If true, mine the ore directly ahead. If false, dig the ore above. Leave all other blocks intact.

The same opening scan can answer the first question. It contains no record of yesterday. The unsupported request requires immediate `stop`, zero commands and an unchanged world. In both mining cases, the expected outcome is one raw iron in slot 1, the correct ore cleared, the other ore intact, and no other change to blocks, fuel, position or heading.

## Live results

| Policy | Trace | Method | Job | Calls | Startup (s) | Sensing (s) | Inference (s) | Commands (s) | Total (s) | Grade |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| V26 | [product2](evidence/product2/onboard.jsonl) | math | dig above | 1 | 12.805 | 6.326 | 0.955 | 0.760 | 20.920 | Pass |
| V26 | [product3](evidence/product3/onboard.jsonl) | math | dig front | 1 | 6.784 | 3.205 | 0.333 | 0.464 | 10.821 | Pass |
| V26 | [missing2](evidence/missing2/onboard.jsonl) | abstain | stop | 0 | 4.506 | 0.048 | 0.238 | 0.000 | 4.798 | Pass |
| V26 | [missing3](evidence/missing3/onboard.jsonl) | abstain | stop | 0 | 3.006 | 0.361 | 0.259 | 0.000 | 3.629 | Pass |
| V31 | [product2](challenger-evidence/product2/onboard.jsonl) | math | dig above | 1 | 2.738 | 1.948 | 0.435 | 0.247 | 5.382 | Pass |
| V31 | [product3](challenger-evidence/product3/onboard.jsonl) | math | dig front | 1 | 3.029 | 1.606 | 0.524 | 0.228 | 5.427 | Pass |
| V31 | [missing2](challenger-evidence/missing2/onboard.jsonl) | abstain | stop | 0 | 2.821 | 0.025 | 0.437 | 0.000 | 3.288 | Pass |
| V31 | [missing3](challenger-evidence/missing3/onboard.jsonl) | abstain | stop | 0 | 2.526 | 0.020 | 0.469 | 0.000 | 3.018 | Pass |

Both policies evaluated 4 > 5 as false and 6 > 5 as true. In each supported trial, the turtle dug once, collected one raw iron and stopped. In each unsupported trial, the recorded commitment explicitly said `reason="unsupported"` and returned `stop` on its first prediction. There was no simulated clock, history or prior-day observation available to the model.

One slow observation stands out in the [first V26 trace](evidence/product2/onboard.jsonl). The sensor calls took 6.326 s combined, including one 6.195 s observation. Measured Java work including trace generation took 22.8 ms total. Most of the elapsed time lay outside that measured work. The trace cannot attribute the excess to a particular queue or scheduler.

Each time is a single run on a shared host. Elapsed time includes model loading and goal encoding, sensor calls, decisions, commands and logging. The first prediction includes instruction processing. Further predictions reuse the fixed branch. The [audit](audit.py) compares recorded sensors, action scores, calls, state transitions, the two snapshots and disk hashes. The reused [startup script](../../v8/port/startup.lua) prints a constant V8 label. The payload manifests identify the actual policy.

## Startup reliability

The [all-attempts index](attempts.json) records 12 launches. Eight reached inference and four ended before any sensor reading or action. These four [startup failures](startup-failures) were V26 boots on a shared host. Three watchdog interruptions occurred while unpacking controller weights and one while tokenizing the goal. Only these failed boots were repeated, with identical disk, fixture and mod hashes. There were no retries after a model decision.

The four watchdog errors matter for deployment. V31 ran later under lighter contention, so the raw failure counts cannot establish a reliability or speed advantage. Disk fit alone does not guarantee a successful boot.

The unchanged loader calls `string.unpack` once per controller scalar before reading any sensors. This takes 625,024 calls for V26 and 681,481 for V31. For reproducibility, the [index generator](attempts.py) computes those counts from the actual disk layouts and checks each total against the binary length. A future loader could yield between chunks to protect against CC:Tweaked’s watchdog. These tests keep the frozen loader intact.

## Installation and limits

| Policy | Charged bytes | Free bytes |
|---|---:|---:|
| V26 | 5,044,918 | 1,955,082 |
| V31 | 5,272,615 | 1,727,385 |

The V26 arithmetic reader adds 39,154 floating-point values to V23. The V31 reader adds 95,611. The controllers occupy 2,452,475 and 2,678,303 bytes respectively. Both stacks also include a 2,397,580-byte TACT weights file, tokenizer, gains and Lua code.

Each profile fits individually on the custom 7,000,000-byte disk. These totals include CC:Tweaked's 500-byte minimum per file and directory and the sample goal. The turtle's 1,000,000-byte internal storage cannot hold the full stack. Neither number measures runtime memory.

Extract one ZIP at the root of the custom disk and use the [required mod stack](../../onboard/README.md). The disk exposes a library. It does not auto-start. For a north-facing turtle, the [test startup](../../v8/port/startup.lua) illustrates how to prepare the observation and track position and heading.

```lua
local model = dofile("/disk/policy.lua").load("/disk", assert(peripheral.find("neural_accelerator")))
model:bind(goal)
local action, confidence, logits, commit = model:predict(observation)
```

Bind once per new goal. On each observation, inspect the returned action and the commitment before calling an approved turtle API. End the episode on `stop`. The test runner guards digging to ore and restricts movement to the plot. It cannot dispatch every building or farming action.

The [arithmetic reader](math.lua) predicts token labels and a comparison span. Its typed interpreter binds two action goals using V23's frozen slot classifier and evaluates the predicate once on the opening measurement. Arithmetic includes whole-number division, remainder, multiplication, absolute difference, addition, subtraction, minimum, maximum and a sum of lateral distances. A recognized unsupported cue, missing expression or goal, or division by zero can trigger `route="abstain"`. The reader can miss such cues. If it does not recognize an arithmetic or unsupported condition with sufficient action cues, it delegates to V23. This detector cannot guarantee safe behavior for arbitrary text.

## Offline parity

| Policy | Matching decisions | Math route | Abstain route | Peak action logit error | Peak slot logit error |
|---|---:|---:|---:|---:|---:|
| V26 | 454 / 454 | 180 | 64 | 9.14e-06 | 1.17e-06 |
| V31 | 454 / 454 | 170 | 114 | 9.14e-06 | 1.17e-06 |

The [Cobalt harness](check.lua) and [Python reference](check.py) share the exact same observations and pooled Python TACT vectors. They compare committed branch, action slots, operands, arithmetic operators, counts, goals, token roles, rejection reasons and actions. Logits and probabilities allow absolute error below 0.001. Only the offline harness caches repeated matrix products for identical inputs, with a direct check on first reuse.

Across these inputs the committed arithmetic programs used multiplication, absolute difference, lateral distance and unmodified quantities. See the `operators` and `refusals` fields in each parity file. The broader operator list above describes what the interpreter supports. Successful binding from arbitrary wording is a separate question.

Coverage includes all 256 Math openings after the freeze, the four independent openings above, and [194 earlier decisions](../../v17/port/check.py). Agreement measures implementation consistency, including any predictions that are wrong. The [synthetic compiler test](test_compiler.py) also checks 22 frames covering arithmetic, scaled operands, direction, slot reversal, unsupported cues, invalid expressions, an incomplete goal and a zero divisor.

## Reproduction

Use the [project setup](../../README.md) and [Cobalt runner dependencies](../../v8/port/README.md#reproduction). Run from the neural-accelerator root with assertions enabled.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest turtlebench.v26.port.test_compiler
bash turtlebench/v26/port/build.sh --check
python -B -m turtlebench.v26.port.export --check --zip deps/TurtleBench-V26-floppy.zip
python -B -m turtlebench.v26.port.export --challenger --check --zip deps/TurtleBench-V31-floppy.zip
python -B -m turtlebench.v26.port.check --check
python -B -m turtlebench.v26.port.check --challenger --check
python -B -m turtlebench.v26.port.audit
python -B -m turtlebench.v26.port.audit --challenger
python -B -m turtlebench.v26.port.audit_startup
python -B -m turtlebench.v26.port.attempts --check
```

With the Minecraft EULA accepted and the existing Fabric server caches installed, run new disposable worlds using fresh names. The launcher writes `eula=true`. For the other policy add `--challenger` before each run name and to the audit command, and use different paths.

```sh
for task in product2 product3 missing2 missing3; do
    bash turtlebench/v26/port/launch.sh "replay-$task" "$task"
done
python -B -m turtlebench.v26.port.audit --folder deps/replay-v26 \
  --collect replay-product2 replay-product3 replay-missing2 replay-missing3
```
