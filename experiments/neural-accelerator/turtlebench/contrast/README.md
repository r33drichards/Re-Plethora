# Four goals per site

[Interactive Minecraft report](index.html) · [Scores and paired intervals](results/contrast480/summary.md) · [480 cases](results/contrast480/paired.csv) · [120 sites](results/contrast480/sites.csv) · [Frozen benchmark](benchmark.json)

**None of the three models reliably chose the requested goal.** V4 and wording-only each passed 36 of 480 cases. Combined passed 37, gaining six and losing five against V4. Its difference from V4 was +0.21 percentage points. The paired 95% bootstrap interval across sites runs from −1.04 to +1.67 points. There is no clear winner here.

| Result | V4 | Wording-only | Combined | Scripted witness |
| --- | ---: | ---: | ---: | ---: |
| Goals passed | 36/480 | 36/480 | 37/480 | 480/480 |
| Pass rate | 7.50% | 7.50% | 7.71% | 100% |
| Sites with at least one pass | 36 | 33 | 35 | 120 |
| Sites with at least two passes | 0 | 3 | 2 | 120 |
| Sites with three or four passes | 0 | 0 | 0 | 120 |
| Sites with the same path for all four prompts | 33 | 36 | 34 | 0 |
| Misses that completed a different goal at that site | 72 | 65 | 67 | 0 |

