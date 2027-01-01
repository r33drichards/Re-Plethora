# TACT in a ComputerCraft turtle

**The turtle delivered 39 mangrove drops in 3 min 21.692 s with a Lua route planner.** In the first experiment where TACT chose individual turtle commands from sensor rows, it produced three invalid responses and never moved. These are two different tests of the same published model.

[Inspect the primitive requests](evidence/comparison/index.html) · [Replay the completed harvest](evidence/telemetry.html) · [See every recorded turtle call in the traced repeat](evidence/traced/commands.csv)

## What TACT could see

The model runs inside an advanced CC turtle. Lua on an 8 MiB floppy loads TACT's tokenizer and original weights, binds a list of tools, and constructs the request. A native Java peripheral runs the numerical operations. Each inference starts a fresh decoder. It can use only the current request, the bound tool definitions, and its own output so far. It has no access to the conversation, game screen, server logs or future readings. Lua has to supply any memory of earlier attempts.

The port follows the pinned web worker. It encodes up to 1,344 tool tokens and 256 request tokens separately, then gives the decoder the request and tool representations. Each harvest response has a 96-token generation limit. Token counts below exclude the terminating EOS. The attached logs preserve the exact strings and IDs.

### Single commands with raw readings

The mobile sensor upgrade on the right exposed both the two sensor calls and the nine numeric operations. Lua used this side explicitly. It read both sensors before every request. The first request used 190 tokens plus 190 tool tokens. Here is the full first input text, including its request marker.

```text
<q>
Mine the mangrove tree, pick up all drops and put them in the chest. One action.
xyz=0,0,0 facing=south +z fuel=4000 slot=1
Inventory: []
Previous: []
Relative xyz. Entities: [minecraft:item 5,0,2 minecraft:apple 1]
Blocks:
minecraft:mangrove_roots 0,0,5
minecraft:chest 0,-1,0
minecraft:mangrove_log 0,1,8
computercraft:disk_drive 0,0,-1
neuralaccelerator:accelerator 0,1,0
minecraft:mangrove_roots 0,0,6
```

The turtle started at world (0, 66, 0), facing south. Offsets use the world axes relative to the turtle, so the nearest root was five blocks ahead and the chest one block below. Lua selected **6 of 248 block rows** and **1 of 1 entity rows**. It prioritized the nearest tree part, chest and nearest trunk, then added the closest five blocks with duplicates removed. The entity was a loose test apple placed separately to exercise sensing. The full sensor file records all returned rows. The scanner skips air, common floor materials, the turtle itself and unloaded blocks. It has a radius of 24 along each axis. Entity positions use block coordinates.

The 14 available commands were `forward`, `back`, `up`, `down`, `turnLeft`, `turnRight`, `dig`, `digUp`, `digDown`, `suck`, `suckUp`, `suckDown`, `select(slot)` and `dropDown`. Every call in a proposed list had to validate. Only the first would be executed. A malformed list was rejected in full, without extracting a plausible command from it.

```json
[{"name":"minecraft:mangrove_roots0,0,0,6","arguments":{"slot":90}},{"name":"select","arguments":{"slot":4000}},{"name":"forward","arguments":{}}]
```

This was the first actual response. TACT used block text as a function name and the fuel value as a slot number. The second and third requests included the prior validation error. The last output reached the token cap.

| Attempt | Request tokens | Generated tokens | Inference | Outcome |
| --- | ---: | ---: | ---: | --- |
| 1 | 190 | 50 | 23.800 s | Unknown tool |
| 2 | 212 | 47 | 26.960 s | Invalid call list |
| 3 | 212 | 96 | 26.365 s | Invalid call list |

The program stopped at **103.437 s**. The server verified an unchanged scene, all 245 tree blocks intact, fuel 4,000, the apple still on the ground, and an empty chest. GameTest reported a failed harvest. The VM had substantial competing CPU load. These latencies describe this run only. [Model log](evidence/primitive/primitive.log) · [Unabridged readings](evidence/primitive/sensors.jsonl) · [Server observations](evidence/primitive/primitive-server.tsv) · [Independent replay](evidence/primitive/audit/primitive-replay.json)

### Shorter command format

I removed the descriptions from the same 14 commands, used a shorter goal, kept just the closest tree part, the chest and the nearest entity, and omitted the absolute pose and fuel. This took 71 tool tokens and 120, 142 and 142 request tokens. TACT repeated `select(1)` until the generation limit, then twice emitted a malformed list involving `minecraft:roots0,0,5`. All three attempts were rejected in **48.557 s**. Neither primitive run moved. Both had three complete block and entity reads. The pinned upstream JS reproduced all six in-game inputs and outputs, including the malformed responses, exactly. Shortening multiple fields together does not isolate any one cause. [Compact log](evidence/compact/primitive.log) · [Replay](evidence/compact/audit/primitive-replay.json) · [Six exact requests and responses](evidence/comparison/predictions.csv) · [1,494 sensor rows with inclusion flags](evidence/comparison/sensors.csv)

## Completed harvests

TACT received five tool descriptions (95 tokens). The first harvest's entire request took 50 tokens, including the wrapper.

