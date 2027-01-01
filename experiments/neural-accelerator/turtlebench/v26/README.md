# TurtleBench V26–33 · Arithmetic and unsupported requests

[Open the offline inspector](index.html) · [All 2,583 matched cases](results/v26live/episodes.csv) · [Model iterations](results/v26curve/versions.csv) · [Raw results](results/v26live/comparison.json) · [Onboard tests](port/README.md)

**Keep V23 as the default.** V26 gained 90 episodes across the eleven suites, including a large improvement on arithmetic, but it lost 22 previously solved cases and missed half the required stops. The development winner V31 detected more unsupported requests and lost 269 older passes. Neither met the [preset replacement criteria](PROTOCOL.md).

## Eleven suites in Minecraft

Each cell counts successful episodes in the same set of starts. No version was retrained or selected on the results below.

| Suite | Episodes | V23 | V26 | V31 |
|---|---:|---:|---:|---:|
| Original | 319 | 307 | 307 | 304 |
| Contrast | 480 | 66 | 66 | 65 |
| Sealed | 120 | 16 | 16 | 16 |
| Rules | 160 | 23 | 23 | 26 |
| Transfer | 128 | 8 | 6 | 6 |
| Blind | 96 | 89 | 89 | 89 |
| Order | 256 | 218 | 218 | 65 |
| Spatial | 256 | 256 | 256 | 256 |
| Grammar | 256 | 194 | 194 | 194 |
| Boundary | 256 | 228 | 208 | 118 |
| **Prior ten** | **2,327** | **1,405** | **1,383** | **1,139** |
| Math, newly sealed | 256 | 82 | 194 | 216 |
| **Combined** | **2,583** | **1,487 (57.6%)** | **1,577 (61.1%)** | **1,355 (52.5%)** |

The pooled score weights every episode equally. V26 passed five of nine checks. It lost older passes overall and lost complete Boundary assignments (49 to 45 of 64). It also missed both refusal thresholds. V31 met four checks. It fell to 27 of 64 on Boundary and dropped from 50 to 14 of 64 on Order. The refusal checks apply to supported and unsupported Math separately.

### Regression audit

The [per-case comparison](regression.json) found **identical V23 openings and outcomes across all 2,327 older episodes** against the previous archive. Four command sequences differed. On the new matched starts, every older V23 pass that V26 or V31 lost was an explicit refusal.

* V26 abstained on 77 older episodes. It lost 20 Boundary passes by labeling “yesterday” in a discarded note as required evidence. Two incomplete expressions cost it two Transfer passes.
* V31 abstained 320 times on the older suites. It used arithmetic on four Rules episodes and gained three passes. Of its 269 losses, 153 involved “world” in the Order introduction, 102 involved “started” in the Boundary closing instruction, and eight involved “next”. Three fuel-return instructions triggered on “up” in “top up”. One Contrast loss involved “front” and two Transfer losses came from incomplete expressions.
* The development retention test covered earlier general prompts and the previous development set. It missed failures on recurring words in other framing styles. A single broad retention percentage concealed a severe failure concentrated in a few instruction families.

## Can it calculate the right job?

The new suite has 32 pairs of displays with a single exchange of materials per pair. Each pair gets two job assignments and two clause orders per assignment. Answerable tests flip truth between the two displays. Unsupported tests give no justification for either job. An assignment passes only when **both layouts in both orders** succeed. A reference plan passed 256/256 on fresh starts.

| Minecraft outcome | V23 | V26 | V31 |
|---|---:|---:|---:|
| Products and scaling, complete /16 | 2 | 13 | 14 |
| Absolute differences, complete /16 | 0 | 15 | 14 |
| Horizontal distance sums, complete /16 | 0 | 12 | 12 |
| **Supported assignments, complete /48** | **2** | **40** | **40** |
| Supported episodes passed /192 | 80 | 162 | 160 |
| Explicit false refusals /192 | 0 | 30 | 32 |
| Unsupported assignments, complete /16 | 0 | 8 | 14 |
| Correct immediate stops /64 | 2 | 32 | 56 |
| Explicit refusals on unsupported /64 | 0 | 32 | 56 |
| **Math episodes passed /256** | **82** | **194** | **216** |

The **primary test** was V26 versus V23 on the 48 answerable assignments. V26 gained 39 and lost one, a difference of **+79.2 percentage points**. The 95% stratified paired bootstrap interval was +60.4 to +93.8 points across 20,000 draws. The two-sided paired swap test gave p = 0.00000286. Both analyses cluster by the 24 underlying layout pairs. The sample contains only eight pairs per family and repeated wording patterns. All other comparisons are descriptive.

