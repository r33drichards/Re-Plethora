# V5 · Different work orders for the same turtle

[Interactive review](index.html) · [In-game results](results/post799/summary.md) · [Original 319](results/post799/original.csv) · [Held-out 480](results/post799/contrast.csv) · [Checkpoint](policy.npz) · [Training curve](training.json)

## Minecraft results

V5 improved on the harder four-goal challenge and lost substantially more ground on the original suite. **Wording and Combined remain tied for best on the original tasks.** V5 is an experimental checkpoint. These are fresh Harbor runs for V5 and archived Minecraft runs for the three earlier policies.

| Suite | V4 | Wording | Combined | V5 | Change from V4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original 319 | 305 | 308 | 308 | **251 (78.7%)** | −54 |
| Held-out 480 | 36 | 36 | 37 | **53 (11.0%)** | +17 |

On the 480, V5 gained 29 cases and lost 12 against V4. The increase was 3.54 percentage points. A paired bootstrap over the 120 sites gives a 95% interval of +1.04 to +6.04 points. This measures variation across sites for the recorded runs. These results cover one training seed and cannot separate the effects of the new examples, precondition loss and other training choices.

* **Feasible actions.** Attempts ending in a rejected command fell from 203 to 81. Opening refuel failures fell from 79 to zero. V5 completed only five of those 79 requests. More often it made valid calls and stopped short of the goal. In 61 failed attempts the turtle satisfied another request at that site. On the original fuel stress tests it passed 41/60. Burning coal when the starting tank was already sufficient cost it 16 passes.
* **Different goals.** V5 solved two requests at seven sites, one at 39 and none at 74. No model solved three or four at any one site. At `routes-dogleg`, V5 completed the requested turn toward the gold marker and the separate one-step task. On the other two requests, it repeated one of those same routes.
* **Rewording.** All four policies passed the 104 original cases with exact V4 training text. On the other 215, V5 passed 147 and V4 passed 201. In the more controlled comparison of 68 pairs with identical setup and target, V5 passed 68 familiar versions and 45 rewrites. V4 passed 68 and 63. For `test-timber-00` and its rewrite the turtle dug twice, returned and unloaded. On the rewrite it kept going after delivery and failed a subsequent dig. Search for that ID in the original-suite [review](index.html) and switch between the requests to inspect the decisions.

The clearest next test would select checkpoints using closed-loop development runs on paired paraphrases of older tasks as well as new sites. Keep a separate set of unseen layouts and instructions for final testing.

## Training design

This study starts with the unmodified [V4 checkpoint](../models/unified.npz). One 102,820-parameter action head handles all tasks. It combines a frozen 512-value TACT instruction embedding and the existing 197 binary sensor features. Its hidden layers have 128 and 80 units. The largest of 20 scores chooses a CC primitive or stop. The host recomputes the decision from the latest observation on every step. No family, plan, target, budget or case ID enters the model. There is no runtime action filter, planner or fallback.

### Competing objectives

The [generator](data.py) assigns at least four different endpoints and at least two different first actions to every new site. A site fixes terrain, heading, fuel, inventory, chests and drops. For instance, a depot can require sending the first stack forward, depositing the spare below, burning one piece of fuel from the spare slot, or merely selecting it. Several requests are conditional, so the same instruction also requires different responses across sites.

| Source | Training sites | Examples of the choices |
| --- | ---: | --- |
| [Construction](construction.py) | 281 | Opening, ceiling, pavement, structure, supply constraints |
| [Extraction](extraction.py) | 210 | Sample versus full excavation, backfill, bypass, fuel detour |
| [Harvests](harvest.py) | 202 | Mature crops, replanting, partial or full harvest, delivery |
| [Operations](operations.py) | 556 | Slot selection, intake, dispatch, safe travel, beacon completion |

* [Training data](data/train.jsonl) contains 6,282 new demonstrations across 1,249 sites, 1,160 relative geometries, 750 starting vectors and 1,367 distinct normalized instructions. Its 29,440 action decisions include all 20 choices. The diverse starts are synthetic and validated by the [training world](../world.py). Both scored evaluations ran in Minecraft.
* [Development data](data/validation.jsonl) contains 1,584 demonstrations at 278 other sites. Of these, 553 use instructions absent from both new training and V4 replay. Geometry and starting sensor vectors are disjoint from training and replay. [Split counts and fingerprints](data/manifest.json)
* The original [V4 replay corpus](../training_data/v4.jsonl) provides 55,818 rows, including six wordings for each of 9,303 teacher decisions. The [input audit](data/aliasing.json) counts 21,284 distinct instruction-and-sensor inputs in new training versus 4,062 in V4 replay. Sixty-five new inputs have conflicting action labels even with text, forcing at least 98 teacher mismatches under this representation. The sensors can collapse physically different states. On new first decisions alone, omitting text would force at least 3,092 errors out of 6,282, compared with 20 when including text.
* The [480](../contrast/benchmark.json) remain an evaluation set. Its SHA-256 is `97a5677e6ad6467e810eeff7a090542bc83f794154343595d52344b8902f7557`. Benchmark access during data construction was limited to exclusion checks against instructions, relative geometry and starting vectors. The code filters collisions with either suite and the extra turn control. It checks the existing V4 training corpus separately against the 480. No evaluation plans, traces or scores enter fitting or epoch selection. The curriculum addresses known weaknesses from the previous evaluation, so the new run is a follow-up on an existing benchmark. The original 319 remain a retention measure, with 104 cases using instructions seen during V4 training.

