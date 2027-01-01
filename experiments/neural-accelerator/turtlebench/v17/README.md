# TurtleBench V17 through V25

[Interactive viewer](index.html) · [Ten suites](results/v17live/episodes.csv) · [All iterations](results/v17curve/versions.csv) · [Selection record](freeze.json) · [Diagnosis](DIAGNOSIS.md) · [Onboard setup](port/README.md)

**V23 passed 1,405 of 2,327 Minecraft episodes (60.4%), up from 1,204 for V14 (51.7%).** It met all six preset checks and fit on the 7 MB disk. The planned V17 comparison did not show a gain on the new Boundary suite. We continued to V25, selected V23 on development data and left the existing default unchanged. The largest gains were on two-choice instructions with spatial tests, misleading language or reversed clauses. General routines and difficult unfamiliar rules remain limiting.

## The ten Minecraft suites

Each policy saw the same 2,327 cases in fresh Harbor sessions. The grader used Minecraft's observations and final world state, command receipts and stopping behavior. A changed layout or a reworded command is a separate episode. Gains and losses compare each successor with V14 on the same cases.

| Suite | Episodes | V14 | V17 | V23 | V17 gains / losses | V23 gains / losses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 319 | 307 | 307 | 307 | +0 / −0 | +0 / −0 |
| Contrast | 480 | 66 | 66 | 66 | +0 / −0 | +0 / −0 |
| Sealed | 120 | 16 | 16 | 16 | +0 / −0 | +0 / −0 |
| Rules | 160 | 24 | 24 | 23 | +0 / −0 | +0 / −1 |
| Transfer | 128 | 8 | 8 | 8 | +0 / −0 | +0 / −0 |
| Lab blind | 96 | 79 | 84 | 89 | +5 / −0 | +10 / −0 |
| Order | 256 | 151 | 205 | 218 | +54 / −0 | +67 / −0 |
| Spatial | 256 | 232 | 235 | 256 | +23 / −20 | +24 / −0 |
| Grammar | 256 | 170 | 147 | 194 | +2 / −25 | +24 / −0 |
| Boundary · new | 256 | 151 | 146 | 228 | +11 / −16 | +77 / −0 |
| **All episodes** | 2,327 | 1,204 | 1,238 | 1,405 | +95 / −61 | +202 / −1 |

V23 converted **202 failures into passes and lost one earlier pass**. V14 reproduced all 2,071 archived grades from the nine prior suites. V23 held Original within two percentage points of V14, increased the pooled score on the other eight prior suites, held or improved on complete Order, Spatial and Grammar assignments, and improved on Boundary. V17 met four checks and missed Grammar and Boundary.

**The one V23 regression was instructive.** [Rules case `if-industry-09-a-4`](results/v17live/rules/v23/combined.json) asked whether the sums of distances to the left and right of center were equal. A lone gold block was two cells to the left. V23 compared center and right counts, got 0 = 0 and dug left. V14 compared center with both sides, got 0 ≠ 1 and correctly dug above. Neither program actually summed distances. A correct action did not mean V14 understood the requested operation.

### Holding the job fixed across both word orders

A single pass can reward the wrong rule. On four suites we require the same goal assignment to pass on **both layouts in both clause orders**. In each suite there are 32 pairs of layouts and two assignments per pair. Equally weighting the resulting 64 assignments answers a different question from counting 256 individual passes.

| Assignments with all four passes | V14 | V17 | V23 |
| --- | ---: | ---: | ---: |
| Order | 22/64 | 43/64 | 50/64 |
| Spatial | 52/64 | 53/64 | 64/64 |
| Grammar | 32/64 | 20/64 | 42/64 |
| Boundary | 20/64 | 17/64 | 49/64 |

**Primary comparison.** V17 finished two Boundary assignments that V14 missed and lost five that V14 completed. The change was −4.69 percentage points, with a paired 95% interval from −15.63 to +6.25 and a two-sided swap p of 0.625. This experiment did not establish a V17 improvement.