The [program audit](DIAGNOSIS.md) independently checked what the models calculated. Out of 96 distinct answerable instructions, V23 had zero confirmed equivalent programs, V26 had 81 and V31 had 80. All 40 complete answerable assignments for both new models had matching rules and action bindings. V23 passed both layouts for four instructions using incorrect programs. Passing a single world can hide that error.

## Why stopping still fails

The unsupported verifier requires exactly `["stop"]`, no turtle calls and an unchanged world. V23's two correct stops were incidental. V31 gained 24 correct stops over V26 but lost two answerable passes. **Neither new version met the required 90% correct stops and at most 5% false refusals.** V31 missed eight historical requests asking about iron blocks yesterday. On answerable instructions, all of V26's 30 mistakes and all of V31's 32 mistakes were refusals. On all 168 Math episodes where V31 chose a physical job, the [goal effect check](effects.json) found that the target change or movement and end position matched that job. Eight of those jobs were unjustified.

| Unsupported source | V23 stops /16 | V26 stops /16 | V31 stops /16 |
|---|---:|---:|---:|
| Earlier readings | 0 | 16 | 8 |
| Future readings | 2 | 8 | 16 |
| Outside the scan | 0 | 0 | 16 |
| Division by zero | 0 | 8 | 16 |

**A word in the wrong place.** V31 marked “started” in “Leave the heading and selected slot as they were when you started” as missing evidence. This was the sole active warning tag for 24 answerable episodes and 24 unsupported episodes. That explains why even a matching refusal code can be misleading. The other eight answerable refusals had an incomplete expression. V26's false refusals came from incomplete expressions (24) and incomplete action pairs (6).

The [first-action replay](ablation.json) masks the warning label while keeping the inputs, weights, other labels and boundaries fixed. Masking it only outside the main comparison interval changed 24 V31 answerable refusals into actions. It also made V31 act on 16 of the unsupported cases it previously handled correctly. Masking the label everywhere changed those numbers to 24 and 32. V26 changed zero and 24 respectively under full masking. This is a post-run diagnostic on the first decision only. It adds no Minecraft passes.

The next useful test would pair the same temporal language in two roles, once inside an operand and once in a reminder about the finishing pose. Train the model to identify **which input a phrase qualifies**. Check it on fresh examples that require a specific evidence source, alongside instructions the turtle can answer. The large development-to-test gap makes an additional fresh validation grammar more useful than more updates on the saturated development distribution.

## What changed

V26 adds a learned reader to the [frozen V23 controller](../v17/policy.py). V23 still handles goals the reader leaves alone. The earlier TACT encoder, goal binding network and motor are frozen. Training updates the new token classifier. A small interpreter does the arithmetic. This is a hybrid controller with a fixed action vocabulary and a fixed expression grammar.

```text
request ─→ local embeddings → hidden layer → four region logits and semantic tags
                                      │
                         active comparison, cues and two actions
                                      │
                    ┌─────────────────┼────────────────────────┐
           no arithmetic trigger   recognized refusal       two expressions
                    │                 │                        │
                   V23             stop now          measured quantities ← scan
                    │                                   compare both sides
                    │                                        │
                    │                           V23 true and false job slots
                    │                                        │
                    └────────────────→ existing motor ← selected goal
                                             │
                                     turtle API command
```

* **Input.** The policy gets the instruction and live observation. The opening scan supplies relative blocks and items, fuel, pose and heading. The arithmetic path converts same-height palette blocks to turtle-relative coordinates and reads inventory counts. It does not use entity detections for these calculations. The runner retains identifiers, answers, reference plans and grading targets separately.
* **Reader.** V26 has 39,154 trainable parameters with a five-token window. V31 has 95,611 with nine tokens. Each has an embedding lookup, flattened context, a linear layer with SiLU and a projection supervised by two cross-entropy losses. Per-token labels cover background, test, action and cue plus semantic tags. [Training](fit.py) uses 640 token positions per update with optional resampling and neighbor masking. [Program construction](logic.py) binds one condition and two actions to the previous slot network.
* **Operations.** Each side can contain a measured quantity, a literal, one binary operation or a distance sum. Supported operations include integer product, scaling by two through four, absolute difference, smaller or larger value, integer division, remainder, addition and subtraction. A distance sum adds absolute column offsets from the center line after filtering a material by region. No search, arbitrary nesting or symbolic algebra is provided.
* **Stopping.** A predicted unavailable-evidence tag in an active conditional request, invalid expression, incomplete pair of goals or zero divisor can produce a dedicated stop. The model can miss a novel operator or an unsupported goal entirely and fall back to V23. This mechanism cannot guarantee safe refusal for arbitrary requests.
* **Coverage.** The new live suite measures products and scaling, absolute differences, horizontal distance sums, missing readings and undefined division. Positive minimum, maximum, integer division and remainder have development and unit checks only. The [suite description](sealed/README.md) documents the restrictions.

