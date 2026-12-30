# Which training examples help V4 generalize?

[Full 319-case Minecraft follow-up](full/README.md) · [Interactive curves and Minecraft results](index.html) · [Paired test episodes](results/test.csv) · [Scores by instruction](results/by_prompt.csv) · [Live evidence](live/README.md)

**Prioritize new instructions on paired tasks for the next small data collection.** When both the site and the instruction were new, adding wording beat adding layouts by **15.6 percentage points on test** and **3.8 points on validation**. The effect varied substantially with the prompts. The original V4 already solved all 432 new-layout tests with familiar wording. These particular layouts leave little room to measure a spatial improvement.

Keep the released V4 as a comparison checkpoint. The wording-trained models consistently mistook one request for a level walkway for an instruction to build stairs. This study covers six tasks and does not establish an upgrade across the original suite.

## Equal-budget comparison

Each cell below gives the mean **fraction of whole tasks passed**, not the fraction of actions classified correctly. Each offline condition crosses 36 physical sites with two goals per site and six wordings per goal. The same 432 episodes are reused across checkpoints. The parent is a single published model. The other rows average three paired training seeds. The two Minecraft columns count real CC:Tweaked sessions per model, using only the first seed for each continuation.

| Training change | Validation, both new | Test, new layout | Test, new wording | Test, both new | Minecraft, planned | Minecraft, follow-up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Untouched V4 | 80.1% | 100% | 81.3% | 78.9% | 19/24 | 11/12 |
| Replay familiar examples | 81.0% | 100% | 80.1% | 79.2% | 19/24 | 11/12 |
| New layouts | 80.6% | 100% | 79.8% | 79.1% | 18/24 | 11/12 |
| New wording | 84.3% | 100% | 95.3% | 94.7% | 24/24 | 11/12 |
| Both changes | 83.1% | 100% | 95.6% | 95.4% | 24/24 | 11/12 |

On the joint test the wording-only model passed 409, 407 and 411 tasks. Layout-only passed 345, 349 and 331. Compared with replay, adding wording gained 15.4 points. Adding layouts alone changed success by −0.2 points. Combining both interventions added 0.8 points over wording alone.

The paired wording versus layout gap ranged from +13.4 to +18.5 points across seeds. A crossed bootstrap gave a much wider **+1.9 to +30.1** point central 95% range. Within each of the three domains we resampled the 12 site indices and six wording indices independently with replacement, keeping both intents, all arms and all seeds together. The 5,000 draws describe sensitivity to the selected sites and phrasings. They cannot account for unseen task families, other authors or other world generators. [Paired effects, interaction and per-family scores](results/analysis.json)

## What went wrong in the game?

Each physical start supports two different goals. The agent receives the instruction and current observation. It has no access to the correct plan or grading target. The initial Minecraft panel used four of the six test phrasings in each family, fixed before fitting. Across the 24 matched starts, wording-only beat layouts on six, lost none and tied on 18. All five V4 failures followed the exact plan for the other goal at that site. [Planned pairs](live/results/pilot/paired.csv) · [Raw model inputs, scores and actions](live/results/pilot/generalization/submission.json)

One held-out bridge instruction was missing from that panel.

> Start a horizontal walkway immediately below you. Keep extending it forward until every block is used, then wait above its farthest tile.

V4 got this right on all 12 offline sites. For each of the two arms trained with new wording, all 36 site and seed combinations built stairs. After finding that failure, we ran the two omitted wordings in every family on separate Minecraft starts. In the game V4 placed a block and moved forward. Both wording-trained models placed a block and went up. All five scored 11/12 overall in this **post hoc** check. V4, replay and layout missed a tunnel instruction instead. [Follow-up pairs](live/results/supplement/paired.csv) · [Raw traces](live/results/supplement/generalization/submission.json)

Harbor ran two jobs in Minecraft Java 1.21.1 with CC:Tweaked 1.123.0, one real turtle session per case and checkpoint, 180 sessions total. The server tick interval was 5 ms for correctness testing. The host ran the policy, each command went through the real turtle API and a separate Docker verifier used server receipts and terminal state. Every live action sequence and verdict matched its corresponding offline rollout. The larger offline panels are deterministic diagnostics using the training world model. No Harbor scores come from simulation.

## What the training curve missed

The [published head](../models/unified.json) has 102,820 trainable parameters. It saw 9,303 decisions in 1,238 trajectories, each paired with six phrasings. The 55,818 rows reduce to 4,062 distinct combinations of exact instruction, 197 observation bits and action before noise. All 319 historical Minecraft trials began with a sensor vector present in V4 training, even though none had exactly the same physical start. All 14 failures used unseen goal strings. These observations motivated the study. [Overlap audit](audit.json)

