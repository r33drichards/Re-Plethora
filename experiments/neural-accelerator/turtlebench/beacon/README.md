# Build and activate a beacon

This page documents an earlier comparison. The [V4 evaluation](../UNIFIED.md) includes beacon construction in the general model’s score.

Build a solid 3 × 3 iron platform and put a beacon on its center tile. Leave the column above it open to the sky. Park one block south and one above the beacon, facing south, then stop.

This is a construction task. The existing TurtleBench family named `beacon` tests navigation to a gold marker.

## Reproduce the setup

Set an advanced turtle on flat grass in an empty, loaded area. Face it north at the southwest corner of the intended footprint. Leave three layers clear from the turtle’s height up. The full column above the center must remain clear. Give it 100 fuel units, select slot 1, and leave slots 3 through 16 empty.

| Slot | Item | Count |
| --- | --- | ---: |
| 1 | Iron block | 9 |
| 2 | Beacon | 1 |

Coordinates are relative to the turtle’s starting block. The iron layer fills X = 0 to 2, Y = 0, Z = −2 to 0. The beacon center is (1, 1, −1). The final turtle position is (1, 2, 0). The floor at Y = −1 stays intact.

## Run the real Harbor task

Use the project’s existing Java 21, Fabric, CC:Tweaked, sensor, Harbor and Docker setup. From the repository root, pick a fresh run ID and start the disposable Minecraft GameTest in one terminal.

```sh
bash turtlebench/mc_harbor/run.sh beacon01 start
```

In another terminal, use the same ID.

```sh
bash turtlebench/mc_harbor/run.sh beacon01 construction
bash turtlebench/mc_harbor/run.sh beacon01 stop
```

The job starts a fresh turtle for each profile. The host supplies one primitive at a time. Lua executes each call in Minecraft. The Java observer records the actual initial world, CC receipts and final world independently. See `deps/mc-harbor-beacon01/ledger/` and `deps/mc-harbor-beacon01/jobs/construction/`. The verifier reads the ledger through a read-only mount.

| Profile | How it chooses commands |
| --- | --- |
| `reference` | Scripted feasibility control in [case.py](case.py). It zigzags over the footprint, places the beacon and moves clear. |
| `v3` | Existing TACT model with the calibrated sensor head. It receives the goal and observations. |
| `specialist` | Separate sensor-only network trained for this one building routine. It ignores the text. |

The two learned profiles receive no reference actions. Their decisions run on the host. A stop is a policy decision with no turtle call. Build time excludes setup and the final passive wait. The server waits 160 game ticks after the last action to let Minecraft update the beacon, nominally eight seconds at 20 ticks per second.

### Recorded Harbor run

The Minecraft 1.21.1 server ran all three profiles on fresh CC:Tweaked turtles. Harbor returned rewards of 1 for the reference, 0 for V3 and 1 for the specialist.

| Profile | Session | CC calls | Setup | Decision loop | Passive wait | Result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Reference | 101 | 30 | 3.487 s | 31.394 s | 8.313 s | Activated |
| V3 | 102 | 0 | 0.918 s | 0.290 s | 9.147 s | Stopped immediately |
| Specialist | 103 | 30 | 1.003 s | 12.151 s | 8.119 s | Activated |

The two successful runs took the same route. Each finished with nine iron blocks, one beacon, level 1, one beam segment, visible sky, 87 fuel and an empty inventory. The specialist took 20.270 s from its first observation through the final activation check. Each profile ran once under variable server load. These timings cannot establish a speed advantage.

### What counts as a pass

* Finish within 48 decisions with one final stop. Every real call must succeed. Only movement, turns, slot selection and placement are permitted.
* Make ten placements. Match the entire observed plot against the nine iron tiles and center beacon, with no terrain damage, loose items or remaining inventory. Match the required parking pose. Remaining fuel must equal starting fuel minus successful moves.
* The actual Minecraft beacon block entity must have at least one level and at least one beam segment. The server must report visible sky above it. This tests activation without purchasing a status effect.

## Optional standalone turtle program

Copy only [build_beacon.lua](build_beacon.lua) and [builder.bin](builder.bin) into the same directory on a turtle or floppy. This is a separate program from the mining disk. Prepare the empty site exactly as above and run `build_beacon` from that directory. Do not restart mid-build. The starting heading and clear site are manual assumptions. Stop and reset the site if a call fails.

The Lua runner evaluates the small specialist on the turtle. It reads inventory, tracks successful movements, checks blocks with `inspectDown` and uses the project’s `tree_sensor` if equipped. With plain CC it remembers its own verified placements for nearby tiles. This fallback assumes nobody changes the cleared work area during construction. The program refuses to dig, drop, leave the footprint or continue after an unsuccessful action. Verify beam activation visually after 160 ticks.

Both Lua modes were checked offline using standalone Cobalt and replayed observations with stubbed CC calls. Across 62 decisions, both runs matched the Python specialist, with maximum reported probability difference below 0.000001. The real Harbor runs use the host policies described above.

## Scope of learning

[train.py](train.py) generates 108 synthetic teacher demonstrations on gold, diamond and emerald platforms facing west, east and south. Each starts with one or two preinstalled tiles. The 3,156 decisions reduce to 156 distinct feature and action pairs. A 72-input network with 48 ReLU units and 20 output scores learned all 156. It sees relative odometry, height, nearby blocks below it, item categories, selected slot and previous action. It has no step counter or waypoint list.

The north-facing empty iron site was held out as a whole. Rotating observations into the turtle’s frame and grouping minerals makes all 31 local feature vectors in its reference trajectory recur in training. The demonstration tests execution of a learned routine. It gives no evidence that the specialist can interpret a new instruction or handle unfamiliar local states.

To check the shipped weights and the optional Lua program from the project root, run the following commands. The Cobalt test uses the existing JDK and Cobalt 0.7.3 jar.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
deps/harbor/bin/python -m turtlebench.beacon.audit
deps/harbor/bin/python -m turtlebench.beacon.check_lua
```

To regenerate the specialist and binary, run `deps/harbor/bin/python -m turtlebench.beacon.train` followed by `deps/harbor/bin/python -m turtlebench.beacon.export`. These commands overwrite the specialist artifacts. They leave TACT and the existing V3 head untouched.