**Development winner.** V23 retained all 20 of V14's completed Boundary assignments and gained 29. The descriptive change was +45.31 points, with a paired interval from +32.81 to +59.38. All eight wording families improved. V23 passed every one of the eight episodes on 24 of the 32 layout pairs, versus 10 for V14 and eight for V17. That stricter test includes **two different goals from the same starting scene**.

The [protocol](PROTOCOL.md) fixed selection and the primary test before evaluation. The [paired analysis](results/v17live/comparison.json) takes 20,000 bootstrap draws of whole layout pairs within each group and swaps signs by layout pair. All other estimates are descriptive. Repeated wording can correlate errors across layouts. Grouping instead by the eight phrase templates gives p = 0.50 for V17 and p = 0.0078 for V23. Neither approach measures generalization to unrestricted player messages.

## What changed

The [reader](policy.py) learns two labels per token. One assigns its role as background, comparison, command or answer cue. The other encodes a concrete meaning such as a material, direction, inequality or verb. The network uses a local window of five to nine tokens. The [decoder](frame.py) selects a single continuous comparison span by scoring candidate words with their predicted roles. It keeps operands and arithmetic in that span and keeps commands and cues in their predicted regions. The learned slot network assigns the two jobs to true and false together, even if the false clause comes first.

```text
Instruction → learned regions and semantic labels
                  ├─ signed operands and spatial filters ──┐
                  └─ two explicit goals with answer cues   │
Opening block scan and inventory → counts → comparison ───┤
                                                          ↓
                     true goal or false goal → one job → motor → turtle API
```

Each goal stores its verb, direction, optional material, source words, relative target cell, intended effect and final displacement. For “place glass above”, the target is (0, 1, 0) in forward, up, right coordinates, the cell should contain glass and the turtle should finish at (0, 0, 0). For “move right” the target and final displacement are both (0, 0, 1). These fields are derived from the learned labels. The motor receives the job corresponding to the selected goal. It does not plan by searching over desired world states.

The controller commits once at the opening observation. It uses the raw block panel and inventory for the comparisons in this study. Entity sensing remains available to the general controller. If it cannot compile a full two-choice program it uses the unchanged [V14 stack](../v11/README.md). This keeps the earlier general controller for mining routes, construction, refueling and other routines. The work changes how the turtle reads conditional instructions. It adds no new motor skills, long-term memory or general recovery planner. The model receives neither reference labels nor a benchmark identifier, target world or answer key.

## What the sealed suite exposed

[Boundary](sealed/README.md) fixes total material counts and swaps two cells so that the correct action reverses. Each pair uses either reversed assignments of the same jobs or two disjoint job lists. Half the wording templates put an answer cue before the command and half after it. The independent reference passed all 256 episodes.

| Complete assignments by context | V14 | V17 | V23 |
| --- | ---: | ---: | ---: |
| Neutral dispatch note | 14/16 | 11/16 | 16/16 |
| Old reading to disregard | 0/16 | 0/16 | 6/16 |
| Canceled command | 0/16 | 0/16 | 15/16 |
| Comparison after both outcomes | 6/16 | 6/16 | 12/16 |

The groups use different conditions and layouts. Their score differences cannot be attributed to the note alone. The [semantic audit](diagnosis.json) also examines the condition and both goals against independent labels on 128 distinct prompts. Including fallback, the number of matching programs rose from 41 for V14 and 38 for V17 to 97 for V23.

**Did it do what it chose?** The [goal audit](effects.json) transforms each selected goal from local coordinates using the opening heading and independently checks the target cell or occupancy and final position in the game receipt. V17 carried out all 116 explicit choices, but 29 failed the task. V23 carried out all 196 of its explicit choices and all passed. Its fallback completed 32 of the remaining 60 episodes. Acceptance is selective, so this does not establish a 100% reliable reader.

