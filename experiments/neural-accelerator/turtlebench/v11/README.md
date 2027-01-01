# TurtleBench V11 through V16

[Interactive comparison](index.html) · [Nine suites](results/v11live/episodes.csv) · [All versions on two suites](results/v11curve/versions.csv) · [Selection record](freeze.json) · [Semantic findings](MEANING.md) · [Onboard setup](port/README.md)

The turtle has to distinguish a **region to count** from a **direction to act in**. It must also follow “move right if false” even if the command appears before its cue or the false clause is stated first. V11 added local spatial filtering for individual operands and retrained the network that assigns two candidate jobs to true and false. Five further iterations tested training diversity, noisy labels, equality and model size. V14 won on development data. The existing default stays unchanged. V15 and V16 triggered the [stopping rule](PROTOCOL.md).

## Held-out results

All three primary policies ran fresh on the same 2,071 cases across nine suites in Minecraft. Results below count individual episodes where the independent verifier confirmed the requested final state and an explicit stop. The table reports the paired gains and losses for each successor relative to V10. Each instruction with a different layout or action order counts as a separate episode.

| Suite | Episodes | V10 | V11 | V14 | V11 gains / losses | V14 gains / losses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 319 | 307 | 307 | 307 | +0 / −0 | +0 / −0 |
| Contrast | 480 | 66 | 66 | 66 | +0 / −0 | +0 / −0 |
| Sealed | 120 | 16 | 16 | 16 | +0 / −0 | +0 / −0 |
| Rules | 160 | 24 | 24 | 24 | +0 / −0 | +0 / −0 |
| Transfer | 128 | 8 | 8 | 8 | +0 / −0 | +0 / −0 |
| Lab blind | 96 | 85 | 82 | 79 | +3 / −6 | +0 / −6 |
| Order | 256 | 149 | 147 | 151 | +2 / −4 | +6 / −4 |
| Spatial | 256 | 180 | 212 | 232 | +44 / −12 | +66 / −14 |
| Grammar · new | 256 | 122 | 160 | 170 | +41 / −3 | +55 / −7 |
| **All episodes** | 2,071 | 957 | 1,022 | 1,053 | +90 / −25 | +127 / −31 |

**Neither candidate cleared all five predeclared checks.** Both retained the Original result, improved the seven other prior suites pooled and gained on Spatial and Grammar. Both fell from 23 to 22 complete Order assignments. Across the nine beacon-related cases, each model completed two of the three actual builds. The iron build in Original and the gold build in Contrast passed. The emerald build and six other goals with the same kits in Contrast failed. V10 matched its previous pass or failure on each of the 1,815 older cases. No individual episode changed across the three versions on the first five suites.

| Complete assignments, four passes required | V10 | V11 | V14 |
| --- | ---: | ---: | ---: |
| Order / 64 | 23 | 22 | 22 |
| Spatial / 64 | 33 | 44 | 52 |
| Grammar / 64 | 15 | 28 | 32 |

On Order each successor gained one complete assignment and lost two against V10. They failed on different prompts. V11 compared gold with gold where it needed iron against gold (`order-16-b`). V14 counted gold only in the far row in a comparison that needed the whole display (`order-28-b`). The clause assignments were correct on these losses. The [episode table](results/v11live/episodes.csv) also shows V14 losing both scenes for each of three older Lab instructions. V14 reversed the jobs in all three, including two “except when” clauses (`lab-05` and `lab-09`) and an action before “if” (`lab-07`). The new action head still struggles with some earlier constructions.

The [new Grammar suite](sealed/README.md) required the same mission to succeed under **two layouts and two orders of the action clauses**. Each layout pair also included a second assignment requiring a different job in the same initial scene. We swapped two blocks and kept total material counts fixed. The correct answer flipped. Every job option was legal. The independent reference plans passed 256 of 256 times.

