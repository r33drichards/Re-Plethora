# TurtleBench V7 in Minecraft

[Offline review](index.html) · [Paired results](results/paired.csv) · [All outcomes](results/outcomes.csv) · [Per-rule results](results/rules.csv) · [Checkpoint](policy.npz) · [Training manifest](training.json) · [Reproduction](#reproduce-the-experiment)

**Keep V6.** V7 learned the training rules on fresh layouts but scored lower on every Minecraft suite. It missed all three [predeclared replacement criteria](PROTOCOL.md). It needed at least 301 original successes, more wins than losses on the new rules, and more matches solved on both sides. It reached 300, had one win against three losses, and tied V6 at zero complete matches.

| Suite | V6 | V7 | New passes | Lost passes | V7 − V6 in percentage points | 95% interval |
|---|---:|---:|---:|---:|---:|---:|
| Original retention | 307/319 (96.2%) | 300/319 (94.0%) | 0 | 7 | −2.19 | −3.92 to −0.65 |
| Held-out contrast | 66/480 (13.8%) | 61/480 (12.7%) | 19 | 24 | −1.04 | −3.54 to +1.25 |
| Earlier sealed set | 16/120 (13.3%) | 11/120 (9.2%) | 3 | 8 | −4.17 | −9.17 to +0.83 |
| New sealed rules | 3/160 (1.9%) | 1/160 (0.6%) | 1 | 3 | −1.25 | −3.13 to +0.63 |

Each model ran 1,079 requests once in **Minecraft Java 1.21.1 with Fabric GameTest and CC:Tweaked 1.123.0**. Five Harbor jobs covered 2,158 policy trials and 160 reference trials. The policies made 16,875 decisions including stops. The [archive](results/v7live) includes the Docker grader outcomes, CC sensor responses, commands, observations, scores, world snapshots and server logs. The [interactive page](index.html) works offline after downloading. It also includes all sampled training actions and rewards.

The [paired analysis](results/comparison.json) resamples 198 original layouts, 120 contrast sites, 30 earlier sealed sites or 20 new scene pairs, keeping related requests together. The intervals are marginal 95% percentiles from 20,000 draws. On the new set, resampling the ten rule families gives a wider range of −3.75 to +1.25 points. Exact cluster label-swap tests with Holm adjustment across four suites give a smallest adjusted p-value of 0.0625 on the original tasks. The data give no evidence of a gain. The small differences on the held-out suites are uncertain. These intervals describe the sampled tasks and exclude variation across training seeds.

The seven original regressions were one bridge, two ore checks, two columns and two fuel tasks. In `fuel-transfer-15` and `stress-3-09`, V7 reached the fuel chest and refueled, then stopped after just one forward move. Both models still passed the original beacon build. In the 480, V7 solved at least two goals on 13 of 120 sites, up from 10 for V6, but solved any goal at only 47 sites, down from 55. Neither solved all four goals on a single site.

### Conditions and checks

- The [runner](run.sh) used five fresh disposable game worlds. Both policies ran the nine beacon-site tasks at a 50 ms tick target. The other 910 historical cases per model and the new rules ran at a 5 ms target. The two shared policy worlds alternate which model goes first. Each request resets its scene. References run in isolation. All five Harbor jobs finished without a retry.
- The [collector](collect.py) checks the SHA-256 fingerprints, session IDs, reset state, Java ledgers, recorded commands, grader results and score vectors. The learned profiles receive no answer key. The two models had matching opening observations at every site in all four suites. All model trials remain in the denominators.
- The [repeat audit](results/v7live/repeats.json) found the same 919 V6 verdicts as the previous Minecraft run. Only `routes-two-piles-2` had a different action trace. The timings include concurrent work and different path lengths, so they should not be interpreted as a speed comparison.
- The [second training run](train.sh) reproduced all six checkpoint files and all three sampled trajectory logs byte for byte, including the selected V7. Selection used only development cases. The two older holdouts and the new rules never contributed teacher actions, sampled rewards or selection scores.

## What happened on the new rules

V6 passed three construction requests. V7 passed one wheat request. The wins were disjoint. **Neither policy completed both sides of any of the 80 matched requests.** All 160 scripted reference routes succeeded, including all 80 matches.

| Diagnostic | V6 | V7 |
|---|---:|---:|
| Matched requests with identical encoded openings | 56/80 | 56/80 |
| First action changes across the actual trials | 15/80 | 12/80 |
| First action changes if only the observation is swapped | 10/160 | 6/160 |
| First action changes if only the instruction framing is swapped | 28/160 | 20/160 |
| Final state matches the opposite branch | 1/160 | 3/160 |
| Final state matches neither branch nor any other complete option at the site | 156/160 | 155/160 |

In the [offline intervention](results/v7live/probes.json), each real opening is replayed twice, swapping just the observation or just the phrasing with its counterpart. All 160 observation swaps change an actual sensor reading. Only 48 change either policy’s encoded features. Holding text fixed, V7 changes its first action six times. A change alone does not prove compliance. Identical initial bits also do not rule out distinguishing the scenes on a later step.

The [endpoint audit](results/v7live/endpoints.json) checks all four possible outcomes at each site against the final Minecraft state. It ignores ambient experience orbs and permits variable wheat seed drops. For V7, one additional failure ends at a complete option the instruction did not mention. The dominant problem is failure to complete any option with all the required side conditions. The official Docker verdict also checks command legality, edits and stopping.

Two examples illustrate the gap.

- In all 40 construction trials, V7 selected slot 2 first. It often placed glass straight ahead even when the goal required bricks or a different surface.
- In `if-green-18-a-2`, V7 correctly dug the wheat ahead and stopped. In `if-green-18-b-2`, a changed tile completed an alternating ring. The correct action was to turn left, harvest, restore the heading and stop. V7 dug ahead again, tried to place a block and stopped. This pair shows why its single success gives little evidence of understanding the rule.

The next experiment should first check whether raw coordinates, material IDs and counts survive the encoder. Then test direct requests for each alternative, including the stop and restore requirements, before introducing conditionals. A matched supervised-only baseline would distinguish any benefit of reinforcement. Use a fresh sealed set for that comparison.

## What the new test measures

The [sealed set](sealed/README.md) contains 160 unique instructions, grouped into ten rule families. Each rule has two matched pairs of sites. A pair changes one visible fact, such as a stack count or a tile in a row, and flips the correct choice. Each site has four goals with mutually incompatible outcomes. That gives 40 sites, 20 independent scene pairs by design, and 80 matched requests across the two conditions.

For example, [one mining request](sealed/benchmark.json) asks the turtle to mine ahead if the two stacks total an even number of items and to mine on its left otherwise. Both blocks can be mined. Mining a block successfully is insufficient. The turtle must choose the correct block, keep the others intact, collect what it mined and restore its heading.

The ten predicates cover parity, divisibility, mirror symmetry, strict majority, balance about a midpoint, exclusive or, connectivity, number of distinct materials, alternation on a ring and longest run. None is a task rule in the training or development generators. Words, materials and actions can recur. This claim concerns TurtleBench post-training. We cannot rule out related concepts in the frozen TACT encoder’s pretraining.

Each pair preserves the condition and obligations but also varies the wording. Success on both sides is more informative than a single pass. Even that can be misleading. A hypothetical perfect executor always choosing the first option mentioned would get 82/160 requests and 23/80 matched requests right. Those are [calculated baselines](sealed/audit.py), separate from the Minecraft runs.

The [seal](sealed/manifest.json) was fixed by a separate author before training. Its SHA-256 digest of the task file is `7ab9357db2715064efe70b62ba0a3ec834f1a4341ff837ccccbb7fedd92d2a39`. The trainer used only exclusion fingerprints for this set. The [480](../contrast/benchmark.json) and [120](../v6/sealed/benchmark.json) remained unchanged. They have informed earlier work, so only the 160 provide a newly blind evaluation here. [Overlap checks](data/manifest.json) found zero shared normalized instructions, rotation-normalized scene geometries or initial V4 sensor vectors between any of the three holdouts and the combined training and development records. The 319 are a retention test with inherited overlap. All four suites are public after this release.

## What V7 sees

```text
Goal ── frozen TACT ── 512 values ──┐
Live reading ── first 197 bits ─────┴→ frozen V4 action head ──────────────────┐
                                                                                │
Goal ── signed word and bigram hashes ── 512 values ──┐                         │
Live reading ── first 330 bits ───────────────────────┴→ V6 controller ───┐     │
                                                                        + ──→ blend
Goal ── same hashes plus 89 word groups ── 601 values ──┐                 │       │
Live reading ── all 530 bits ──────────────────────────┴→ new residual ──┘       ↓
                                                                      20 action scores
First 197 bits ── distance from V4 training readings ── sets blend weight        ↓
                                                                     one call or stop
```

The [policy](policy.py) processes the request and the latest observation on the **host**. The in-game turtle supplies CC:Tweaked state, inventory and block and entity sensor readings. The GameTest harness supplies pose, heading and additional block details such as floor and crop age. The observation also contains the last command and any fuel chest offset. The action interface is unchanged. The highest score chooses one primitive, including slot selection, or a stop. Illegal commands can fail. There is no mask, external planner, budget input, rule ID, witness or target state in the model input.

V7 starts with a zero-output residual. It adds material indicators for six adjacent cells and the first two item slots, 48 occupancy and crop indicators, and 24 small-number indicators. These are **lossy**. For example, the forward scan distinguishes ore and bedrock from other blocks at distance three but cannot represent a whole row of colored tiles there. More sensor bits do not guarantee access to the fact mentioned in a goal.

The V6 blend is unchanged. Let `d` be the Hamming distance from the first 197 bits to the nearest of 635 recorded V4 sensor vectors. The learned branch gets weight `sigmoid(1.8 × (d − 1.5))`. It combines the continued V6 controller and a new 96-unit language and state interaction layer followed by 80 hidden units. The saved networks have 301,151 trainable parameters and 103,596 frozen parameters, excluding TACT. The [host checkpoint](policy.npz) is 1,517,143 bytes compressed. The estimated minimum using this dense layout with the TACT encoder and dynamic instructions is 3,246,863 bytes before code. The recorded stock internal quota is 1,000,000 bytes. V7 has no native Lua port.

## How training worked

We adapted [Pyatkin et al., IFBench](https://arxiv.org/html/2507.02833v3#S3) to control. We held out entire instruction rules, sampled multiple answers to each training prompt and used verifiable rewards. Here an answer is a trajectory of turtle commands. The [world verifier](rules.py) checks the final state and edit history against a contract derived separately from the teacher actions. A reward of one requires a legal sequence, an explicit stop, the expected position, facing, fuel, inventory, chests, blocks and drops, and the correct edits. All other outcomes earn zero. This is an adaptation of the method, with different tasks, sensors, model and optimizer settings. The Minecraft comparison changes several factors at once.

1. **Supervised continuation.** The [new training data](data/train.jsonl) have 1,794 sites with five competing goals per site, covering [20 rules](RULES.md). Each of the 8,970 requests has two rewrites. The 43,555 teacher decisions reuse wording across layouts, with 1,393 distinct normalized strings. Sampling weights favor shorter trajectories per decision. Each 640-decision batch draws 55% from this data, 30% from V5 training and 15% from V4 replay. Ten epochs of 108 updates fit the action, legality, stopping and edit losses. TACT, the V4 head and the unused pending head stay frozen.
2. **Group relative policy optimization (GRPO).** For each seed, [the trainer](grpo.py) samples 48 batches of 16 prompts, each with 16 complete attempts at temperature 1.25 in the training simulator. It standardizes rewards within each prompt, clips policy ratios at 0.8 and 1.2, averages over each sequence and makes two passes per informative batch with a supervised loss weighted by 0.2. A group with identical rewards contributes zero policy gradient. The [replay audit](rewards.json) checks 176,339 commands across 36,864 trajectories. Only 938 of 2,304 prompt groups had mixed outcomes. [Seed 7101](rollouts-7101.jsonl.gz), [7102](rollouts-7102.jsonl.gz) and [7103](rollouts-7103.jsonl.gz) contain each prompt, command indices and verdicts. The action order is in the audit.
3. **Development selection.** [The protocol](PROTOCOL.md) permits only post-GRPO checkpoints passing the retention floor of 1,010, with a fallback if all fail. All three qualified. The score is the mean of the three success rates for legacy development, fresh layouts and unseen development rules. [Seed 7101](training.json) won. We froze its checkpoint before its first Minecraft trial. Its SHA-256 digest is `712ad82f35b7c345130d83ab6b308f781e2e5dd8afb9858f712af7648c935380`.

### Autonomous development runs in the simulator

| Stage | Retention / 1,238 | Legacy / 1,584 | Fresh layouts / 820 | Unseen rules / 800 | Selection score |
|---|---:|---:|---:|---:|---:|
| V6 | 1,121 | 1,258 | 107 | 13 | 31.36% |
| Supervised 7101 | 1,190 | 1,267 | 769 | 14 | 58.51% |
| Supervised 7102 | 1,132 | 1,247 | 757 | 17 | 57.72% |
| Supervised 7103 | 1,132 | 1,264 | 765 | 13 | 58.24% |
| **GRPO 7101** | **1,190** | **1,267** | **747** | **14** | **57.61%** |
| GRPO 7102 | 1,132 | 1,246 | 750 | 18 | 57.46% |
| GRPO 7103 | 1,132 | 1,258 | 749 | 15 | 57.55% |

[Fresh layouts](data/layout.jsonl) use the 20 training rules. The [unseen development split](data/rule.jsonl) uses four others. These are separate from all Minecraft evaluation rules. Each run steps the model’s own actions for up to 64 decisions and grades completed trajectories against strict simulator contracts. The supervised stage accounts for the large gain on fresh layouts. GRPO reduced that score for all three seeds. At seed 7101 it lost 22 layout successes and added zero on unseen rules. The supervised controls were never selected for live trials, so the in-game comparison cannot isolate the contribution of GRPO.

The V6 retention count here differs from its [older development result](../v6/README.md). That screen stopped at repeated **encoded bits**, which can hide progress. Reapplying that check gives 1,034 successes and 87 early cycle stops. The [current screen](select.py) follows the Minecraft runner and stops on repeated **full observations**. V6 then solves 1,121. The predeclared retention threshold remained unchanged. All endpoints also clear a two-percentage-point tolerance from the updated baseline.

## Reproduce the experiment

Run from the neural-accelerator directory. The first two commands regrade the archive and check the new endpoints with stock Python 3.12. For neural replay and training, use the [CPU environment and TACT files](../README.md#regenerate-models-and-tasks) and keep assertions enabled. The complete download includes the pinned TACT files.

```sh
python3 -B -m turtlebench.v7.collect v7live
python3 -B -m turtlebench.v7.endpoints --check
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/v7 -t .
python -B -m turtlebench.v7.sealed.design --check
python -B -m turtlebench.v7.sealed.audit
python -B -m turtlebench.v7.data --check
python -B -m turtlebench.v7.audit --check
python -B -m turtlebench.v7.collect v7live --replay
python -B -m turtlebench.v7.repeats --check
python -B -m turtlebench.v7.probe --check
python -B -m turtlebench.v7.analyze --out deps/v7-audit
python -B -m turtlebench.v7.review --comparison deps/v7-audit/comparison.json --check
bash turtlebench/v7/train.sh --check
```

The [training script](train.sh) rebuilds V5 and V6 input caches, continues from the released V6, trains the three seeds and checks the selected file, rollout logs and training manifest byte for byte. Exact equality assumes the same numerical libraries and CPU settings. The [reward audit](audit.py) works from the released training records without retraining. No evaluation task is sampled for reinforcement.

For a new live run, follow the [disposable server setup](../README.md#run-all-harbor-tasks-in-minecraft). Use a fresh ID each time and keep output separate. To lower peak memory, run the five worlds as separate invocations of `run.sh` with one index from 0 to 4 each. Keep the same run ID across those five invocations.

```sh
export TB_RUN_ID=repeat1079
bash turtlebench/v7/run.sh
python -B -m turtlebench.v7.collect "$TB_RUN_ID" --archive
python -B -m turtlebench.v7.collect "$TB_RUN_ID" --replay
python -B -m turtlebench.v7.repeats "$TB_RUN_ID"
archive="turtlebench/v7/results/$TB_RUN_ID"
python -B -m turtlebench.v7.endpoints --archive "$archive"
python -B -m turtlebench.v7.probe --archive "$archive"
python -B -m turtlebench.v7.analyze --archive "$archive" --out deps/repeat1079
python -B -m turtlebench.v7.review "$TB_RUN_ID" --comparison deps/repeat1079/comparison.json --out deps/repeat1079.html
```