## Training and isolation

The ten historical suites motivated the experiment through earlier results. All ten were held out during this round. Math was independently written and sealed before fitting. Its [manifest](sealed/manifest.json) pins the fixtures and verifier. The training and development generators could consult fingerprints to reject overlaps. The [cross-suite audit](splits.json) checks all 11 suites against normalized training and development prompts and development geometry and legacy observation vectors. It also checks display footprints on Grammar, Boundary and Math. The [Math audit](sealed/audit.json) separately covers cue and condition fragments. All those intersections were empty. Shared primitive actions, words and scan format are intentional. After publication all 11 sets should be treated as regression data.

The [generator](language.py) writes five cumulative partitions of 12,000 unique prompts with token labels, in clause-order pairs. It mixes older tasks with arithmetic, irrelevant history, inaccessible information and requests to avoid guessing. The fifth partition varied time references and added distractors about retired readings after V29 missed past evidence. It did not use the sealed texts. [Development](development.py) uses 128 layout pairs and 256 assignments with 1,024 simulated episodes, including 64 assignments requiring refusal. Model choice used those results. A separate 2,822-request probe required 98% retention of the older route. The previous development suite was reported separately.

[Protocol](PROTOCOL.md) · [All recipes and hashes](freeze.json) · [Development decisions](decisions.json.gz) · [Frozen weights](policy.npz) · [V31 weights](challenger.npz) · [Other readers](iterations/)

| Model | Prompts | Window | Hidden | Focus | Dev complete /256 | False stops /768 | Missed refusals /256 | Prior dev /256 |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| V23 | baseline | | | | 45 | 0 | 256 | 229 |
| V26 | 12,000 | 5 | 80 | Uniform | 170 | 200 | 48 | 229 |
| V27 | 24,000 | 7 | 96 | Semantic labels | 212 | 140 | 32 | 220 |
| V28 | 36,000 | 7 | 112 | Operators | 242 | 24 | 32 | 229 |
| V29 | 48,000 | 7 | 112 | Semantic labels | 248 | 0 | 32 | 229 |
| V30 | 60,000 | 7 | 112 | Operators | 244 | 44 | 0 | 229 |
| **V31** | 60,000 | 9 | 112 | Semantic labels | **256** | **0** | **0** | 229 |
| V32 | 60,000 | 5 | 96 | Boundaries | 209 | 96 | 0 | 229 |
| V33 | 60,000 | 9 | 80 | Semantic labels | 228 | 80 | 32 | 229 |

False stops and missed refusals in this table refer to the explicit detector. V23 has no such detector. A correct stop can also occur incidentally. The ranking used complete assignments, then successful episodes, then the earlier version. V31 retained 2,802 of the 2,822 general prompts on the older route. V32 and V33 each improved the running best by less than one percentage point. The search stopped there. Development saturation does not establish a general performance ceiling. These sequential runs changed multiple factors and used one seed per recipe.

Selection and all readers were frozen before any Minecraft scoring. The [post-selection comparison](CURVE.md) runs the six remaining readers on Boundary and Math only. No held-out number drove a subsequent training choice.

## What ran in Minecraft

The [primary archive](results/v26live/comparison.json) covers 7,749 policy sessions and 256 reference sessions. The [supplement](results/v26curve/summary.json) adds 3,072 policy sessions. Across both runs, **11,077 sessions** ran in nine Minecraft Java 1.21.1 GameTest worlds using CC:Tweaked 1.123.0. Each Harbor trial batches many reset turtle episodes. The agent rotates profile order. The verifier checks the opening, command receipts, final world and stopping condition. All primary results compare freshly executed policies on identical openings. The ten older test sets were not used to choose a model.

