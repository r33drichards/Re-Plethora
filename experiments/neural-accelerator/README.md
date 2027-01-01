# TACT on a ComputerCraft turtle

Open [index.html](index.html) in a browser after downloading this folder. It is the starting point for twenty-five offline pages, including [V26–33 on math and missing information](turtlebench/v26/index.html), [V17–25 on instruction boundaries and goals](turtlebench/v17/index.html), [the V11–16 study of spatial language](turtlebench/v11/index.html), [V10 and spatial reasoning](turtlebench/v10/index.html), [V9 and swapped clauses](turtlebench/v9/index.html), [the TurtleLab comparison](turtlebench/lab/index.html), [V8 and conditional execution](turtlebench/v8/index.html), [V7 and the sealed rules](turtlebench/v7/index.html), [V6 in Minecraft](turtlebench/v6/index.html), the [paper citation review](turtlebench/v6/citations.html), [V5 post-training and evaluation](turtlebench/v5/index.html), the [480-goal Minecraft challenge](turtlebench/contrast/index.html), the [full V4 continuation comparison](turtlebench/generalization/full/index.html), the [held-out validation curves](turtlebench/generalization/index.html), the [training browser](turtlebench/training.html) and [Minecraft results](turtlebench/unified_review/index.html). GitHub shows HTML source in its file viewer. Run the commands below from the directory containing this README.

