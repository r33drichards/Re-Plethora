# V4 and two continuations on the original Minecraft benchmark

[Open the interactive comparison](index.html) · [Scores by group, task and prompt](results/full319/summary.md) · [319 matched cases](results/full319/paired.csv) · [Changed case IDs](results/full319/comparison.json)

**Both continuations passed 308 of 319 cases (96.55%). V4 passed 305 (95.61%).** The extra three passes amount to 0.94 percentage points. Wording-only and combined produced the same action sequences on all 319 scored cases. Their first-step logits differed on at least one action by more than 0.0001 in every scored case. Fresh V4 reproduced all 319 archived action sequences and verdicts.

| Cases passed | V4 | Wording | Combined |
| --- | ---: | ---: | ---: |
| Familiar instructions | 104/104 | 104/104 | 104/104 |
| Unseen instructions | 201/215 | 204/215 | 204/215 |
| All scored cases | 305/319 | 308/319 | 308/319 |
| Average pass rate with equal weight for each instruction | 95.08% | 95.08% | 95.08% |

### Three instructions account for the change

Both continuations fixed the same six staircase cases and lost the same three V4 successes. The benchmark repeats some instructions more often than others. These are the three strings whose pass counts changed, abbreviated below. [Exact wording and all 88 instruction groups](results/full319/by_prompt.csv)

| Request | V4 | Each continuation | First difference on an example |
| --- | ---: | ---: | --- |
| Build ascending stairs | 0/6 | 6/6 | On `blind-stairs-01-stairs`, all placed a block below. The continuations moved up on step 2. V4 moved forward. |
| Build a column ahead | 2/3 | 0/3 | On `blind-column-01-column`, V4 placed a block. The continuations immediately moved forward. |
| Move one space if unobstructed and fueled | 3/3 | 2/3 | On `blind-blocked-03-blocked`, V4 moved forward. The continuations stopped. |

As a post hoc check, average the 88 within-instruction success rates with equal weight. The staircase gain of 1 cancels losses of 2/3 and 1/3. All three models passed every site for 83 of the 88 instructions. This run gives no evidence that adding these layout variations helped beyond wording alone. It covers one seed and a fixed set of goals. Keep V4 as a reference and test independently written staircase, bridge, column and movement instructions before replacing it.

### Beacon and control

All three built an active level-one beacon with 30 turtle calls plus stop. All failed the separate instruction to turn left once and leave the supplies and ground alone. V4 and combined turned, moved forward, dropped an item and stopped. Wording-only executed 43 calls and ended on a failed refuel command. Inspect the control separately in the report.

The scored V4 sessions used 4,278 turtle calls. Each continuation used 4,326. The call counts include failed calls and exclude stop. They do not measure real-time performance.

### Fuel, long runs and retained capabilities

Every checkpoint passed 36/36 fuel-reserve cases and 60/60 stress cases. All three refueled on the same 20 of those 36 reserve cases. The regular group stayed at 98/102. The reworded group stayed at 95/102, with three gains and three losses. The intent group improved from 15/18 to 18/18. The most common remaining failure family for both new models was bridges, with 7/12 passed.

## What the scores cover

Each model gets one attempt on each of the 319 [original V4 cases](../../mc_harbor/v4.py). The six groups cover beacon construction (1), regular tasks (102), reworded tasks (102), intent checks (18), fuel reserve tests (36) and stress cases (60). The turn-only instruction on the beacon hardware is a separate control. Of 960 new turtle sessions, 957 count toward the main comparison.

| Model | Checkpoint | Additional supervised training |
| --- | --- | --- |
| V4 | [Original](../../models/unified.npz) | None. This is a fresh run of the published model. |
| Wording | [wording-1901](../weights/wording-1901.npz) | New instructions on familiar sites |
| Combined | [both-1901](../weights/both-1901.npz) | New instructions on new sites |

