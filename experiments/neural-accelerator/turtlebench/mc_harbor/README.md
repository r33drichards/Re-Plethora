# Live Minecraft tasks in Harbor

These jobs drive a disposable Minecraft Java 1.21.1 GameTest and CC:Tweaked 1.123.0. A Harbor host agent issues one primitive at a time to an advanced turtle running [Lua](../live/startup.lua). A Minecraft server and a Docker verifier run separately. The server records its own snapshots and command receipts. The verifier reads this ledger from a read-only mount and matches it to the agent submission.

## Current suite

[V4 and both JSON models](../UNIFIED.md) use new worlds for all 319 tasks and one additional turn-only control per model. See [the default launcher](../run.sh), [the decision runner](unified.sh), [the plain JSON runner](../json_harbor/run.sh) and [the supervised JSON runner](../sft_harbor/run.sh).

## Historical V3 results

The V3 policy passed **98 of 102** regular-speed Minecraft cases. The first [22 cases](results/fresh/selected/test-stdout.txt) covered all 17 families and passed. In the [remaining 80](results/fresh/remaining/test-stdout.txt), the policy climbed while building two bridges and tried to deposit logs after two harvest-only tasks. Each failure occurred on a held-out phrasing. The [session table](results/fresh/sessions.csv) lists each case, elapsed time and errors.

In the [separate construction test](results/fresh/construction/outcomes.json), V3 stopped immediately. The scripted control and the learned sensor specialist both built a working beacon. In [session 103](results/fresh/ledger/103.jsonl), the specialist made 30 CC calls and stopped after 12.151 seconds. The passive verification window took 8.119 seconds. The server then observed a level-one beacon with a beam, clear sky, an empty turtle inventory and 87 fuel left. The scripted control had higher cold-start overhead. These individual runs do not establish relative policy speed.

The [archived Docker verifier](results/fresh/grade.py) is the exact file used for the three regular-speed suites. The [current verifier](grade.py) reproduces all 105 recorded verdicts and adds support for variable-length fuel routes and randomized copper drops in the extended tunnels.

The [extension index](extra.py) reads every archived follow-up, range and calibration case. An existing live session is reusable only when the policy, family, entire starting fixture including goal, target and flexible-fuel grading rule all match. This adds 216 distinct V3 cases. Two separate GameTest servers split them evenly. Each requests 200 ticks per second, a 5 ms tick floor and 3 ms client polling. Actual tick rates depend on CPU availability. These recordings measure **coverage only**. Exclude them from regular-speed timing and scanner benchmarks.

The two additional Harbor jobs passed [108 of 108](results/fast1/extra1/test-stdout.txt) and [102 of 108](results/fast2/extra2/test-stdout.txt). Across the 318 distinct V3 cases, 308 passed. The six extension errors occurred on stairs under independently reworded instructions and paired goals. Construction and onboard runs are scored separately. Individual Java session IDs repeat across servers, so use the archive directory and session number together.

## What the policy knows

The host V3 policy uses the same calibrated weights as the autonomous trial, with reserve-aware features. It encodes the natural-language goal and chooses among 20 commands from the goal representation and current observations. The turtle reports inventory, selected slot, remaining fuel, and fresh nearby blocks and entities. The optimized scanner reads blocks and entities in one server-thread call. A read-only server snapshot supplies facing, position, dirt, crop age, bedrock and gaps in the grass floor. The fuel chest offset comes from its published starting location and current position. Repeated identical inputs terminate the episode as incomplete. There is no action repair or fallback.

The construction task compares three separate fresh turtles.

* `reference` executes a scripted control to check that the task is physically possible.
* `v3` uses the same TACT policy as all other tasks. Earlier tasks called “beacon” only required approaching a gold marker.
* `specialist` uses a separately trained, sensor-only [builder](../beacon/policy.py). The caller explicitly selects the specialist. It ignores the language goal. This is a demonstration on a known geometry.

## What is verified

The host submits a case ID, server session ID and decision trace. The [GameTest](../live/LiveBench.java) records the initial plot and turtle, pairs each requested action with its actual CC receipt and writes a final snapshot after the run. Docker checks session IDs, command arguments, observations, success, stop, budget and the actual world. The 17 standard families check protected edits, final orientation, position, fuel, selected slot, block map, crop age, chest contents, inventory totals and loose items. Vanilla copper and crop drops vary. Their expected minima follow the historical live benchmark.

Flexible fuel cases allow different turnaround points. The verifier derives the final fuel from the number of moves and coal items used. It requires one refuel if the starting fuel is below the distance to the target position, and zero otherwise.

The [construction verifier](../beacon/case.py) checks the 3×3 iron base, centered beacon, ten placements, permitted actions, empty inventory, final pose, fuel accounting and terrain. It observes 160 ticks after the final action so the vanilla beacon can activate. The beacon block entity must report a positive level, at least one beam segment and open sky. No status effect or payment is required. Docker cannot write the server ledger. The host and fixture runner are trusted benchmark code.

In the CSV, `setup_ms` covers plot reset, boot and first observation. `elapsed_ms` runs from that observation through policy decisions and turtle calls. It includes host scheduling, goal encoding on cache misses, hardware reads, file exchanges and game time. `settling_ms` separately covers the passive server interval. A stop decision incurs no turtle call. This host-assisted timing is separate from the onboard Lua measurements.

## Reproduce

Use the project’s pinned JDK, Fabric, CC, upstream TACT and Harbor [prerequisites](../README.md). The Docker daemon must be able to bind mount the repository and have `python:3.12-slim` available. Use a fresh run ID for each test. From the repository root, the following command runs and audits construction, all 102 regular cases and both 108-case extensions. It archives them under `results/demo`, `results/demo-1` and `results/demo-2`.

```sh
bash turtlebench/mc_harbor/full.sh demo
```

The autonomous onboard trial runs through a [separate Harbor task](../harbor_onboard). To control the individual host-assisted suites manually, start the regular server in one terminal.

```sh
bash turtlebench/mc_harbor/run.sh myrun start
```

In another terminal, run the requested suites in order. Each command starts a real Harbor job, including the Docker verifier. `selected` uses the first case of each of 17 families plus the second fuel-return, ore, wheat, marker and blocked cases. Run both `selected` and `remaining` to cover all 102 cases. Construction is scored separately.

```sh
bash turtlebench/mc_harbor/run.sh myrun construction
bash turtlebench/mc_harbor/run.sh myrun selected
bash turtlebench/mc_harbor/run.sh myrun remaining
bash turtlebench/mc_harbor/run.sh myrun stop
```

Wait for the first terminal to exit, then archive or validate.

```sh
bash turtlebench/mc_harbor/run.sh myrun collect
python3 -m turtlebench.mc_harbor.collect --audit turtlebench/mc_harbor/results/myrun
```

The offline audit requires Python 3.10+ only. It grades every saved run again, checks each reward, rejects empty traces and tests the response to a deactivated beacon. The runtime, generated Harbor tasks, verifier files, world and original job directories live in `deps/mc-harbor-myrun/`. The archive retains raw server records by session, the Harbor submission and verdicts, results, timestamps, hashes and GameTest report. The standard run uses `bench.jar` here. The extensions use `bench-fast.jar` with adjustable tick pacing and room for the bedrock marker 15 blocks from spawn. The [legacy launch](../live) still uses its original JAR. Set `TB_REBUILD=1` with the project Loom caches to recompile the observer.
