# TurtleBench V6 in real Minecraft

[Open the offline explorer](index.html) · [Results by request](results/outcomes.csv) · [Paired comparisons](results/paired.csv) · [Research map](citations.html) · [Checkpoint](policy.npz)

**V6 recovered the original skills and had the highest observed score on both four-goal suites. Goal understanding is still weak.** It passed just 16 of 120 newly sealed requests. The advantages over V5 on both four-goal suites are small enough to be sensitive to the sites in the evaluation. V6 is an experimental baseline. Its error rate leaves unattended work risky.

| Fresh Minecraft runs | V4 | V5 | V6 |
|---|---:|---:|---:|
| Original retention, 319 tasks | 305 (95.6%) | 251 (78.7%) | **307 (96.2%)** |
| Historical challenge, 480 tasks on 120 sites | 36 (7.5%) | 53 (11.0%) | **66 (13.8%)** |
| New sealed evaluation, 120 tasks on 30 sites | 7 (5.8%) | 12 (10.0%) | **16 (13.3%)** |

Five Harbor batches ran 2,757 model episodes and 120 independent witness episodes in Minecraft Java 1.21.1 with Fabric GameTest and CC:Tweaked 1.123.0. All 120 witnesses passed. The 21,808 model decisions were made on the host from live observations and executed as primitive commands by actual in-game turtles. A stop counts as a decision but does not issue a turtle command. The original suite includes 104 requests matching older training phrasing, across 34 distinct normalized strings. The 480 stayed outside training and selection. They had informed the research question in prior work. The 120 were sealed for this evaluation and are now released, so future blind testing requires another split.

## Same world, different goals

The starting readings matched across the three models at all 120 historical and all 30 new sites. Each site has four requests. Passing two at one site is a more useful signal than merely changing actions when the words change.

| Sites with at least two goals completed | V4 | V5 | V6 |
|---|---:|---:|---:|
| Historical, 120 sites | 0 | 7 | **10** |
| Sealed, 30 sites | 0 | 0 | **3** |

Only V6 completed three goals at one historical site. No model solved all four at any site in either set. On the sealed suite V6 varied its first action on 21 of 30 sites, exactly as often as V5. It passed four building, five farming or forestry, one extraction and six navigation or logistics requests. On the historical challenge it lost three mining and fuel successes in aggregate versus V5 while improving in the other three groups.

## How strong is the comparison?

Wins and losses count requests where exactly one model passed. Intervals are percentage points from 20,000 paired resamples of whole sites. The original 319 cases form 198 distinct initial configurations. The two four-goal suites resample sites within domain. These intervals describe sensitivity to site mix in these checkpoints. They do not estimate retraining variance or performance on new generators.

| V6 vs baseline | Wins | Losses | Difference | 95% interval |
|---|---:|---:|---:|---:|
| Original vs V4 | 2 | 0 | +0.63 | 0.00 to +1.58 |
| Original vs V5 | 56 | 0 | +17.55 | +13.69 to +21.62 |
| Historical vs V4 | 41 | 11 | +6.25 | +3.33 to +9.17 |
| Historical vs V5 | 31 | 18 | +2.71 | −0.21 to +5.63 |
| Sealed vs V4 | 10 | 1 | +7.50 | +2.50 to +13.33 |
| Sealed vs V5 | 6 | 2 | +3.33 | −0.83 to +8.33 |

V6 met the three numerical screening criteria. The strongest results are recovery versus V5 on the original suite and a gain over V4 on the 480. Those are the two V6 comparisons with adjusted site sign-flip p-values below .05 after Holm correction across nine tests. The unadjusted interval and the multiplicity-adjusted test answer different questions. [All comparisons and failure categories](results/comparison.json) include the V4/V5 comparison too.

[Repeat check and timing](results/v6live/repeats.json) matches all 799 earlier cases for each of V4 and V5. Each of the 1,598 repeated runs reproduced its initial reading, command path and verdict. This supports spending more development budget on new situations. Two repeats do not establish general determinism. For V6, active wall time totaled 880.115 s over 910 accelerated runs and 53.661 s over nine normal-tick runs, excluding setup and settling. The median accelerated decision took 4.01 ms. Server load, instruction caching, action counts and early failures affect timing. These are not matched speed trials.