| Complete assignment out of 16 | V10 | V11 | V14 |
| --- | ---: | ---: | ---: |
| Shared noun | 2 | 4 | 6 |
| Region before material | 3 | 6 | 8 |
| Compound row and column | 2 | 10 | 12 |
| Addition or subtraction | 8 | 8 | 6 |
| **Total out of 64** | **15** | **28** | **32** |

The prespecified V11 comparison gained 14 assignments and lost one, with 14 shared successes and 35 shared failures. The change was +20.31 percentage points (paired 95% bootstrap interval +7.81 to +34.38, two-sided paired swap p = 0.015625). The [analysis](comparison.py) exchanged whole layout pairs and resampled 20,000 times within the four groups. Repeating the exchange by the eight recurring language frames gives p = 0.0625 in a [sensitivity analysis](meaning.json). Gains are clear on these layouts. Confidence about wholly new ways people might phrase requests is lower. V14 gained another four complete assignments over V11. All V14 comparisons are descriptive.

## Where the model improved

| Grammar, 128 distinct prompts | V10 | V11 | V14 |
| --- | ---: | ---: | ---: |
| Compiled a program | 62 | 68 | 82 |
| Bound the correct job to each answer when cue came first | 30/30 | 32/32 | 40/40 |
| Bound the correct job to each answer when cue came last | 19/32 | 36/36 | 42/42 |
| Correct signed and scoped left terms out of 140 | 62 | 68 | 76 |
| Correct signed and scoped right terms out of 144 | 57 | 68 | 84 |
| Equivalent program, including both jobs | 33 | 56 | 64 |

Action binding reached 100% **among compiled prompts**. The denominator matters. V14 fell back to an older controller without a symbolic program on 46 prompts, and the 82 compiled prompts included 18 wrong conditions. The [semantic report](MEANING.md) separates coverage from correctness and includes a check on the prior Spatial failures. Strong compound-region results coexist with lower V14 arithmetic scores.

[Opening-scan intervention](components.json) checks the components directly. With V11, removing the correction for spatial and action roles lowered correct first-job choices from 160 to 154 out of 256. Substituting V10's frozen slot head gave 136. V14 fell from 170 to 158 and 138 respectively. Each change was applied separately. These are **offline** job checks from recorded observations. They never execute a second set of commands and they do not affect model selection.

On the earlier Spatial set, both successors fixed all 16 V10 right-operand errors and all 12 reversed job mappings among its compiled prompts. Each also lost 12 previously correct programs. An unintended far-row filter on the left operand explains those losses. V14 passed 232 of 256 individual episodes. Disabling the direction repair in the offline check left 207 correct first jobs. Substituting the old slot head left 168.

A related failure occurs on the new Grammar prompts. V14 could treat “Read the distant panel once” as a command to restrict the next count to the far row. The [prefix diagnostic](intro.json) removed predicted labels before the **known** start of each condition, preserving all other labels. Correct native V14 programs rose from 60 to 84 out of 128, excluding inherited programs and fallback. Sixteen recoveries removed just the word “distant” from the predicted roles. The other eight removed spurious roles for “Take” and “as”. This check had access to an annotated boundary unavailable to the controller. It carries no Minecraft credit. On [Spatial](spatial-intro.json), the same privileged intervention moved V14 from 96 to 128 correct native programs with no losses. This makes identifying the condition boundary automatically a more promising next experiment than increasing model size alone.

## Iterations and diminishing returns

The new development screen tests eight condition types across 256 assignments, 1,024 simulator episodes in total. A supplementary screen repeats V10's earlier 240 development assignments. Neither screen is an evaluation suite. New training prompts and paired development examples were created without consulting Grammar's contents. The 32 Grammar condition fragments and 16 answer cues were absent from every training and development prompt. The [nine-suite audit](splits.json) checks normalized text, geometry and the legacy observation vector. The [seal audit](sealed/audit.json) adds material-independent display footprints for Grammar. Reuse of words, actions and grammar components was intentional. Only Grammar was newly blind. Earlier suites informed previous research.