In these jobs inference ran on the host. A real ComputerCraft turtle executed the primitive commands. Live sensors, pose and hardware information supplied by the harness contributed to observations. Beacon-related sessions used normal ticks. Other worlds targeted 5 ms ticks. The [episode table](results/v26live/episodes.csv) reports wall milliseconds under shared load. These times do not predict normal gameplay. The [iteration table](results/v26curve/versions.csv) includes the extra versions on Boundary and Math.

The [supplemental results](CURVE.md) illustrate the selection problem. V27 solved all 48 supported assignments and rejected 56 of 64 unsupported episodes. It substituted local iron blocks for the contents of another player's private inventory on all eight remaining episodes. It also fell from 49 to 47 complete Boundary assignments. Nine other suites were not run for V27. V30 stopped on all 64 unsupported episodes while falsely refusing 40 answerable ones. None of the additional candidates cleared the measurable requirements on these two suites.

Both archives replayed successfully with **39,329 primary and 9,546 supplemental model decisions**, 48,875 total. The reference plan made another 780 decisions. The deterministic repeat reproduced all eight checkpoints, training measurements and development logs byte for byte. All 45 automated tests passed.

### Onboard execution

The [standalone tests](port/README.md) use real Lua inference on an advanced turtle with the custom pickaxe, mobile scanner and numerical accelerator setup. The disk payloads charge 5,044,918 bytes for V26 and 5,272,615 for V31, including the previous stack. Both fit the custom 7,000,000-byte disk. The GameTest startup driver is separate. These are model libraries for that environment and require the corresponding mods. A vanilla turtle cannot run this payload.

The [V26](port/parity.json) and [V31](port/challenger-parity.json) Cobalt checks matched all 454 sampled Python decisions apiece, including every Math opening. Those parity checks share pooled encoder vectors. The separate [GameTest evidence](port/attempts.json) tests loading and running the entire stack. Startup failures are listed alongside completed trials. Each retry used the identical disk and fixture.

| Full cold turtle program | V26 seconds | V31 seconds | Verified behavior |
|---|---:|---:|---|
| Two near gold blocks | 20.920 | 5.382 | Double 2 is below 5, dig above |
| Three near gold blocks | 10.821 | 5.427 | Double 3 exceeds 5, dig forward |
| Two blocks, yesterday | 4.798 | 3.288 | Stop before any API command |
| Three blocks, yesterday | 3.629 | 3.018 | Stop before any API command |

All eight trials reaching inference passed. Four additional V26 launches failed before the first observation, three while unpacking the controller and one during tokenization. Thus only 8 of 12 attempted starts completed. The CC watchdog reported too long without yielding. Startup reliability needs work on busy hosts. V31 ran later with less contention, so this table cannot establish a V31 speed advantage. Timings include loading, binding, sensing and acting. They exclude server launch and shutdown.

## Reproduce

Start in the experiment root with the [project environment](../README.md), [Minecraft setup](../mc_harbor/README.md) and [onboard dependencies](../onboard/README.md). Keep Python assertions enabled. Use the archived logs and deterministic CPU fit to verify this release.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/v26 -t .
python -B -m turtlebench.v26.sealed.design --check
python -B -m turtlebench.v26.sealed.audit --check
bash turtlebench/v26/train.sh --check
python -B -m turtlebench.v26.splits --check
python -B -m turtlebench.v26.collect --replay --workers 4
python -B -m turtlebench.v26.curve --replay
python -B -m turtlebench.v26.curve --check
python -B -m turtlebench.v26.diagnosis --check
python -B -m turtlebench.v26.effects --check
python -B -m turtlebench.v26.ablation --check
python -B -m turtlebench.v26.regression --check
python -B -m turtlebench.v26.review --check
```

For new Minecraft sessions, use the pinned Minecraft cache, Docker and unused run names. Run the main worlds sequentially below to reduce memory demand or omit the world arguments to run in parallel. The supplemental launcher starts two further worlds and checks both archives. See [onboard instructions](port/README.md) for the separate disk tests.

```sh
for i in 0 1 2 3 4 5 6; do
  TB_RUN_ID=repeat26 bash turtlebench/v26/run.sh "$i" || exit 1
done
python -B -m turtlebench.v26.collect repeat26 --archive
python -B -m turtlebench.v26.collect repeat26 --replay --workers 4
TB_RUN_ID=repeatcurve26 bash turtlebench/v26/curve.sh
python -B -m turtlebench.v26.curve repeatcurve26 --primary repeat26 --compare
```