The [raw archive](results/v6live) contains the five server ledgers, trial metadata, submissions, graded outcomes and per-model traces. No failed task was retried. A cloud restart during the first server warmup preceded all trials. All five scored worlds started fresh.

## What the model sees

Each turn, the Harbor agent on the host passes V6 the exact instruction and the latest turtle observation. The public interface has 20 choices and sends a single primitive or stop. The observation contains position relative to spawn, facing, fuel, selected slot, inventory, previous action, nearby blocks, the floor and loose item entities. When given, a fuel chest has a relative offset. The entity input here describes item drops, not a general visual scene. The controller does not receive the site ID, family, grading rules, solution, remaining budget or target state.

```text
                                TACT text (512) ───┐
Request ────────────────────────┤                  ├─ frozen V4 head ──────┐
                                │   old bits (197) ┘                       │
                                │                                          ├─ blend ─ argmax ─ one turtle call
                                └─ word + bigram hash (512) ┐              │                  │
Current sensor values ───────────── rich state (330) ───────┴─ learned V6 ┘                  │
                         │                                   │                                │
                         └─ distance to V4 training states ──┴─ sets blend weight              │
Next observation  ◀───────────────────────────────────────────────────────────────────────────┘
```

The [controller](policy.py) combines two score vectors. A smooth weight on the learned branch is the sigmoid of 1.8 times the difference between the nearest V4 training sensor distance and the selected midpoint. Distances count mismatched bits in the original 197 features. The stored support contains distinct readings from replay with no labels or benchmark records. This helps protect familiar behavior. It can also favor the old response when exactly the same state calls for a different goal. The state-dependent weight cannot discriminate between those requests.

The [training ambiguity audit](collisions.json) groups exact request text and identical binary readings. Among 29,440 V5 training decisions, 65 groups contained conflicting teacher actions with the old sensors. Four groups did with V6. That lowers the minimum unavoidable disagreements under those inputs from 98 rows to four. It does not measure held-out performance. Word hashing may introduce additional collisions.

The learned branch uses a 144-unit projection and a 96-unit layer with a 48-dimensional interaction between words and state. It adds four horizontal occupancy bits, categories and crop details for six directions, absolute heading, inventory thresholds and fuel thresholds. Its text uses signed hashed words and adjacent word pairs. The 512 TACT features go to the frozen branch. The learned branch has no attention mechanism or ongoing conversation history. Auxiliary heads predict completion, six directional edit permissions and eight kinds of pending work. Completion and permission affect the logits softly. Pending-work predictions only supply training loss. There is no runtime action mask or domain-specific fallback.

The [storage breakdown](storage.json) was measured against the actual CC:Tweaked configuration. The V6 NPZ is 1,075,638 bytes, before TACT. There are 183,779 trainable parameters and 102,820 frozen V4 head parameters. Even omitting the pending-work head, encoder-only deployment with the existing formats requires 2,774,271 bytes of arrays and tokenizer before Lua. A standard turtle has a 1,000,000-byte disk and an ordinary floppy has 125,000 bytes. This release runs the policy on the host. Earlier [V4 native experiments](../unified_port/) use different files and a custom disk.

### How much did the old policy contribute?

The blend strongly separates the evaluation suites. With a 1.5-bit midpoint, a state within one bit of V4 replay gives the frozen branch at least 71% of the weight on its logits. On the **first decision** every original case was that close to replay, compared with 16/480 on the historical challenge and 0/120 on the sealed set. This is a post-run diagnostic of the routing rule. No suite label enters the model.

| Suite | First decisions favoring V4 | All decisions favoring V4 | Complete paths identical to V4 |
|---|---:|---:|---:|
| Original | 319/319 | 4,430/4,616 | 313/319 |
| Historical | 16/480 | 109/1,926 | 89/480 |
| Sealed | 0/120 | 8/778 | 18/120 |