| Policy | Development / 256 | Earlier dev / 240 | Training prompts | What changed |
| --- | ---: | ---: | ---: | --- |
| V10 | 105 | 102 | 32,000 | Frozen baseline |
| V11 | 198 | 167 | 24,000 | Local scope repairs, commands and answer cues on either side, new action head |
| V12 | 233 | 189 | 36,000 | More operand forms, cue vocabulary and sentence structures |
| V13 | 233 | 189 | 48,000 | Three-term examples, dropped or inserted cue tags during slot training |
| **V14** | **256** | **189** | **58,000** | Equality and competing meanings of “is” after compound expressions |
| V15 | 239 | 189 | 58,000 | Width 128 and slot supervision on predicted labels |
| V16 | 251 | 151 | 58,000 | More updates, neighbor masking and sampling of semantic tags |

Every candidate stayed below 7,000,000 bytes and left all 2,822 general development prompts on the prior path. The V11 head and reader add 48,684 trainable parameters. V14 adds 50,796. V15 and V16 expand this to 76,172. Versions sharing a training set can still differ in sampling and optimization.

When V13 tied V12, all 23 remaining failed assignments were in the sum category. The tagger dropped the comparison in “is two.” The [additional curriculum](curriculum.py) supplied 10,000 synthetic contrasts for equality and competing comparisons. V14 reached the ceiling on the narrow development screen. The independent earlier screen confirmed that this last improvement was specific. Adding capacity and emphasizing rare labels did not improve the best result. Two consecutive improvements below one percentage point triggered the stopping rule. The [post-freeze Minecraft comparison](CURVE.md) checks transfer over all seven versions. It does not select a second winner.

| Complete assignments out of 64 | V10 | V11 | V12 | V13 | V14 | V15 | V16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Spatial | 33 | 44 | 52 | 52 | 52 | 50 | 52 |
| Grammar | 15 | 28 | 30 | 32 | 32 | 32 | 34 |

**The gains slowed in Minecraft too.** V11 added 24 complete assignments across these two suites. V12 added ten. The next four iterations together added four more. V14's perfect development performance did not increase the total over V13. V16 had the highest Grammar count, two above V14. Both extra completions came from one pair of layouts, `grammar-03`. It tied V14 on Spatial and gave up 38 assignments on the earlier development screen. V12, V13, V15 and V16 ran these two suites only. Their results do not establish nine-suite performance. Switching to V16 based on these results would use the new test to select a model.

## Architecture

```text
instruction → 5-token windows → neural role labels
                               ├─ operands → local spatial filters → signed terms
                               └─ two action candidates → neural true / false slots
initial block scan, inventory, fuel → integer counts and comparison
                                               ↓
                                      choose one job
                                               ↓
new observation → frozen motor → one CC:Tweaked command or stop
```

The [policy](policy.py) receives only the instruction and live turtle observation. It never gets the benchmark ID, verifier condition, target, expected branch or next action. Labels are learned using synthetic annotated sentences. The [role pass](binding.py) separates the direction following an action from spatial phrases qualifying a quantity. Local rules handle ambiguous lateral words and explicit truth markers. Inside each signed operand the [existing evaluator](../v10/spatial.py) intersects at most one row and one column or half-plane before counting. A missing noun can inherit a unique material, with its own filters. The evaluator measures everything relative to the opening heading, using same-height blocks of six materials. Extra blocks outside an intended display can still interfere. The comparison is evaluated once. Fallback can select an unintended action when the new parser fails.

Two rows of structural features feed the learned slot head. Each row contains six role markers on either side of a candidate action. Training optimizes the label for each candidate as well as the joint assignment, enforcing a different action for each answer. The network uses punctuation, comparison and cue positions. The [controller](../lab/policy.py) issues primitive actions with the same motor as before. This architecture addresses conditional instructions. Long-horizon planning, new action types and recovery are separate problems.

