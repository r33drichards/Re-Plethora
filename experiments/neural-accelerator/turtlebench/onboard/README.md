# Onboard fuel-return test

For the recommended **V3** run with only the mining goal and a mention of the chest, see the [final audit](evidence-final/summary.json), [command timeline](evidence-final/actions.csv) and [deployment instructions](../README.md). It took 67.129 seconds from Lua startup to the stop decision. The initial V1 trial below used more detailed wording.

The [recorded run](evidence/summary.json) passed all 15 checks on a CC:Tweaked turtle in Minecraft 1.21.1. This is one trial of `scenes.make("fuel-return", "test", 0)`. The turtle started facing north with 11 fuel, 12 iron ore blocks ahead, and one coal in a chest eight blocks behind it under the floor.

> Mine straight through the ore to bedrock. There is a fuel chest behind you below the floor with one coal. Return for fuel before you get stranded, then resume mining. Finish in the last cleared cell.

It mined and entered the first cell, backed up nine blocks and reached the chest with one unit of fuel. It selected slot 2, took the coal, refueled to 81, selected slot 1, and returned to mining. The turtle stopped at relative coordinates `[0, 0, -12]`, facing north with 12 raw iron and 61 fuel. The chest was empty and the bedrock and nearby barrel remained intact. No items were loose.

## What ran on the turtle

The left disk drive exposed an 8 MiB floppy containing the instruction, frozen TACT weights and tokenizer, Lua inference code and a learned action head. The turtle had a diamond pickaxe on the left and a combined sensor and numerical accelerator on the right. Its local [startup script](startup.lua) encoded the 75-token goal once at the dock. It kept the resulting instruction representation and the adapter in memory for the trip. Of 47 decisions, 43 occurred with the disk disconnected.

For every decision the turtle scanned blocks and entities and inspected the floor. The adapter used 146 binary features derived from observations, odometry, inventory, fuel and the preceding action. Reserve-aware features compare fuel to chest distance and the observed distance to the last cell before bedrock. A [scanner variant](evidence/TreeSensorUpgrade.java) exposes bedrock at world Y ≥ 66. The adapter combines the features with the cached 512-value instruction representation and scores 20 actions. Each choice matched the highest logit. The guard can stop the trial on unsafe or unsuccessful actions. It never substitutes an action. All 46 turtle commands succeeded, followed by the model's stop decision.

The host prepares the fixture, starts the turtle and independently observes game state. The deployment contains no reference actions or target state. Inference does not use network services or a host controller. The server log includes a Minecraft authentication key lookup failure during initialization, before the test.

## Timing

The Lua startup clock excludes Java launch, world creation and boot. These are wall-clock measurements on this server. Sensor timings include game scheduling and the floor inspection.

| Interval | Seconds |
| --- | ---: |
| Startup through predicted stop | 51.333 |
| Startup through goal binding | 2.827 |
| Encoder binding alone | 2.584 |
| Control loop through stop | 48.503 |
| Total sensing time | 42.838 |
| Total adapter prediction time | 0.376 |
| Total command time | 4.947 |
| Independent server observation interval | 52.012 |

## Audit and rerun

From the repository root, audit the archived records offline with Python 3.10 or newer.

```sh
python3 -B turtlebench/onboard/verify.py
```

[onboard.jsonl](evidence/onboard.jsonl) includes input IDs, observations, features, logits, actions, results and timestamps. [sensors.jsonl](evidence/sensors.jsonl) records raw server-side scan pairs. [state.tsv](evidence/state.tsv) tracks independent turtle state changes. The verifier compares these with [before](evidence/before.json) and [after](evidence/after.json) snapshots, the [fixture](evidence/fixture.json), [expected state](evidence/expected.json) and [GameTest log](evidence/server.log). The [payload manifest](evidence/payload.json) and [build hashes](evidence/build-hashes.txt) identify the files used.

A new trial requires this workspace's cached Minecraft server in `server/`, Fabric launcher and test mods in `deps/`, JDK 21 and the deployment files in `floppy/` and `turtlebench/portable/`. Pick a fresh run name for each disposable world.

```sh
export TB_RUN=repeat01
bash turtlebench/onboard/launch.sh
python3 -B turtlebench/onboard/verify.py --collect
```

The process exits on GameTest completion. The runtime is under `deps/tb-onboard/runs/$TB_RUN` and the archive under `turtlebench/onboard/evidence-$TB_RUN`. To try another compatible 387,224-byte TBHEAD01 head or a different instruction, set `TB_HEAD` or `TB_GOAL_FILE` to the file path before launching. The physical fixture and expected state remain fixed, including the exact 61-fuel target. Set `TB_REBUILD=1` to recompile both custom mods using the cached Loom mappings, Tiny Remapper and CC APIs instead of the archived jars.