The 307 passes therefore measure the retention of the **combined controller**. They do not establish that the newly trained branch learned all of V4’s skills. The coefficient measures relative logit weights, which cannot by itself determine which branch decided an action.

<details>
<summary>Reproduce the routing counts from the live traces</summary>

```python
from pathlib import Path
import json
import numpy as np

root = Path("turtlebench/v6")
with np.load(root / "policy.npz") as model:
    support = np.unpackbits(model["support"], axis=1, count=197)
    center = float(model["center"])

def favors_v4(event):
    bits = np.array(event["features"][:197], np.uint8)
    return int((support != bits).sum(axis=1).min() < center)

def actions(row):
    return [event["action"] for event in row["trace"]]

for suite in ("original", "contrast", "sealed"):
    folder = root / "results/v6live" / suite
    old, new = [json.loads((folder / name / "combined.json").read_text())["cases"]
                for name in ("v4", "v6")]
    assert [r["id"] for r in old] == [r["id"] for r in new]
    print(suite, sum(favors_v4(r["trace"][0]) for r in new),
          sum(favors_v4(e) for r in new for e in r["trace"]),
          sum(actions(a) == actions(b) for a, b in zip(old, new)))
```

</details>

## What changed in development

Each cell below averages closed-loop outcomes over three seeds with a common blending midpoint of 3.5 bits. The final row of the development table is a control for the architecture. The selected V6 candidate uses the separate midpoint search specified in the protocol.

| Controller training | All 1,584 | Unseen wording, 553 | Retention, 1,238 |
|---|---:|---:|---:|
| Imitation | 70.29% | 43.76% | 79.97% |
| Paired data | 69.63% | 42.44% | 79.97% |
| Auxiliary labels | 70.35% | 44.36% | 79.97% |
| Paired data and labels | 69.89% | 43.64% | 79.97% |
| Both with richer sensors | 67.99% | 40.51% | 83.12% |
| Both with word features | 71.21% | 45.51% | 79.97% |
| Both with sensors and words | 71.19% | 45.39% | 83.12% |

The combined inputs improved retention relative to words alone. Pairing did not consistently improve development success at this budget. The selected seed 6102 and midpoint 1.5 solved 1,258/1,584 in development, including 282/553 on unseen wording. The retention result was 1,034/1,238 compared with 990 for V4. These are the selection data. A repeated feature vector ends a development rollout, which can reject motion through states that look identical. The Minecraft runner instead checks for repeated full observations.

[Branch experiment](forks.md) · [Counts](forks.json) · [Code](forks.py). After freezing V6 we tried three first commands in independent copies of each development scene and continued greedily. A perfect selector could have added 21 successes, reaching 1,279/1,584. Of the 1,405 starts matching the teacher, 149 still failed downstream. All 3,792 competing first commands were executable. Following an instruction involves more than checking that the next call is legal. This extra experiment does not contribute to the Minecraft totals.

## Data and safeguards