**Did it understand the rule?** V23 passed both layouts for five prompts with incorrect programs. For example, an obsolete note about the farthest row caused it to count only far-left gold instead of all left gold. An offline swap in `boundary-15-a-1` changes the reference decision to moving forward while the model still chooses left. The [viewer](index.html#whatIf) shows these counterexamples. They were never scored as additional Minecraft trials.

Across all ten suites, V23 produced explicit goals in 814 of 2,327 episodes. It realized all 814 effects and final positions. The grader accepted 812. The two wrong choices occurred on Rules. It never used the new reader on Original, Contrast, Sealed or Transfer. V17 realized 644 of 646 chosen goals and passed 558. Its two execution misses both occurred on Grammar pair 09. The controller selected a downward move and the motor moved back.

**Which components helped?** The [offline interventions](components.json) score job choices on the same opening observations. Removing the learned mask took V23 from 228 to 202 correct Boundary jobs. Substituting V14’s slot network left 224 correct. Assigning the first command to true regardless of its cue left 130. On V17, removing the mask actually improved this count from 146 to 168. The segmentation has to be accurate enough to help. The goal fields themselves are deterministic and their independent causal effect was not isolated.

The next experiment should target false inclusions in the comparison and unsupported operations. V23 labeled all 2,724 required Boundary comparison tokens correctly, but included 618 extra tokens. Supplying all reference roles offline recovered 25 additional correct programs on Boundary and none on Grammar. Those privileged results diagnose the bottleneck. They carry no Minecraft credit. Future work should use fresh training material and a new blind test because the present cases have now been inspected.

## Learning curve and stopping

All nine new readers were trained on generated text with token, role and slot supervision. [Four training partitions](language.py) contain 16,000, 12,000, 12,000 and 12,000 instructions. Each group of four keeps the underlying comparison while varying job assignment and order. The 52,000 unique prompts thus represent 13,000 such groups. V17 uses the first part. V18 adds alternative cue positions and tests at the end. V19 and V20 see more distractors. The final part adds misleading instructions and protected materials, including fully formed commands the reader must ignore.

We tested candidates on [synthetic development scenes](development.py) with 128 layout pairs, 256 competing assignments and 1,024 rollouts per model. The earlier development set was logged separately. All candidates kept the older route on all 2,822 eligible general development prompts. Each fit on the 7,000,000-byte disk. The primary ranking used four-pass assignments, then episode count, then the earlier version.

| Model | Instructions | Local window | New trainable parameters | New dev / 256 | Earlier dev / 256 |
| --- | ---: | ---: | ---: | ---: | ---: |
| V14 baseline | 58,000 | — | — | 33 | 256 |
| V17 | 16,000 | 5 | 39,312 | 41 | 216 |
| V18 | 28,000 | 7 | 61,696 | 93 | 256 |
| V19 | 40,000 | 7 | 62,704 | 173 | 256 |
| V20 | 40,000 | 9 | 71,920 | 166 | 256 |
| V21 | 52,000 | 7 | 64,000 | 212 | 256 |
| V22 | 52,000 | 9 | 73,216 | 225 | 256 |
| V23 | 52,000 | 7 | 80,040 | **229** | 256 |
| V24 | 52,000 | 9 | 92,584 | 203 | 256 |
| V25 | 52,000 | 5 | 54,784 | 166 | 256 |

V22 passed more development episodes than V23, 952 versus 942. V23 won because its successes were more consistent across both layouts and word orders. Its reader emphasizes tokens carrying semantic labels, uses less neighbor masking and trains binding with clean labels. The [training recipes](fit.py) vary multiple factors, so these differences do not isolate a single cause. V24 and V25 both fell short of a one-point improvement over the best result. That triggered the stopping rule. This is a local plateau for the tested recipes.

We locked the [V17 checkpoint](policy.npz), [V23 checkpoint](challenger.npz), [other iterations](iterations/), [development decisions](decisions.json.gz) and training metadata before opening evaluations. Only V17 and V23 plus the V14 baseline ran on all ten suites. The [post-freeze curve](CURVE.md) includes the seven other candidates on Grammar and Boundary. Those outcomes did not affect selection. V22 led Boundary with 52 of 64 assignments, three ahead of V23, but trailed it on Grammar by two. The combined descriptive counts for these two suites were 92 for V22, 91 for V23, 86 for V24 and 70 for V25. V22 did not run the other eight suites. These scores support stopping this series without treating the small difference between V22 and V23 as decisive.

## Isolation and verification

The nine older suites informed the research question through past results. They were reserved for regression testing and excluded from this round of fitting and selection. Only Boundary was newly blind. Its [manifest](sealed/manifest.json) was sealed before selection. The generators read exclusion fingerprints. The [cross-suite audit](splits.json) found no normalized prompt matches with training or development, no matched development geometry or observation vectors, and no common development panel footprints on Grammar or Boundary. The [separate seal audit](sealed/audit.json) also checks condition and cue overlap. Common vocabulary, primitive actions and the physical panel format are intentional.

The [main archive](results/v17live/comparison.json) covers 6,981 policy sessions and 256 reference sessions. The [supplement](results/v17curve/summary.json) adds 3,584 policy sessions. **10,821 sessions** ran in nine Minecraft Java 1.21.1 GameTest worlds batched through Harbor. CC:Tweaked performed every turtle action. Host inference used live observations including pose and task hardware information provided by the harness. Beacon-related episodes used standard ticks. The rest used a 5 ms tick target. These timings are unsuitable for forecasting normal play.

The 44 tests passed. Replaying the archived logs reproduced 38,179 policy decisions in the main run and 12,735 in the supplement, 50,914 in total. Reference actions are excluded from that count. A second deterministic fit reproduced the nine checkpoints, training measurements and development decisions byte for byte.

Five [separate onboard runs](port/README.md) used an advanced turtle, pickaxe, mobile scanner and numerical accelerator. V17 returned to its fuel chest and resumed work, completing a twelve-block tunnel with 12 raw iron and 61 fuel in 29.359 seconds. It solved one of two additional display trials. It omitted “right” from the condition and dug overhead twice. V23 solved both in 32.681 and 18.845 seconds. All times include startup on a busy shared host. V23 was not tested onboard on the fuel task. Both Lua implementations matched the 194 sampled Python decisions apiece under the parity test. All 55 live onboard decisions including stops matched replay.

The [disk exports](port/export.py) include the earlier stack and runtime. V17 costs 4,710,900 bytes and V23 costs 4,875,325, leaving 2,124,675 bytes on the custom 7 MB disk with V23 installed. Neither fits on the standard internal drive. The ZIPs are libraries loaded from the disk. The [GameTest driver](../v8/port/startup.lua) is separate and guards digging in the demonstration.

### Reproduce

Start in the experiment root with the [project environment](../README.md), [Minecraft setup](../mc_harbor/README.md) and [onboard dependencies](../onboard/README.md). Keep Python assertions enabled. These commands verify the archived run without launching Minecraft.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/v17 -t .
python -B -m turtlebench.v17.sealed.design --check
python -B -m turtlebench.v17.sealed.audit --check
bash turtlebench/v17/train.sh --check
python -B -m turtlebench.v17.splits --check
python -B -m turtlebench.v17.collect --replay --workers 4
python -B -m turtlebench.v17.curve --replay
python -B -m turtlebench.v17.curve --check
python -B -m turtlebench.v17.diagnosis --check
python -B -m turtlebench.v17.components --check
python -B -m turtlebench.v17.effects --check
python -B -m turtlebench.v17.review --check
```

To repeat the in-game evaluation with new run names, start with the pinned Minecraft cache and running Docker daemon. Running the primary worlds sequentially uses less RAM. The supplemental script starts two more worlds and archives their results.

```sh
for i in 0 1 2 3 4 5 6; do
  TB_RUN_ID=repeat17 bash turtlebench/v17/run.sh "$i" || exit 1
done
python -B -m turtlebench.v17.collect repeat17 --archive
python -B -m turtlebench.v17.collect repeat17 --replay --workers 4
TB_RUN_ID=repeatcurve17 bash turtlebench/v17/curve.sh
python -B -m turtlebench.v17.curve repeatcurve17 --primary repeat17 --compare
```