### Action preconditions

[Preparation](prepare.py) constructs a set of permitted actions for each demonstrated state. It checks fuel and clear movement, selected items, occupied cells, protected blocks, planting support, loose stacks and adjacent containers. The rules describe this training environment. For example, delivery targets a chest even though a CC turtle can also discard a stack outdoors. The rule allows pickups from visible chests without privileged knowledge of their inventory. The model still has to predict the action.

For a demonstrated action `a` and permitted set `A`, the [training loss](train.py) adds `−0.8 log P(A)` to `−log P(a)`. High probability on any disallowed action therefore costs extra. No sampled teacher action is disallowed. The new data supply 304,017 disallowed state-action pairs across the 29,440 rows. New first decisions have weight 1.35. A separate mean squared logit penalty on replay examples has weight 0.008.

Each epoch mixes all 29,440 new examples with 29,440 random V4 replay examples without replacement within the epoch. The optimizer is AdamW with learning rate 0.001, weight decay 0.002, batch size 384 and seed 5301. The only input noise is Gaussian noise with standard deviation 0.06 on the normalized text embedding.

The epoch selection formula was fixed before evaluation. Among epochs 1–24, maximize 45% unseen-wording path accuracy, 25% overall development path accuracy, 10% unseen-wording first-action accuracy and 20% replay path accuracy, minus 10% of the development invalid-choice rate. Ties favor the earlier epoch. The unseen subset contributes to both development measures. Replay accuracy measures memorized behavior. Path accuracy requires exact teacher agreement on every decision at recorded states. Minecraft accepts alternate paths that satisfy its verifier.

### Development results

The rule selected epoch 24, before any live trial. The compressed V5 head, centering vector and vocabulary occupy 385,297 bytes. This excludes the frozen TACT encoder and host runtime.

| On recorded teacher states | V4 | V5 |
| --- | ---: | ---: |
| Exact path on all 1,584 development requests | 55 | 1,209 |
| Exact path on the 553 unseen requests | 8 | 244 |
| Correct first decision on all 1,584 requests | 275 | 1,323 |
| Disallowed choices on 6,729 development decisions | 1,739 | 10 |
| Exact paths on 7,428 V4 replay requests | 7,428 | 7,428 |

Development requests come from the same generators as the new training data. New phrasing can still resemble the training templates. These figures measure agreement along successful demonstrations. In Minecraft the turtle visits states induced by its own mistakes, and the independent verifier accepts other successful paths.

## Live protocol

[Four Harbor jobs](jobs.py) partition the unchanged 799 cases across four fresh Minecraft Java 1.21.1 Fabric GameTest worlds with CC:Tweaked 1.123.0. World 0 runs the original beacon build and both four-goal beacon sites at normal ticks. The remaining 790 tasks use three servers with a 5 ms tick target. Timing depends heavily on tick settings and resource contention. The V4, wording-only and combined comparisons use their archived live runs. V5 starts each case with a new turtle.

The [existing host agent](../generalization/live/agent.py) executes the same one-primitive loop with [CC sensor observations](../live/startup.lua) and supplementary game data including pose and crop maturity. A failed call ends an attempt. A deterministic observation loop or a missing stop is incomplete. The [Docker grader](../mc_harbor/grade.py) checks the initial world, CC receipts, observations, legal edits and final state using a read-only Java ledger. The [collector](collect.py) checks server and verifier hashes, regrades all sessions and recomputes every V5 feature, score and decision.

The [paired analysis](analyze.py) preserves all original verdicts. For the 480 it also checks other objectives from the same site and resamples whole sites within domains. A gain is a V5 success on a case the comparison model missed. A loss is the reverse. The [original scoring limitations](../contrast/README.md#grading-limitations) still apply, including exact remaining fuel on non-activation goals and incomplete enforcement of placement order and cargo-slot wording.

## Reproduce

From the neural-accelerator directory, audit the archived runs with Python 3.12.

```sh
python3 -B -m turtlebench.v5.collect post799
python3 -B -m turtlebench.v5.analyze post799 --check
python3 -B -m turtlebench.v5.review post799 --check
```

To reproduce the training and numeric checks, prepare the [CPU environment](../README.md#regenerate-models-and-tasks) and pinned TACT files. These checks leave the published weights intact. Omitting `--check` from the training command writes a checkpoint.

```sh
export PATH="$PWD/deps/harbor/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest turtlebench.v5.test_training turtlebench.v5.test_analyze
python -B -m turtlebench.v5.data --check
python -B -m turtlebench.v5.prepare
python -B -m turtlebench.v5.diagnose --check
python -B -m turtlebench.v5.train --check
python -B -m turtlebench.v5.collect post799 --replay
```

For a new run, use the [Minecraft prerequisites](../README.md#run-all-harbor-tasks-in-minecraft) and a fresh ID. The launcher permits one whole-batch retry in a fresh world for a recorded Harbor exception. Individual failed goals are never retried. The recorded run started the worlds in advance with the launcher's `--active` option.

```sh
bash turtlebench/v5/run.sh repeat799
python3 -B -m turtlebench.v5.analyze repeat799
python3 -B -m turtlebench.v5.review repeat799 --out deps/repeat799.html
```