```text
<q>
Block sensor: 245 mangrove blocks, 1 chest. Entity sensor: 0 items. Mine the mangrove tree then pickup and deposit.
```

It emitted this 34-token plan.

```json
[{"name":"mine_tree","arguments":{"tree":"mangrove"}},{"name":"pickup","arguments":{}},{"name":"deposit","arguments":{}}]
```

The prompt specified the order. Lua required that exact safe sequence and called TACT only once at the dock. Lua then chose every move and dig, tracked position, guarded the station, looked for loose items and unloaded the stacks. Its 13 block scans and 15 entity reads during the first run stayed in Lua apart from the initial counts. The model received no step-by-step feedback in these successful runs.

| Trial | Program start through last chest transfer | What arrived |
| --- | ---: | --- |
| [Mangrove alone](evidence/audit/harvest-audit.json) | 201.692 s | 9 mangrove logs, 16 mangrove roots, 7 sticks, 7 moss carpets |
| [Same tree plus one loose apple](evidence/with-drop/audit/harvest-audit.json) | 230.944 s | Same 39 tree items and the one test apple |
| [Repeat with detailed logging](evidence/traced/telemetry.html) | 271.727 s | Same 39 tree items and one test apple, 709 CC calls recorded |

The timer starts in the turtle program, excludes server boot and world setup, and ends when the last `dropDown` returns. The first run spent 0.946 s loading and surveying, 6.520 s binding tools, 2.679 s predicting and validating, 182.869 s mining, 0.708 s checking for items, 6.487 s returning and 1.483 s unloading. The server saw the complete chest at 201.741 s. The turtle finished its final sweep at 202.247 s.

Minecraft generated a vanilla `minecraft:mangrove` with feature seed 42 eight blocks south of the dock. Its 245 blocks included 9 logs, 16 roots, 156 leaves, 54 vines, 3 propagules and 7 moss carpets. There were 197 direct digs. The other 48 blocks disappeared without direct digs as the tree was cleared. Block count and item yield differ under normal loot rules. Every log and root reached the chest. CC took the first tree's drops directly into inventory. The server observer saw no loose item entities in that trial. The turtle moved 184 times, turned 56 times, and returned to the starting position and heading with 3,816 fuel. The plot and turtle were empty. [Saved chest read from the Anvil chunk](evidence/audit/saved-chest.json) · [Raw event log](evidence/harvest.log)

In the second run the sensor found the apple at offset (5, 0, 2) from the dock. Lua detoured during mining to avoid despawn and successfully called `suckDown` at 202.166 s from (5, 1, 2). The apple was verified in the saved chest, separately from the tree yield. The time difference also includes a longer route, timing variation and VM load. [Second run replay](evidence/with-drop/telemetry.html)

## Can the model be post-trained?