- The [protocol](PROTOCOL.md) specifies selection and promotion criteria. See the [frozen manifest](training.json), [diagnostic controls](controls.json), [storage accounting](storage.json) and [citation review](CITATIONS.md).
- The [old demonstrations](../training_data/v4.jsonl) provide 1,238 paths with six original requests each. The [V5 training sites](../v5/data/train.jsonl) add 6,282 competing requests on 1,249 sites. Counting the shared V4 action sequences once gives 38,743 teacher decisions. There are 11,538 decision rows at diverging teacher prefixes and 4,288 rows with the same next action and a shared prefix. These are counts of rows, not distinct scenes.
- [Episode index](episodes.jsonl.gz) links every path to its site, family and permitted [wording alternatives](rewrite.py). The 2,829 added strings include simple politeness changes where stronger rewrites were unavailable. Rewrites inherit plans from the original request. Automatic checks detect conflicts, but they cannot prove semantic equivalence. New requests that match normalized evaluation text are discarded. There are 34 distinct inherited normalized instructions in common with the 319 and zero with either held-out suite. A [separate author and generator](sealed/README.md) made the additional sealed sites. The previously studied 480 remained out of post-training, checkpoint selection, and recovery collection.
- [Interventions](interventions.jsonl.gz) record actual first disagreements of V5 on training demonstrations. Up to the disagreement V5 follows the teacher, so this can be computed by batching teacher-prefix scores. For 76 right turns, 27 left turns and 24 slot changes, the simulator executes the error and verifies a corrective continuation. Wrong actions are never supervision targets. At 80 unsafe disagreements the last safe teacher step receives extra weight. Other disagreements can be ambiguous. This is one collection pass with a restricted inverse-action demonstrator, not general recovery from block edits or fuel loss.
- Teacher transitions must meet the training preconditions. At shared decision points the loss penalizes a conflicting stop, continuation after completion, or unauthorized edit. A different walk is not automatically a hard negative. The paired objective also encourages equivalent wording to give similar action distributions. In 20 replay episodes fuel is exactly enough or one unit over the required distance. Those examples get extra weight for avoiding unnecessary refueling.
- Each of seven variants runs three fixed seeds, 18 epochs, 80 updates of 640 decisions per epoch. One quarter of each epoch is replay. Paired training uses two views per sampled state, so equal supervision counts do not imply equal unique-state exposure. It changes several related losses and sampling choices together. The control table measures these packages, not the causal effect of each ingredient. Selection uses only the full variant and development rollouts. The remaining controls may run alongside gameplay and never change the deployed checkpoint.
- A development success must match the final state, fuel and edit constraints of the synthetic teacher. It can reject good alternatives. The live evaluation uses the established independent Minecraft verifier. [Training](train.py), [selection](select.py), [dispatch](jobs.py), [server evidence checks](collect.py) and [paired analysis](analyze.py) are separate.

## Reproduction

Run these commands from the neural-accelerator directory. The first command audits the archived server ledgers with stock Python 3.12. For the rest, use the [CPU environment and pinned TACT checkout](../README.md#regenerate-models-and-tasks).

```sh
python3 -B -m turtlebench.v6.collect v6live
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/v6 -t .
python -B -m turtlebench.v6.sealed.design --check
python -B -m turtlebench.v6.collect v6live --replay
python -B -m turtlebench.v6.analyze --out deps/v6-audit
python -B -m turtlebench.v6.review --comparison deps/v6-audit/comparison.json --check
python -B -m turtlebench.v6.footprint
bash turtlebench/v6/train.sh --check
python -B -m turtlebench.v6.collisions
python -B -m turtlebench.v6.forks --check
python -B -m turtlebench.v6.repeats --check
```

The [training script](train.sh) regenerates the caches, retrains all 21 arms and checks the released artifacts byte for byte. Use the same numeric libraries and CPU settings for exact equality. The three-seed diagnostic controls are reported separately from the model freeze. Regenerate the static [reading page](citations.html) with `python3 -B -m turtlebench.v6.citations` and Pandoc.

For fresh Minecraft evidence, follow the [disposable server setup](../README.md#run-all-harbor-tasks-in-minecraft). Use a new run ID and separate output paths. Launching all five worlds at once requires enough memory and CPU. To reduce concurrent worlds, use `run.sh 1 2`, followed by `run.sh 3`, then `run.sh 0 4` under the same exported ID. Each world owns a sequential batch and fresh turtle instances. World 0 runs all nine beacon-site cases for each policy at normal ticks. Worlds 1 through 3 each run 910 cases at a 5 ms tick target. World 4 runs only the 120 separate reference routes. Stop all worlds before archiving.

```sh
export TB_RUN_ID=repeat919
bash turtlebench/v6/run.sh
python -B -m turtlebench.v6.collect "$TB_RUN_ID" --archive
python -B -m turtlebench.v6.collect "$TB_RUN_ID" --replay
python -B -m turtlebench.v6.repeats "$TB_RUN_ID"
python -B -m turtlebench.v6.analyze --archive "turtlebench/v6/results/$TB_RUN_ID" --out deps/repeat919
python -B -m turtlebench.v6.review "$TB_RUN_ID" --comparison deps/repeat919/comparison.json --out deps/repeat919.html
```
