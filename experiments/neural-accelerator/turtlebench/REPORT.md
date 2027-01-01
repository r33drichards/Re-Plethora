# TurtleBench results

This page documents an earlier comparison. The [V4 evaluation](UNIFIED.md) includes beacon construction in the general model’s score.

[Live Minecraft results](REAL-MINECRAFT.md) · [Explore raw decisions](report/index.html) · [Run the live suite](README.md#run-all-harbor-tasks-in-minecraft)

**A CC:Tweaked turtle running V3 onboard mined 12 iron ore blocks in 67.129 seconds.** It started with 11 fuel, reached a chest eight blocks behind its start with one fuel left, retrieved one coal, refueled and finished the tunnel. The final inventory held 12 raw iron. The chest was empty, the bedrock and nearby barrel were intact, and no items were loose.

[Replay the run](results/view.html) · [Step-by-step CSV](onboard/evidence-final/actions.csv) · [Raw decisions and scores](onboard/evidence-final/onboard.jsonl) · [Raw sensor frames](onboard/evidence-final/sensors.jsonl) · [Independent audit](onboard/evidence-final/summary.json) · [Reproduction guide](README.md)

## What the turtle was told

> Mine the ore straight ahead to bedrock. Stop in the last cleared block. There is a fuel chest behind you.

The goal was 45 TACT input tokens. There were no step numbers, coordinates, refueling instructions or route commands in that goal. Without the detour the turtle could make only 11 of the 12 moves. The [naive control](results/fuel-sweep.csv) mined the final block and then failed to enter the cell in simulation.

The real trial used Java Minecraft 1.21.1, Fabric GameTest, CC:Tweaked 1.123.0 and a custom mobile numerical accelerator with a block and entity scanner. The turtle faced north and carried a diamond pickaxe. An 8 MiB disk held the model and goal. Lua bound the instruction once, retained the policy in memory and made 43 of its 47 decisions away from the drive. The server built the plot and observed the robot. It sent no actions during the run.

| Time from Lua startup | Observed event | Fuel |
|---:|---|---:|
| 6.385 s | Dug the first ore block | 11 |
| 16.874 s | Entered the first cleared cell | 10 |
| 22.795 s | Completed nine backward moves and reached the chest | 1 |
| 25.294 s | Pulled one coal from below into slot 2 | 1 |
| 27.003 s | Burned that coal | 81 |
| 38.293 s | Returned to the first cleared cell in slot 1 | 72 |
| 40.292 s | Resumed digging | 72 |
| 66.275 s | Entered the last cleared cell | 61 |
| 67.129 s | Predicted stop | 61 |

The 46 successful calls were 12 digs, 21 forward moves, nine backward moves, two slot selections, one suction and one refuel. Fuel balances exactly as 11 + 80 − 30 = 61. The independent observer tracked the start-relative finish at `[0, 0, -12]` facing north. All 15 audit checks passed.

### What the model sees

The instruction is embedded once as a 512-value vector by the frozen TACT encoder. A new, trained 96,292-parameter classifier reads that vector and 146 binary features on each turn. The output is the highest scoring of 20 primitive labels, including stop. The goal is the only free-form text consumed by this classifier. It receives no reference plan, task ID, verifier state, unlimited history or external planner. It uses the preceding action and sensor-derived features. A guard can refuse unsafe commands in the mining fixture. It never replaces them.

For example, just before the first backward move the offset to the chest was `[0,-1,9]`. The turtle had 10 fuel. The controller explicitly computes a one-unit reserve after the nine required horizontal moves, as well as whether fuel covers the visible distance to bedrock. The network learns what to do with these comparisons. It does not independently discover the fuel arithmetic. The first two slots, inventory emptiness, local block categories, crop maturity, loose-item positions, vertical position and marker directions also contribute. The full raw scans contain more information than these features expose.

The scanner operates within 24 blocks per axis. A test-specific version reports bedrock at world Y ≥ 66. One chest is visible and the controller treats it as the fuel chest. It uses odometry, the known initial heading and a fresh floor inspection. An unseen endpoint, multiple chests, other floors, bends and obstructions on the return path are outside this fuel test.

### Timing

| Autonomous trial | Goal | Elapsed | Evidence |
|---|---|---:|---|
| V1 with distance input | Original detailed instruction | 51.333 s | [Audit](onboard/evidence/summary.json) |
| V2 | New detailed instruction | 69.594 s | [Audit](onboard/evidence-second/summary.json) |
| V2 | Short instruction above | 63.985 s | [Audit](onboard/evidence-terse/summary.json) |
| V3 | Short instruction above | 67.129 s | [Audit](onboard/evidence-final/summary.json) |

These are single wall-clock runs on the same plot with variable system load. Each clock starts at Lua startup and excludes launching Java, creating the world and booting the computer. Treat the differences as individual observations under different server loads. V3 spent 3.148 s encoding the instruction, 58.111 s on sensing and scheduling including floor inspections, 0.590 s scoring actions and 4.079 s in direct command calls. Setup and logging account for the remainder. Reducing redundant scans is the clearest next timing experiment.

## What Harbor measured

The suite covers tunneling, selective mining, repairs, columns, bridges, stairs, cutting trunks, taking timber to a chest, wheat, carrots, pickup, delivery, refueling from inventory, fuel-chest detours, navigation, sorting and blocked movement. Each of the 17 tasks bundles six worlds. The 102 reference trajectories passed. Harbor ran the agent locally and launched Docker verifiers that independently replayed the submitted command sequences. These are deterministic simulations of a subset of ComputerCraft.

| First comparison | Completed / 102 | First command matched the reference / 102 |
|---|---:|---:|
| Frozen TACT restricted to legal action syntax | 0 | 0 |
| Prior single-example gain adjustment | 0 | 0 |
| Trained linear head on frozen decoder features | 30 | 57 |
| V1 without the goal vector | 41 | 75 |
| V1 with the goal and sensor features | 76 | 93 |

[First comparison](results/scores.csv) · [By family](results/by-family.csv) · [All submitted commands](results/by-episode.csv)

Output syntax alone did not solve the problem. The two frozen-decoder baselines never emitted stop. V1 finished 66/68 cases using training phrasing and only 10/34 with a third wording. V1 used a fixed threshold of 40 for estimating whether the route could be completed without taking fuel. Replacing those two bits with a comparison against the visible remaining tunnel length improved the fixed tunnel from 6/12 to 12/12 and the four additional layouts from 16/24 to 24/24, with unchanged weights. [Fuel ablation](results/range.csv)

### Training and follow-up tests

All three action heads use the original TACT encoder. The trainings used synthetic demonstrations generated by the task logic. No public turtle programs were used as weight-training examples. The base decoder, linear probe and classifier differ in representation and supervision, so their differences cannot be attributed solely to weight updates.

- **V1** used 612 demonstration trajectories from 601 distinct starting fixtures, 2,806 decisions and two wordings per family. Model selection used 136 development worlds with teacher-forced observations. Training faces south and west, development faces east, and main evaluation faces north. The 192-episode linear probe excluded fuel-return and used 594 teacher decisions.
- **V2** used 936 trajectories, 3,922 decisions and six wordings per family. It added scenarios where different instructions apply to the same scene, examples starting at zero fuel, longer tunnels and noise or omission of the goal vector during training. It learned to use charcoal at zero fuel, but regressed badly on fuel margins.
- **V3** continued from V2 for ten epochs with the earlier examples and 80 more fuel trajectories. The additional demonstrations used chest distances of two to six blocks. Together the 1,016 trajectories produced 5,832 teacher decisions and 34,992 labeled pairs after wording expansion. The portable action head takes 387,224 bytes. The [Cobalt parity test](portable/parity-v3.json) reproduced all 240 Python decisions on cached instruction vectors and fixed observations.

| Harbor comparison with distance input | V1 | V2 | V3 | V2 with goal removed |
|---|---:|---:|---:|---:|
| Original 102 cases revisited | 76 | 98 | **98** | 81 |
| Independently reworded, same 102 worlds | 53 | 96 | **99** | 81 |
| Two goals per identical scene, 36 runs | 11 | 30 | **33** | 12 |
| Both goals solved on the same scene, 18 pairs | 5 | 12 | **15** | 0 |
| Earlier fuel tests, 36 runs | 36 | 18 | **36** | 22 |
| Fresh fuel layouts, 60 runs | 45 | 45 | **60** | 30 |

[Group counts](results/followup.csv) · [Case-level results, prompts and commands](results/followup-by-episode.csv) · [New instructions](paraphrases.json)

The high sensor-only score shows that the initial scene often gives away the task. The paired-goal test gives stronger evidence of instruction use. A turtle had to choose between tunneling and taking only the front ore, building stairs and building a bridge, or remaining by the last log and coming down to unload. The no-goal V2 control could never solve both goals for one starting state.

The groups overlap and should not be added together. The 34 independently drafted strings were held out from V2 training. V3 was trained after the V2 diagnostics, so its original and reworded scores are repeat measurements. Its six fresh fuel layouts used 7–10 blocks of chest distance, 10–14 blocks of ore, two headings, three ore types and ten starting fuel levels per layout. All 18 insufficient-fuel cases required exactly one coal and all 42 sufficient-fuel cases required zero. These are controlled straight tunnels with visible endpoints. The six layouts and ten fuel values per layout are not 60 independent real-world missions.

## Remaining failure modes

V3 failed two bridge and two tree cases in the original set. It built stairs in place of a level bridge and returned downward after a goal that required staying beside the top log. Three reworded stair cases also failed. The first V1 host-assisted run stopped with charcoal available at zero fuel. V2 corrected this on the same plot. A small suite, familiar world geometry and one-action output constraints all limit the conclusions. The trunk tasks are short vertical fixtures. The earlier full mangrove harvest used a separate Lua controller and cannot be counted as a success for this policy.

## Real-world checks and evidence

V1 passed 21/22 selected cases. V2 and V3 each passed 22/22. All three versions used the same 22 starting fixtures, with a fresh turtle for each trial. V3's sufficient-fuel control made 12 forward moves, left the coal in its chest and finished with 68 of the starting 80 fuel. The controller took 22.057 seconds in that control.

In the live eight-block fuel detour the V3 host controller took 76.490 seconds, including inter-process communication after the initial scan. The [host-assisted trials](results/minecraft.csv) use fresh Minecraft observations after every call. Python runs the head and passes a single primitive to the CC computer. The tests cover the first case of each family plus five controls, all with familiar wording. The server supplies pose, terrain and crop age that the original scanner omits, and the fuel supply location comes from the fixture. Grading checks the final world, pose, slot, remaining fuel, chest tallies, loose entities and inventory, with minimum counts where yields vary. These are integration checks and should be read separately from autonomous Lua results.

In simulation, failed commands, missing stops, out-of-budget runs, unauthorized edits and mismatched final states fail. The original six fuel worlds require the demonstrated residual fuel. The broader fuel diagnostics allow different safe turnarounds, recompute fuel from movements and reject unnecessary refueling. The scripted grader targets and simulator share the same world semantics. The in-game snapshots provide an independent check on that approximation.

The [catalog](research/README.md) contains 63 source observations across 49 files in 29 public repositories, including CC:Tweaked's [official turtle GameTests](https://github.com/cc-tweaked/CC-Tweaked/blob/ff0d0c8e49a93925d50441c2e369dc1c46a9e36d/projects/common/src/testMod/kotlin/dan200/computercraft/gametest/Turtle_Test.kt). It links to exact revisions and separates tested behaviors from candidate extensions.
