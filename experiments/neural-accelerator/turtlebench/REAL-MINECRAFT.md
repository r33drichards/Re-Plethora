# TurtleBench in Minecraft

This page documents an earlier comparison. The [V4 evaluation](UNIFIED.md) includes beacon construction in the general model’s score.

[Review notebook](../index.html) · [Inspect decisions and scores](report/index.html) · [Browse training examples](training.html) · [Full task results](mc_harbor/results/coverage/coverage.md) · [Reproduce](README.md#run-all-harbor-tasks-in-minecraft)

**The onboard turtle finished the mine-and-refuel task in 24.065 seconds in Harbor.** The general V3 policy passed **308 of 318 distinct host-assisted tasks** in Minecraft Java 1.21.1 with CC:Tweaked 1.123.0. Beacon construction was an additional test. V3 chose stop immediately. A separate sensor-only model built and activated the beacon.

## Which tool interface ran?

Each learned decision picks one primitive or stop. The [20 labels and dispatch mapping](world.py) are reproduced below. The three argument-bearing actions have fixed arguments. Lua calls the turtle directly. Stop issues no call.

```text
forward   back       up          down       turnLeft   turnRight
dig       digUp      digDown     place      placeUp    placeDown
suck      suckDown   drop        dropDown   select(1)  select(2)
refuel(1) stop
```

The [early mangrove experiment](../evidence/primitive/index.html) used the original TACT decoder to write JSON calls from a text prompt and sensor rows. It produced three invalid replies. The [completed harvest](../evidence/telemetry.html) used a Lua route planner. Neither result is a V3 score.

V3 keeps the 512-wide TACT instruction encoder frozen. Fine-tuning trained a 96,292-parameter action head. It scores the 20 labels using a centered, normalized goal representation and [146 features](adapter.py) derived from the current observation and last action. This eliminates malformed tool names and invalid slot numbers by construction. Choosing a valid action at the wrong time can still fail. The policy never receives the expected plan, test ID or verifier state. See the [training corpus](training_data/README.md), [calibration code](calibrate.py), [checkpoint metadata](models/calibrated.json) and [research catalog](research/README.md).

The raw logs contain more data than the classifier sees. In particular, a reserve feature compares fuel against the visible length of the tunnel. A second check relates fuel to the trip back to the chest. A correct detour demonstrates use of those inputs, with no evidence that the model learned all the underlying arithmetic.

* **Onboard trial.** The turtle reads the goal and weights from an 8 MiB disk. Lua calls a mobile numerical accelerator, gets a fresh block and entity snapshot, tracks pose from successful moves and derives the chest offset from the block rows. The mining guard can reject a dangerous action. All 46 actions were dispatched unchanged. [Raw sensors](speed/results/harbor-3defd86dca6a/sensors.jsonl) · [Goal IDs, features, scores and receipts](speed/results/harbor-3defd86dca6a/onboard.jsonl) · [Server transitions](speed/results/harbor-3defd86dca6a/state.tsv)
* **Host-assisted suites.** Python chooses one action from the live observations and the CC turtle executes it. The [observation adapter](live_eval.py) combines CC block, entity, inventory and fuel readings with read-only server position, heading, crop and terrain data. It computes the fuel chest offset from the fixture's known location and current pose. Docker compares submissions against a separate, read-only Java ledger. [Original batch](mc_harbor/results/fresh/sessions.csv) · [Extension A](mc_harbor/results/fast1/sessions.csv) · [Extension B](mc_harbor/results/fast2/sessions.csv)

## Why the sensor took so long

The original implementation traversed 49 × 49 × 49 positions for each of 47 decisions, or 5,529,503 positions. It also scheduled block scanning, entity sensing and floor inspection separately. The [optimized upgrade](../src/main/java/dev/crabcraft/accelerator/TreeSensorUpgrade.java) groups the reads in one main-thread call and skips irrelevant sections of loaded chunks. The Harbor repeat examined 765,440 positions. No stale snapshot was reused. All 94 block and entity frames, all decisions, scores and final game state matched the original. The entity frames were empty in this fixture.

| Stock-speed GameTest | Original | Batched | Batched in Harbor |
|---|---:|---:|---:|
| Lua startup to predicted stop | 36.879 s | 24.532 s | 24.065 s |
| Control loop after goal binding | 32.464 s | 22.442 s | 22.085 s |
| All observations | 28.593 s | 6.774 s | 6.384 s |
| Median observation | 404 ms | 49 ms | 49 ms |
| Prediction | 0.238 s | 0.225 s | 0.225 s |
| Direct commands including waits | 3.410 s | 15.236 s | 15.276 s |

The matched pair saved 33.5% wall time. The Harbor repeat saved 34.7% relative to the same baseline. These are single trials on a shared host. The full Harbor job including setup and shutdown took about 131 seconds. See the [paired benchmark](speed/README.md), [comparison](speed/results/harbor-3defd86dca6a/comparison.json) and [Harbor verifier](harbor_onboard/README.md).

In the Harbor run the Java sensor averaged 0.976 ms. On [step 2](speed/results/harbor-3defd86dca6a/steps.csv), immediately after the first dig, a 3,179 ms observation contained only 1.416 ms of Java sensor work. CC:Tweaked charges turtle commands and server tasks against a default 5 ms per-computer allowance per tick. Overruns can delay subsequent work. See [TurtleBrain](https://github.com/cc-tweaked/CC-Tweaked/blob/ff0d0c8e49a93925d50441c2e369dc1c46a9e36d/projects/common/src/main/java/dan200/computercraft/shared/turtle/core/TurtleBrain.java) and [MainThreadExecutor](https://github.com/cc-tweaked/CC-Tweaked/blob/ff0d0c8e49a93925d50441c2e369dc1c46a9e36d/projects/core/src/main/java/dan200/computercraft/core/computer/mainthread/MainThreadExecutor.java). The timers do not isolate the scheduler's share of that delay. Movement also waits for the previous eight-tick animation. When sensing gets faster, more of this wait shows up in the next command's timer.

The performance measurements use the experiment's custom upgrade, which allows the turtle to keep a pickaxe on its other side. [Re-Plethora PR #3](https://github.com/r33drichards/Re-Plethora/pull/3) ports the scanner changes to native modules. Its range, cost, metadata and equipment rules differ. No native Re-Plethora speedup is inferred from these measurements.

## Coverage and failures

All 25 original Harbor task folders are represented. They contain 750 case occurrences, including 432 repeats. We ran each distinct V3 case in a fresh plot and matched repeat occurrences only when goal, starting world, family, budget and scoring rules agreed. See the [task mapping](mc_harbor/results/coverage/coverage.csv), [goals and actions](mc_harbor/results/coverage/coverage.json) and [hashes](mc_harbor/results/coverage/manifest.json). The 102 original cases and three beacon profiles ran with a 50 ms tick floor. The other 216 distinct cases used two real servers with a 5 ms tick floor for coverage. Their wall times are excluded from the speed comparison.

| Suite | V3 result |
|---|---:|
| Original worlds | 98/102 |
| New phrasing on the same worlds | 99/102 |
| Paired goals | 33/36 |
| Fuel reserve and transfer | 36/36 |
| Fresh fuel layouts | 60/60 |

The rows overlap. Among the ten distinct failures, V3 confused bridge and stair instructions and returned down the trunk to unload on two tree tasks. In all 60 fuel stress runs the verifier checked actual final fuel, edits and chest stock. The policy took coal only when needed. In the timed task it started with 11 fuel, reached the chest with one, burned one coal to reach 81, and finished with 12 raw iron and 61 fuel.

## Beacon construction

[The new task](beacon/README.md) requires nine iron blocks, a centered beacon, an unobstructed sky, a positive beacon level and an active beam. The older task called beacon only required reaching a gold marker. The control and the specialist each made 30 successful calls. The specialist took 12.151 s to act plus 8.119 s to observe activation. The full post-setup measurement was 20.270 s. V3 made zero calls. All 31 specialist input patterns appeared during training, so the result supports a learned routine on this geometry. It does not establish general construction or language ability.

The three beacon sessions and one onboard fuel session bring the total to **322 distinct Minecraft sessions**. The original simulated model comparisons remain in the [historical report](REPORT.md).