We replayed V4 training from its published parent and recovered all 22 epoch states. Per-epoch training counts and final parameter arrays matched exactly. The validation set was created after V4 was published, so this is a retrospective curve. Epoch 5 first matched every training action. On validation with both factors new it got 3,463/3,600 teacher actions right and passed 344/432 whole tasks. At epoch 22 it got 3,462/3,600 and passed 346/432. Validation peaked at 354/432 at epoch 8. No test checkpoint was chosen from that curve. [All validation epochs and final test scores](results/curve.csv)

All 12 continuations still classified every original training row correctly. Replaying the observations from the 305 previous successful Minecraft traces revealed changes to 3, 6 and 3 paths for the wording-only models, in the column and blocked families. A changed action flags a potential regression. A [subsequent Minecraft run](full/results/full319/summary.md) grades the resulting trajectories for seed 1901. [First changed decisions by checkpoint](results/retention.json)

## Experimental design and limits

* The three site types pair level bridge with rising stairs, trunk harvesting with and without chest delivery, and tunneling with mining just the first ore. All sites have ore in the ore pair. This does not test when to abstain. Beacon, fuel return and other families remain outside this comparison.
* The [design](results/design.json) uses 36 new physical sites and 36 new instructions per split. Each new site's starting 197-bit observation differs from V4, the historical benchmark and the other splits. Later frames can recur. For example, test shares 99 of its 504 unique family, observation and action triples with validation. The original matched sites collapse to only four initial vectors. [Coverage](results/coverage.json)
* The layout intervention varies length, stone at the sides and overhead blocks within existing templates. It preserves headings, material types and fuel. The [new prompts](wording.json) include more detailed instructions. They average 21.5 words in the augmentation set versus 13.6 in replay. Exact normalized strings are disjoint, though vocabulary and patterns can recur. The comparison measures the whole wording intervention, including length and specificity.
* The four arms start at the same final V4 head. The 512-value TACT encoder, normalization and 197 sensor features are fixed. Each epoch combines 456 teacher decisions times six wordings with 2,736 rows sampled from the V4 corpus. The joint action counts by family are identical across arms. Within each seed all arms share replay indices, batch order and noise. AdamW runs for six fixed epochs, 22 updates per epoch. All seeds are included. [Training manifest and hashes](results/training.json) · [Checkpoints](weights)
* The offline evaluator separately scores next actions on teacher observations and executes greedy decisions from the start until stop, a failed command or budget exhaustion. A pass requires the target world, inventory, fuel and pose, an explicit stop and no unauthorized edits. It never feeds the teacher's next state to a rollout. The parent test is recorded once in [test.csv](results/test.csv). The curve file uses that parent as epoch zero on validation.
* A stronger next test would collect independently authored short and long commands and use layouts where changing a sensor reading must change the next action. Examples include a blocked path requiring a detour and an ore request where no ore is present. Reserve fresh test prompts before training against any failures shown here.

## Reproduce

Work from the neural-accelerator directory using the [CPU setup](../README.md#regenerate-models-and-tasks). The first commands check saved data and every final model without starting a server or retraining.

```sh
export PATH="$PWD/deps/harbor/bin:$PATH" PYTHONPATH="$PWD"
export TACT_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B -m turtlebench.generalization.audit --check
python -B -m turtlebench.generalization.diagnose --check
python -B -m turtlebench.generalization.evaluate --check
python -B -m turtlebench.generalization.retention --check
python -B -m turtlebench.generalization.live.supplement --check
python -B -m turtlebench.generalization.live.collect pilot --replay
python -B -m turtlebench.generalization.live.collect supplement --replay
python -B -m turtlebench.generalization.analyze --check
python -B -m turtlebench.generalization.review
```

For a fresh fit, use a separate copy. The following commands regenerate study files in place and keep intermediate epoch arrays under the ignored deps directory. The original V4 weights and corpus stay untouched. To generate independent Harbor trials, follow the [live instructions](live/README.md). The comparison and HTML use the archived pilot and supplement by name.

```sh
python -B -m turtlebench.generalization.design
python -B -m turtlebench.generalization.reconstruct
python -B -m turtlebench.generalization.train
python -B -m turtlebench.generalization.evaluate
python -B -m turtlebench.generalization.diagnose
python -B -m turtlebench.generalization.retention
python -B -m turtlebench.generalization.analyze
python -B -m turtlebench.generalization.review
```