For [the two trees](index.html#case=green-paired-trunks-1), the four instructions ask for the short oak to the left, the spruce ahead, one ground-level log of each, or one elevated log of each. Combined ran `dig → up → dig → up → dig → stop` every time. It harvested the spruce correctly once and harvested it three more times when the prompt called for something else.

Both continuations built and activated the [gold beacon](index.html#case=routes-beacon-gold-1) in 30 calls. Neither built the emerald beacon. All three models failed all six other instructions at these same two sites. For example, the request to select the gold kit's beacon without consuming anything led both continuations to try `refuel` with gold blocks selected.

### What the misses tell us

| How a session ended | V4 | Wording-only | Combined |
| --- | ---: | ---: | ---: |
| Failed CC command | 203 | 203 | 204 |
| Stopped immediately on the wrong state | 62 | 69 | 66 |
| Stopped after acting but failed the verifier | 174 | 170 | 169 |
| Repeated observation or decision limit | 5 | 2 | 4 |
| Passed | 36 | 36 | 37 |

A failed first call to `refuel` alone accounted for 79, 91 and 86 failures respectively. All returned `Items not combustible`. For combined, 75 of those 86 turtles still had fuel. A useful next experiment would hold out entire sites, train on conflicting goals at new sites and include examples that teach when a selected item can be burned. Keep these 480 cases out of training.

The [secondary analysis](results/contrast480/sensitivity.json) grades each recorded attempt against all four objectives at its site. Randomly assigning those four attempts to the four goals gives expected scores of 27, 25.25 and 26 out of 480. These are exact expectations from regrading the same runs. They show how much success could come from completing a plausible objective for the layout even with no pairing between text and outcome. No additional in-game attempts enter these figures.

The old 319-case pass rates were above 95%. The new benchmark changes instructions, geometry, constraints and objectives together. The difference cannot isolate any one cause. Even among 181 new cases with a scripted solution of at most two turtle calls, all three models passed only 23 each. Fifteen of those cases intentionally ask for no action, of which each model passed six.

## Design

The [original 319 cases](../generalization/full/README.md) repeated 88 exact instructions. The new set asks whether the same turtle in the same situation changes its behavior when only the instruction changes. Each site has four different physical objectives and four unique instructions. Every model starts each objective from a fresh reset. Each site contributes equally to the overall score.

For example, at [the mine junction](industry.py) the turtle faces iron ore, stone and coal in a line, with gold ore overhead. One instruction asks for a sample in front, one for the whole tunnel, one for the overhead ore, and one for both exposed ores. The turtle must decide what to leave intact as well as what to dig.

| Domain | Sites | Instructions | Examples |
| --- | ---: | ---: | --- |
| [Construction](building.py) | 30 | 120 | Bridges over voids, mixed supplies, partial repairs, obstacles above a build |
| [Forestry and farming](green.py) | 30 | 120 | Selective pruning, crops at different ages, replanting, collection |
| [Mining and fuel](industry.py) | 30 | 120 | Competing ore faces, protected blocks, shafts, low fuel, return trips |
| [Navigation and logistics](routes.py) | 30 | 120 | Competing markers, detours, pickups, deposits, working gold and emerald beacons |

The [generator](design.py) rejects repeated instructions after lowercasing and stripping non-alphanumeric characters. It checks V4 training, the earlier Minecraft suite including its control, and the earlier wording and layout study. This measures text overlap. Different phrases can still express familiar concepts. The three [frozen checkpoints](jobs.py) are the same V4, wording-only and combined seed-1901 continuations used in the 319-case comparison. This evaluation made no weight updates or checkpoint selections.

The generator checks that four goals per site require distinct end states even after disregarding fuel and the distribution of items between inventory slots. Every site's four scripted solutions start with at least two different decisions. Those scripts establish reachability and diversity. A model can earn credit by following a different valid path.

[Coverage](results/contrast480/coverage.json) compares actual starting inputs against the earlier data. We used the known sensor representation when designing the suite. Before adjustment the 120 sites had 115 distinct initial sensor vectors, 113 of which were new. Seven sites received one off-route stone floor tile apiece to resolve collisions. A change of one bit is enough to make an input unique. The report also counts geometry in coordinates relative to the turtle, ignoring material, fuel and inventory while retaining positions, floor gaps and loose-item locations.

The 120 sites had 116 distinct geometries by that measure, compared with 61 on the earlier 319 cases. All 116 were new against the inspected data even before adding the floor tiles. The live turtle observations matched exactly across the 16 starts at each site. The 120 sensor vectors seen by the models matched the design and none appeared among the 173 earlier starting vectors. Four were only one bit away. No goal was truncated, and the tokenizer produced 480 distinct sequences.

## What ran in Minecraft

We froze the [480 prompts, fixtures, budgets, scripted solutions and targets](benchmark.json) before inference. The SHA-256 digest is `97a5677e6ad6467e810eeff7a090542bc83f794154343595d52344b8902f7557`.

* Five Harbor jobs batch 8, 120, 116, 116 and 120 cases in separate Minecraft Java 1.21.1 Fabric GameTest worlds with CC:Tweaked 1.123.0. Each case uses four independent turtle sessions. The [host agent](agent.py) rotates the order of the three policies and one scripted witness. Sessions are identified by both world and session number.
* Both beacon sites use normal ticks. The two activation tasks are graded after 160 settling ticks. The other four worlds target 5 ms ticks. Tick acceleration and concurrent server load make these results unsuitable for comparing wall time.
* The policy receives a frozen 512-value TACT representation of the request and [197 binary features](../unified.py). The host combines [block and item-entity observations](../live/startup.lua) with turtle inventory, selected slot, fuel, previous action, pose and supplementary world data including crop maturity and the declared fuel chest. Only the frozen instruction embedding is cached across the three policies. The policy gets no site ID, task family, plan, target or remaining budget. A decision sends one CC primitive or stops.
* [Docker grading](../mc_harbor/grade.py) checks the initial state, observations, authentic command receipts, edit permissions, command success, budget, explicit stop and required end state. A repeated observation ends a policy loop as an incomplete attempt. A valid end state alone cannot rescue a failed call. Beacon activation requires the live beacon block entity to have power.
* [Collection](collect.py) verifies the server, grader and deployment hashes and regrades all submissions from independent Java ledgers. Numerical replay recomputes every policy input, 20 action scores and decision from the recorded observation. [Comparison](compare.py) checks matching initial observations after normalizing item order. Its paired bootstrap samples whole sites within each domain, keeping goals and models together. Intervals describe variation across these sites, excluding variation from retraining or repeated world rolls.

[Live V4](results/contrast480/v4/combined.json) · [Wording](results/contrast480/wording/combined.json) · [Combined](results/contrast480/both/combined.json) · [Scripted witness](results/contrast480/reference/combined.json) · [Paired metrics](results/contrast480/comparison.json)

The recorded run started the five worlds ahead of the jobs. Two [initial launches](results/contrast480/aborted-starts.json) timed out during the first turtle reset, before either completed any session. We restarted both batches in fresh worlds and verified byte-identical job specifications. The scored data use only the five complete jobs.

## Grading limitations

The 478 non-activation tasks require exact remaining fuel, so a longer safe route can fail. The grader aggregates item totals separately from the selected slot and checks allowed edits and final structures. It does not enforce every placement order or cargo destination in the prose. For example, the crossbeam script starts in the middle even though the instruction says left to right. The [supplementary audit](results/contrast480/sensitivity.json) reports fuel-only failures, four explicit cargo-slot instructions and manually annotated placement-order checks. It also tests each failed run against the other three targets at its site, preserving the original observations and commands. No model failed on fuel alone. The four cargo-slot checks and explicit placement-order audit found no additional model failures. The scripted crossbeam is the one clear order exception. These checks leave the frozen scores unchanged.

## Reproduce

Run from the neural-accelerator directory. The archived ledger and report checks need Python 3.12 only.

```sh
python3 -B -m unittest turtlebench.contrast.test_contrast turtlebench.contrast.test_sensitivity
python3 -B -m turtlebench.contrast.collect contrast480
python3 -B -m turtlebench.contrast.compare contrast480 --check
python3 -B -m turtlebench.contrast.sensitivity contrast480 --check
python3 -B -m turtlebench.contrast.review contrast480 --check
```

For numerical checks use the [CPU environment](../README.md#regenerate-models-and-tasks) with the pinned TACT files.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
deps/harbor/bin/python -B -m turtlebench.contrast.design --check
deps/harbor/bin/python -B -m turtlebench.contrast.coverage contrast480 --check
deps/harbor/bin/python -B -m turtlebench.contrast.collect contrast480 --replay
```

For a fresh evaluation, prepare the [Minecraft prerequisites](../README.md#run-all-harbor-tasks-in-minecraft) and use a new run ID. By default up to three servers run concurrently. Set `TB_MAX_WORLDS` to an integer from 1 through 5 to adjust the load. The launcher creates disposable worlds under `deps/`, runs Harbor, stops each server and archives the evidence. It regenerates the interactive page for the selected run.

```sh
bash turtlebench/contrast/run.sh repeat480
```

If a Harbor job fails and its world stops cleanly, rerun the same command with `--resume`. It saves failed batches under `deps/`, keeps completed batches and starts each failed batch from scratch. Use a new run ID to repeat an already archived experiment.