We used the exact checkpoints from the [earlier Minecraft pilot](../live/README.md). Both continuations used the same seed, six epochs, 2,736 focused examples and 2,736 V4 replay examples per epoch. No fitting or checkpoint selection took place during this evaluation. [Training manifest](../results/training.json)

This benchmark measures how well the new models retain and extend the original capabilities. It includes 104 cases whose exact instruction occurs in V4 training and 215 whose instruction is new. The 36 additional training instructions do not occur in the benchmark. The prior [held-out study](../README.md) used a different set of tasks and varied training seeds. Its percentages are separate.

## How the turtles ran

Five Harbor jobs ran in separate Minecraft Java 1.21.1 Fabric GameTest worlds with CC:Tweaked 1.123.0. Each job contains a batch of original cases with one new physical turtle session per checkpoint and case. The [job generator](jobs.py) preserves the fixture, instruction, budget, target and allowed edits for each ID. It alternates rows of each original 159-case batch across two servers. The [agent](../live/agent.py) rotates model order between cases. It starts a new turtle after clearing the plot for each session.

* World 0 ran the beacon and turn-only control at the normal tick setting. Beacon grading waited 160 ticks for activation. The [Java records](results/full319/world-0/ledger/) include actual beacon levels.
* Worlds 1 through 4 used the original accelerated 5 ms tick setting. These runs compare correctness. Concurrent servers, client polling, CPU contention and tick acceleration make wall-clock speeds unsuitable for comparison.
* The host runs the general decision policy. Every decision gets only the instruction and current [observation](../../live_eval.py). A frozen TACT encoder supplies 512 instruction values. The 197 sensor features combine turtle block scans, detected items, inventory, fuel, selected slot, previous action and game-state information such as pose, terrain and crop maturity. Each choice becomes one primitive through [Lua](../../live/startup.lua) or a stop. The policy receives no case ID, target, task family or teacher plan.
* A Docker [verifier](../../mc_harbor/grade.py) compares each submitted trace with a read-only mount of the game server's ledger. It checks the initial state, observations, call receipts, action budget, stop, permitted edits and final state. The [collector](collect.py) requires valid Harbor trials, verifies every ledger again, checks server and checkpoint hashes, and can recompute each feature vector, logit and action.
* The paired comparison checks the exact starting input before comparing results. A gain is a pass where the reference failed. A loss is a failure where the reference passed. Case outcomes, command counts, first different decisions and per-model session numbers are available in the [CSV](results/full319/paired.csv). Session numbers restart in each world. Use both the archive and session fields to locate a ledger.

[Fresh V4 traces](results/full319/v4/combined.json) · [Wording traces](results/full319/wording/combined.json) · [Combined traces](results/full319/both/combined.json) · [Historical V4](../../mc_harbor/results/v4/combined.json)

## Reproduce

Run from the neural-accelerator directory. Python 3.12 alone can audit the archived trials and regenerate the paired report. No game or network connection is needed for these checks.

```sh
python3 -B -m unittest turtlebench.generalization.full.test_full
python3 -B -m turtlebench.generalization.full.collect full319
python3 -B -m turtlebench.generalization.full.compare full319 --check
python3 -B -m turtlebench.generalization.full.review full319
```

For the numerical replay, prepare the [CPU environment](../../README.md#regenerate-models-and-tasks).

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1 \
  deps/harbor/bin/python -B -m turtlebench.generalization.full.collect full319 --replay
```

For a fresh live run, follow the [Minecraft prerequisites](../../README.md#run-all-harbor-tasks-in-minecraft). Use disposable worlds and a new ID. The launcher creates fresh runtimes under deps, runs the jobs, stops the servers, archives evidence, replays the scores, compares checkpoints and regenerates the local HTML report. The recorded run started the five servers ahead of the jobs and used the launcher's `--active` option. The default command handles both steps.

```sh
bash turtlebench/generalization/full/run.sh repeat319
```