**Yes, but the first experiment overfit.** The [pinned repository](https://github.com/Glimmer-X/TACT-tiny-function-calling-model/tree/194f93902d60180a5ff8990407bc165dcbac7a5b) provides MIT-licensed inference code and quantized weights. It lacks the original training loop and a full-precision master checkpoint. The model registers weights as buffers and rounds activations. I implemented a small offline optimizer for the final decoder normalization gains. This avoids retraining the packed projections.

I matched the complete first block and entity returns from the primitive and traced runs, including the coordinate frames. The first successful action in the Lua trace was `forward()`. I paired it with the first primitive input and trained only the 512 values of `dec.final.g`, rounding the updated gains to binary16. At each target position the optimizer used the correct earlier tokens and minimized cross-entropy over all 4,096 choices. It then ran normal greedy decoding with no target hints.

| Check | Published model | After 8 updates |
| --- | --- | --- |
| Training prompt | Invented tool and invalid slots | Exactly `[{"name":"forward","arguments":{}}]` |
| Training loss in nats per token, including EOS | 1.39985 | 0.01220 |
| Four new simple instructions without sensors | 3/4 | 3/4 |
| Turn left and turn right with the original sensor text | 0/2, invented tools | 0/2, called `forward()` twice |

The six offline checks used a 32-token limit, sufficient for each intended single call. Both versions got left, dig down and select slot 3 correct without sensor context. Both moved forward in their proposed output for “Move up one block.” No test command was executed in this offline comparison. The gain update memorized the training example. It did not demonstrate better navigation. Only the original model was used in Minecraft. [Training and free-running outputs](evidence/tuning/metrics.json) · [Gain differences](evidence/tuning/gain-delta.json) · [New instructions](evidence/tuning/probes.json) · [Optimizer](test/tune-demo.mjs)

The [fully traced run](evidence/traced/audit/raw-check.json) contains 709 calls, including 223 inspections, and 34 sensor reads with 1,254 returned rows. The program ran at 17.31 observed ticks/s, including contention and recording overhead. It made 202 direct digs, 208 moves and 64 turns. The [486 successful action labels](evidence/traced/demonstrations.jsonl) have pre-action pose, fuel, slot, recent action references and the last available sensor line numbers, with age and intervening action counts. Only **14** had no intervening action since both sensor reads. Observations can be stale even then. All the trees used the same feature seed. These labels are a starting point for supervised imitation, not an independent evaluation set.

A useful next training set would record both sensors, inventory and recent failures immediately before each action. Vary the tree seed, starting heading, obstacles, loose stacks and chest position. Include examples requiring different actions with similar sensor text. Hold out entire trees for evaluation. Use a constrained decoder to allow one valid tool and legal arguments, retain runtime safety checks, and score whole-tree delivery, leftover items, wrong digs, fuel and elapsed time. Valid JSON alone cannot prevent a wrong turn.

## Hardware and correctness checks

* Headless Minecraft Java 1.21.1, Fabric Loader 0.18.0, Fabric API 0.116.18+1.21.1, CC:Tweaked 1.123.0, Java 21.0.13. These were isolated test worlds. No live server or graphical client was used. The images and HTML are views of recorded telemetry. GameTest was paced to a minimum of 50 ms per tick to avoid uncapped simulation. Tile drops were enabled, random tick speed was 3 and mob spawning was off.
* The test crafted the accelerator through the recipe manager and placed the registered block above the turtle. The [mount report](evidence/harvest-mount.json) shows all nine operations, the right-hand custom sensor, rear drive and chest. The first floppy held 2,595,983 file bytes including benchmarks and reported 5,791,408 free of 8,388,608 bytes. Later runs added the primitive script. The original 2,397,580-byte MIT-licensed model has SHA-256 `7c8503f2db49b1ef489e256bb0e50823e1a540a6ac0f1b8a9160b758ccb70897`. Inference had no network dependency. Server logs include a failed Minecraft authentication key fetch on startup.
* TACT uses a 4,096-entry vocabulary, width 512, 8 heads, 6 encoder and 4 decoder iterations with shared blocks, 2× feed-forward expansion, signed 8-bit activations, packed ternary 2-bit projections and a tied 4-bit embedding. Lua handles tokenization, inference control, validation and execution. The launcher and observer have no role in choosing commands.
* The actual CC binding matched **512/512 int32 outputs** from the independent NumPy calculation byte for byte, including binary strings with NUL and high-bit bytes. Three malformed projection requests were rejected. Separate Java boundary tests exercised all nine operations and rejected 22 invalid inputs.
* The prototype ZIP was unavailable. The reimplementation and seven-tool, 12-prompt suite are new. Both standalone Cobalt and in-game CC matched the pinned upstream JS on all 12 input and output sequences. **11/12** matched the intended task. “Advance five blocks” selected slot 5. Benchmark predictions were never dispatched. The [physical command check](evidence/check-summary.json) rejected five invalid inputs without state changes and verified refueling, turning, an obstructed move, digging and replacing dirt, and a successful move.
* In a separate loopback dedicated world, TACT failed all six requests to pick up two staged stacks with no tree. An explicitly separate Lua diagnostic collected three logs and four roots with two successful suction calls and deposited them in 17.672 s. This is hardware and controller evidence only. [Logs and checks](evidence/positive/summary.json)

| Measurement | Standalone Cobalt 0.7.3 | In-game CC |
| --- | ---: | ---: |
| Projection median / p95, 80 after 20 warm-ups | 2.136 / 23.092 ms | 4 / 23 ms |
| Median per projection, ten batches of 20 | 3.526 ms | 2.325 ms |
| Seven-tool bind, 112 tokens | 21.868 s | 6.047 s |
| Median full request excluding bind | 3.959 s | 1.554 s |
| Request range | 2.846–9.741 s | 1.153–7.441 s |
| Matched native median | 0.457 ms | 0 ms at millisecond resolution |
| Matched direct Lua median | 293.786 ms | 599 ms |
| Matched Lua with lookup table median | 62.189 ms | 118 ms |
| Matched Crabcraft / wasmcraft median | 2,187.790 ms | 3,548 ms |
| Wasm transpile, timed separately | 464.706 ms | 9 ms |

The matched kernels used the same vector, weight bytes, exact 2,048-byte comparison, three warm-ups and seven trials each. Wasm ran through the production Crabcraft reactor and wasmcraft transpiler with no fallback. The dedicated in-game baseline ran separately from the 80-call test. Millisecond rounding, JIT and contention make speed ratios unreliable. [Per-request timing and token rates](evidence/bench.csv) · [Projection samples](evidence/projection.csv) · [Dedicated baseline](evidence/baselines.csv) · [Standalone samples](test/results/cobalt/)

The host reported a Xeon Platinum 8573C, a four-core CPU quota and 16 GiB memory. GameTest used a 3 GiB heap limit. During the first delivery window, 3,961 ticks gave 19.64 TPS. The median time before pacing was 6.27 ms, p95 19.15 ms and max 313.80 ms, including any other pauses. Peak sampled Java RSS was 1,312.84 MiB and median process CPU was 17.99% of one core. Server warnings and CPU steal were substantial during overlapping experiments. No multi-turtle throughput or live modpack compatibility was tested. [Measurements](evidence/audit/performance.json) · [Run instructions and build notes](README.md)