## Verification and artifacts

The [primary archive](results/v11live/comparison.json) includes six independent Minecraft Java 1.21.1 GameTest worlds and 6,469 sessions under Harbor. Nine beacon cases per primary policy ran with standard ticks. The other cases used a 5 ms tick target. Four more policies ran the [supplement](results/v11curve/summary.json) in two additional worlds for 2,048 sessions. That gives **8,517 Harbor sessions** in total. Opening conditions and session identities were checked across policies. The host performed inference on the turtles' live observations. Every game action ran on CC:Tweaked in Minecraft. Controller outcome statistics include unsuccessful episodes.

A second deterministic fit reproduced the six candidate weight files, training records and all seven sets of development decisions byte for byte. The 38 unit tests passed. Replaying the Minecraft archives verified 35,490 model decisions in the main run and 7,336 more in the supplement, 42,826 in all. The main ledger retained every completed episode and recorded no replacement runs.

Seven separate GameTests ran fully onboard and passed, five with V11 and two with V14. The V11 fuel trial took 42.738 seconds including startup, refueled and finished with 12 raw iron and 61 fuel. All 59 decisions including stops matched replay. The fuel trial showed a maximum action logit difference of 0.05989 between the two encoder implementations. A separate Cobalt check matched 160 of 160 choices per model using the same pooled TACT vectors. It sampled 32 openings from each of Grammar, Spatial and Order. These checks establish limited onboard agreement. The full nine-suite scores use host inference.

- [Training and selection](freeze.json) includes exact hashes, development outcomes, optimization parameters and minibatch curves. The [paired decision log](decisions.json.gz) retains each development episode. The new corpora are stored as four gzipped JSONL partitions. The first is shared by all new versions and the last enters at V14.
- [V11 weights](policy.npz), [V14 weights](challenger.npz) and [other versions](iterations/) require the unchanged V10 stack. Use the complete model directory or a verified disk export.
- [Onboard tests and installation](port/README.md) cover execution on the turtle's own accelerator. Disk charges are 4,534,102 bytes for V11 and 4,543,232 bytes for V14. A custom 7 MB disk fits either version individually, with over 2.45 MB to spare. The full stack exceeds a stock turtle's internal drive.

### Reproduce

Start in the neural-accelerator directory with the [project environment](../README.md), [Minecraft setup](../mc_harbor/README.md) and [onboard dependencies](../onboard/README.md). To verify the shipped archives without running new servers, use Python with assertions enabled.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/v11 -t .
python -B -m turtlebench.v11.sealed.design --check
python -B -m turtlebench.v11.sealed.audit --check
bash turtlebench/v11/train.sh --check
python -B -m turtlebench.v11.splits --check
python -B -m turtlebench.v11.collect --replay --workers 4
python -B -m turtlebench.v11.curve --replay
python -B -m turtlebench.v11.curve --check
python -B -m turtlebench.v11.meaning --check
python -B -m turtlebench.v11.meaning --spatial --check
python -B -m turtlebench.v11.intro --check
python -B -m turtlebench.v11.intro --spatial --check
python -B -m turtlebench.v11.components --check
python -B -m turtlebench.v11.review --check
```

For new live runs, use fresh names, Docker and an installed Minecraft cache with terms accepted. Run worlds sequentially to limit memory. The supplemental run starts two worlds and archives both automatically.

```sh
export TB_RUN_ID=repeat11
for i in 0 1 2 3 4 5; do bash turtlebench/v11/run.sh "$i" || exit 1; done
python -B -m turtlebench.v11.collect repeat11 --archive
python -B -m turtlebench.v11.collect repeat11 --replay --workers 4
TB_RUN_ID=repeatcurve bash turtlebench/v11/curve.sh
python -B -m turtlebench.v11.curve repeatcurve --primary repeat11 --compare
```