[Live Minecraft results](turtlebench/UNIFIED.md) · [Explore raw decisions](turtlebench/unified_review/index.html) · [Run the live suite](turtlebench/README.md#run-all-harbor-tasks-in-minecraft)

A local reimplementation for an isolated Minecraft Java 1.21.1 test world. See [the run report](REPORT.md) and [the offline route viewer](evidence/telemetry.html). All controller code, weights and tokenizer files are on the floppy. The Java block exposes nine numeric operations. A separate turtle upgrade reads world blocks and entities. Neither peripheral issues turtle commands.

## TurtleBench

The [V4 general policy](turtlebench/UNIFIED.md) chooses one primitive at a time for every task, including building and activating a beacon. Compare it with two JSON emitters on the same 319 tasks in the [interactive replay](turtlebench/unified_review/index.html), or read the [reproduction guide](turtlebench/README.md). The harvest experiments below used the earlier controller.

## Repeat the harvest

Use a fresh project directory. The test fixture clears its own plot and reuses computer 42 and disk 42. Keep the fixture out of existing worlds. No player sign-in is needed for the headless Fabric GameTest.

1. Use Java 21 with a JDK on the path, Python 3.10 or later, Bash, curl and Git. The full reference checks also need NumPy, Node 22 or later and npm. The prepared floppy is included. To regenerate its content and run the standalone checks, see [test/README.md](test/README.md).
2. Run `bash test/world/fetch.sh` and `./gradlew --no-daemon clean build`. The script fetches pinned mod dependencies and extracts the public CC API for the compiler. To use the prebuilt bundle instead, skip the Gradle command and set `export REMAPPED_MOD="$PWD/jars/loom-combined.jar"` in the extracted bundle.
3. Run `bash test/world/launch.sh` and leave it running. It creates a disposable server with Fabric GameTest, copies the data to the disk backing directory before boot, and separates the test observer from the accelerator. First launch downloads the game and loader libraries. Look for `RIG READY`.
4. From another shell in the project root, run `bash test/world/stage.sh bench`, then `bash test/world/stage.sh check`, then `bash test/world/stage.sh harvest`. Wait for the corresponding `RIG ... done` before each subsequent stage. Inspect `server/world/computercraft/computer/42/` for the logs, including a possible `failed` file. The fixture's `verified` flag only tracks a completed harvest. After a successful harvest, run `bash test/world/stage.sh finish` and let the server save and exit.
5. Gather the new files in a separate directory and audit them. Run the JavaScript replay with the upstream checkout from `test/run.sh`. To reproduce the host measurements, run `python3 test/world/monitor.py SERVER_PID > server/host.csv` while the server is running.

```sh
mkdir -p repeat
cp server/{bench,check,harvest}-{before.csv,after.csv,server.tsv} repeat/
cp server/world/computercraft/computer/42/{bench.csv,projection.csv,bench.log,check.log,harvest.log,*-mount.json} repeat/
python3 test/verify.py repeat
python3 test/world/check_smoke.py repeat
python3 test/audit.py repeat
node test/replay.mjs repeat
python3 test/world/telemetry.py repeat
python3 test/world/saved_chest.py server/world repeat/harvest.log
```

## Physical setup

* Use the accelerator-only JAR, Fabric API and CC on a matching Fabric install. The observer JAR is for the fixture only. The test targets the server side. A graphical client and sensor upgrade renderer have not been tested.
* The advanced turtle at (0, 66, 0) faces south, with a diamond pickaxe on its left and the spyglass-based tree sensor on its right. The accelerator sits above it. The disk drive sits north, and the chest is immediately below. A real disk item uses the CC storage capacity component set to 8,388,608 bytes. The default server-wide floppy quota is unchanged.
* Start with an empty inventory and 4,000 fuel. The test places the vanilla configured mangrove feature eight blocks south, using feature seed 42. The seed fixes placement, but individual drops, server scheduling and loot can vary. The Lua program assumes a single isolated tree with no unrelated blocks or items. It rejects unknown plans and occupied bee nests. Do not use this routine around valuables.
* The read-only scanner returns relative offsets in world axes within 24 blocks per axis, skips air and common test terrain, and limits result counts. The turtle uses its own motion history to convert readings to dock-relative coordinates. Sensor counts enter the prompt. The model selects high-level tools once at the dock. Lua checks the plan, inspects dig targets, chooses a route, searches for items and transfers each stack. It can finish after leaving the stationary accelerator and drive.
* To run with the mounted floppy manually, use `/disk/harvest.lua` from a matching fixture. For one-shot commands use `/disk/ask.lua /disk/model "turn left"`. Execution requires an explicit `--execute` and an exact match to a supported instruction.

## Loose-item control

For an independent dedicated-server check, use a separate fresh directory for `dedicated/`. Run the Gradle build above and `python3 test/world/dedicated.py`. The script stages a separate floppy using the pickup, movement and deposit functions from the harvest file. To include the optional matched in-game baseline, run `bash test/run.sh --prepare-only` before staging. After accepting the [Minecraft EULA](https://aka.ms/MinecraftEULA) for your disposable server, set `eula=true` in its `dedicated/eula.txt` and run `python3 test/world/run_positive.py`. It binds to 127.0.0.1, places two known stacks, queries the chest before and after, and shuts down. The first test used the full schema preserved in `evidence/positive/rejected/pickup-tail.lua`. The repeat excludes mining when no tree is present. The controlled stacks are independent of the harvest yield.

## Source and builds

The original prototype ZIP was unavailable. The model port, native operations and test prompts were reconstructed from the pinned TACT engine, weights and the handoff. TACT's license is in `floppy/model/LICENSE`. Versions and input digests live in `test/results/inputs.txt` and `evidence/versions/`. The TACT, Crabcraft and wasmcraft commits are pinned in `test/run.sh`. The upgrade uses CC's published API. Classic Peripherals at `0dcd6b0bd10b9949d422a13412348bf0cb658ce4` was a registration reference. The test sensor is a custom CC upgrade, independent of Plethora.

The CC 1.123.0 runtime was built with Loom 1.20.2. Loom 1.11.8 rejected it as a build dependency. The compile-only archive therefore contains the original public API class files and just the identifying metadata. The runtime always loads the unmodified CC distribution. The first in-world run used JDK 21 and Tiny Remapper 0.11.1 directly with Loom's official mappings while Gradle completed. The separate dedicated test uses the Gradle-built mod. Both use the same sources. The bundle keeps both binaries distinct.

## Single actions and raw sensor data

Run these experiments from the project root after the build or prebuilt setup in step 2. Each uses a new GameTest world. They can reuse the server libraries after the first launch. Each stages the floppy before starting, automatically queues its test, and stops the server afterward. The two apple controls and both single-action tests add a loose apple five blocks east and two south of the dock. The apple is a test item, separate from the tree.

| Command | World directory | Purpose |
| --- | --- | --- |
| `python3 test/world/primitive.py` | `raw-run/` | TACT chooses one turtle command per inference with the right-hand sensor and accelerator. |
| `python3 test/world/primitive.py --compact` | `compact-run/` | Same actions, shorter schema and reduced observations. |
| `python3 test/world/with_drop.py` | `with-drop/` | Standard high-level controller with one loose item. |
| `python3 test/world/with_drop.py --trace` | `traced/` | Same controller with individual CC calls and both sensor returns recorded. |

Inspect `world/computercraft/computer/42/` under each run. In the primitive trial, `ok` means Lua reached the end of the program. The last row of `primitive.log` records whether the task succeeded or stopped. An unfinished tree fails GameTest and returns a nonzero exit code. Keep its logs. The investigator can reproduce the archive exports with the commands below. Work in a fresh copy because these commands replace corresponding output in `evidence/`. The JS comparisons use the pinned repo from `test/run.sh`.

```sh
bash test/world/collect_primitive.sh
bash test/world/collect_primitive.sh --compact
bash test/world/collect.sh with-drop
bash test/world/collect.sh traced
python3 test/world/check_trace.py
python3 test/world/demonstrations.py
```

The single-action launcher sets `-Dtree.mobile=true` and `-Dtree.trace=true`. The former adds all nine accelerator methods to the right-hand sensor upgrade. The Lua script calls that side directly. Default installations use the stationary accelerator. The latter flag enables writing sensor results only on a GameTest server. A scan covers loaded blocks up to 24 cells on each axis. It omits the turtle itself, air, grass blocks, dirt and bedrock. The entity sensor gives floored block positions, entity types and any dropped stack names and counts. Both use world-axis offsets from the turtle. The original frames, including empty reads, are in `sensors.jsonl`. The test records no external logins or player inputs.

The primary run predates the optional mobile upgrade. Its exact fixture is in `evidence/versions/MangroveTest.java` and its accelerator sources match `evidence/versions/with-drop/accelerator/`. The second fixture adds the optional control item. Current code supports all three modes. The launchers split the remapped JAR each time. Use only the main mod for a regular development install. All tests assume this disposable fixture.

## Offline training and raw records

Use Node 24 with `Math.f16round` and the pinned upstream checkout from `bash test/run.sh --prepare-only`. The two experiments below use the archived logs. They regenerate `evidence/tuning/` and keep the model and floppy unchanged.

```sh
node test/tune-demo.mjs evidence/traced/commands.jsonl
node test/tune-check.mjs
```

The optimizer learns from the first real `forward()` only. It applies the resulting gain differences in memory. The other six prompts probe instruction following under the same schema. The last two include the original sensor text. Read the report before using these results.

* Open `evidence/comparison/index.html` in a local browser to compare both primitive experiments. No web server or network is required. Download the individual original log files there, or open the JSON Lines files in `primitive/` and `compact/` under `evidence/`.
* For the full logged delivery use `evidence/traced/commands.jsonl` and `sensors.jsonl`. The command log covers the actual movement, turn, inspection, dig, suction, slot and drop calls. Inventory and fuel getters are excluded. The JSON Lines logs use UTC milliseconds. Converted CSV times in this directory are relative to program start. Call positions in the CSV are computed from successful motions and checked against the movement log. Sensor origins are world coordinates and rows are offsets from those origins.
* In `demonstrations.jsonl`, line references start at 1. Read `features.sensors.*.line` from the traced sensor file and `features.prior_action_lines` from the command file. `command_line` points to the target action. Keep the current action, file indices, timing of the target and all later records out of model inputs. The last two primitive actions can be reconstructed from the earlier lines. The trace has no fresh full inventory snapshot for every action. Complete scans and observations were never fabricated for missing steps.
* `test/world/check_trace.py` verifies the action sequence, pose, sensor origins, block totals, entity counts and deposit count. `test/world/demonstrations.py` verifies that the primitive and traced runs started with identical sensor data. Neither script is part of in-game decision making.
