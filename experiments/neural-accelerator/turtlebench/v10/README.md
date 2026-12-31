# V10 · Spatial relationships, operands and arithmetic

[Explore the worlds offline](index.html) · [All 1,815 comparisons](results/v10live/episodes.csv) · [Paired statistics](results/v10live/comparison.json) · [Sealed suite](sealed/README.md) · [What the reader understood](MEANING.md) · [Run it on a turtle](port/README.md)

V10 completed **33 of 64** new Spatial assignments, compared with **26 for V9**. Spatial swaps the positions of two blocks while holding every material total fixed. To complete an assignment the turtle must do the right thing in both worlds, with both orders of the action clauses. V10 used position to choose the job. Counting across the whole display instead dropped it to **1 of 64** in a separate Minecraft run.

The difference between V10 and V9 remains uncertain. V10 gained 12 assignments and lost five. They share 21 successes and 26 failures. The change was +10.94 percentage points (paired 95% interval **−4.69 to +26.56 points**, two-sided cluster swap p = 0.289). Just 32 independent pairs of layouts underlie the 256 episodes. V10 cleared all four prespecified score checks. Keep it as a candidate pending independent confirmation.

## Minecraft results

The seven previous suites stayed out of training and selection. The eighth was created independently and sealed before checkpoint selection. **Both models ran fresh on every case.** Gained and lost count paired switches in episode success. The last columns require the same assignment to pass on both sides of a layout pair under both sentence orders, where available.

| Suite | Episodes | V9 | V10 | Gained | Lost | V9 complete / 64 | V10 complete / 64 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 319 | 307 | 307 | 0 | 0 | — | — |
| Contrast | 480 | 66 | 66 | 0 | 0 | — | — |
| Sealed | 120 | 16 | 16 | 0 | 0 | — | — |
| Rules | 160 | 23 | 24 | 1 | 0 | — | — |
| Transfer | 128 | 8 | 8 | 0 | 0 | — | — |
| Lab blind | 96 | 78 | 85 | 7 | 0 | — | — |
| Order | 256 | 123 | 149 | 35 | 9 | 19 | 23 |
| Spatial | 256 | 173 | 180 | 28 | 21 | 26 | 33 |

All 256 independent reference plans succeeded on Spatial. The models had the same opening observations for all 1,815 cases, allowing item entities in a different serialization order. All 1,559 V9 pass/fail outcomes on previous suites matched the earlier V9 run. Two previously failed Contrast cases followed different command sequences. One received a different carrot yield and the other observed a coal entity in a different position.

### What changed in the new test

| Spatial group | V9 episodes / 64 | V10 episodes / 64 | V9 complete / 16 | V10 complete / 16 |
| --- | ---: | ---: | ---: | ---: |
| Single region | 38 | 48 | 5 | 10 |
| Compare two regions | 48 | 52 | 8 | 10 |
| Arithmetic | 43 | 40 | 7 | 7 |
| Mixed with inventory or other counts | 44 | 40 | 6 | 6 |

All of the net gain in complete assignments came from the first two groups. **The new results do not show better arithmetic.** Individual arithmetic and mixed scores actually dropped. V9 already supported one region per material and at most two signed terms per side. The new [compiler](spatial.py) can express longer conditions, but this test does not isolate three-term expressions or compound filters.

On the same prompts V9 passed both worlds 64/128 times and V10 did so 72/128 times. V10 passed 92/128 with true stated first and 88/128 with false stated first. When the two different goals at one starting state used the same two actions in opposite mappings, V10 passed 80/128 versus V9's 86/128. With disjoint choices the corresponding scores were 100 and 87. These breakdowns are descriptive.

### Where the gain came from

The [semantic audit](meaning.json) checked the actual operands, signs, jobs and evaluated quantities against the [independent grader](sealed/verifier.py). Of 128 distinct prompts V10 compiled 96 versus V9's 67. It got the complete expression and both jobs right on 68 versus 53. V10 understood 23 of the 29 newly covered prompts, but reversed eight mappings on shared prompts that V9 read correctly. Thirty-two fallback prompts have no inspectable symbolic comparison.

- **Position.** In a further [256 Minecraft sessions](results/v10totals/summary.json), replacing each selected region with a whole-display count on the 180 V10-native episodes changed operand values in 176 and the selected job in 94. All fallback paths were preserved. Individual passes dropped from 180 to 126. The single surviving complete assignment reflects the intact fallback.
- **Operand scope.** All 16 wrong compiled conditions lost a left or right restriction on the right-hand operand. A true/false answer on only one side can hide this error. In the viewer choose “See a missing constraint” to inspect one.
- **Action binding.** Correct mappings on compiled prompts fell from 80/80 with cues before the command to 4/16 with cues after it. The frozen slot head saw 6,596 training instances of an action immediately followed by a truth label. It saw none with an intervening `c.if` tag. V10's new training templates had no direct action-then-label examples. In an exploratory [head-only replay](cues.json), removing all `c.if` tokens changed inputs for 22 of the 90 native programs. Correct bindings rose from 78 to 90 without changing any weights. This was a post-hoc diagnostic. The released policy, all Minecraft results and the floppy still use the original tags. Deleting a token unconditionally could break other instructions.

The next test should teach the reader both cue orders, with and without intervening words, and require it to label a separate region for each operand. Use fresh held-out prompts. This suite is now a regression test.

## Implementation

```text
goal → token roles → signed terms, comparison, two job candidates
                        ↓                      ↓
raw opening blocks → local coordinates     V9 true/false slot head
inventory and fuel → integers                   ↓
                     evaluate once ──────→ selected job
                                                ↓
fresh scan and state → existing motor → one primitive CC:Tweaked call or stop
```

The [reader](policy.py) uses five-token windows, 48-dimensional embeddings, a 96-unit SiLU layer and 58 token labels. The new **43,882 trainable parameters** predict the roles. Integer arithmetic, coordinate transforms and the comparison are deterministic. A slot classifier chooses which action belongs to which answer before seeing the numbers. The policy falls back to the unchanged V9 stack if a complete program cannot be formed. Fallback can still act incorrectly. The [floppy](port/README.md) uses 4,331,068 bytes including the underlying models, Lua and filesystem charges.

The model receives the instruction and actual observation. It gets no benchmark ID, truth label, expected job or reference plan. At the opening, the [spatial evaluator](spatial.py) projects same-height blocks from six known materials into forward distance and lateral offset from the turtle. Left and right exclude the center. Extreme rows and columns come from the observed extents. The middle row is halfway between the first and last. A row and column can intersect. Additional same-height blocks of those materials can therefore interfere with the panel in unstructured terrain. The program supports up to three signed terms per side, integer literals, stock, six comparisons, and a shared material if unambiguous. It does not plan arbitrary 3D builds or revise the initial choice as blocks move.

For example, on `spatial-11-a-1` there is one iron block in the rightmost column and one in the leftmost. The test `1 < 1` is false. V10 issues `digUp → stop`. After a swap in `spatial-11-b-1`, it reads `1 < 2` and issues `turnRight → dig → turnLeft → stop`. V9 chooses the right-hand ore in both.

## Training and holdout

The [protocol](PROTOCOL.md) specified the primary endpoint, two candidates, controls and retention checks. The [freeze](freeze.json) stores the model, data and code hashes, curves and development metrics. The new [training corpus](training.jsonl.gz) has 16,000 pairs of text instructions with synthetic token roles, including 2,270 unsupported examples. There are 1,609,166 labeled token positions and 313 vocabulary entries. The 29,730 supported instructions have either one or two terms per side. The three-term limit is tested in code. Training curves show minibatch accuracy, not validation accuracy.

[Development](development.jsonl.gz) uses 240 separately generated layout pairs, two orders and two scenes per assignment. These are simulator results. Each seed trained for 2,800 AdamW updates of 768 tokens with the same batch sequence. Both checkpoint files and selection results reproduced byte for byte. The 2,819 of 2,822 legacy development prompts retained by V9 also stayed on the existing path with both new readers.

| Candidate | Development episodes / 960 | All four / 240 |
| --- | ---: | ---: |
| V9 | 463 | 26 |
| V10 seed 10201, selected | 660 | 102 |
| V10 seed 10202 | 642 | 93 |

Selection used these development assignments and capacity limits alone. The winning reader solved only one of 60 development assignments asking about opposite sides. [Post-freeze checks](splits.json) found zero matches with all eight suites for normalized training or development prompts, development geometry or legacy features, plus zero Spatial development display footprint matches. The training corpus has no Minecraft scenes. The seven old tests informed past research. Only Spatial was new and blind at selection. The exclusions do not imply unseen vocabulary, disjoint grammar or independent pretraining data.

## Evidence and reproduction

[Harbor](live.py) drove five disposable Minecraft Java 1.21.1 GameTest worlds. Each Harbor job batched many fresh, reset CC:Tweaked sessions. Nine beacon cases ran with normal ticks and other cases used a 5 ms tick target. Hardware and wall times under this setup are unsuitable for speed comparisons. The [ledger audit](collect.py) checks server and policy hashes, independent grades, observations, session rotation, decision records and primitive actions. The primary archive has 3,886 sessions including the reference plans, with 21,792 learned decisions replayed. The totals control brings the Harbor count to 4,142.

Inference for those runs was on the host. Separately, **5/5 onboard GameTests** ran on a turtle with the sensor, accelerator and custom 7 MB disk. The fuel task completed in 28.372 seconds. Two smoke tests exercised a compound filter on a one-row plot. The [port report](port/README.md) explains the limits and records all five traces. Python replay matched 55/55 onboard actions. Offline Cobalt matched 841/841 actions with shared encoder vectors.

Start in the neural-accelerator directory with the [project dependencies](../README.md), [Minecraft setup](../mc_harbor/README.md) and [onboard setup](../onboard/README.md). Use the cached Fabric installation with Minecraft terms accepted, Java, the pinned mods, Docker and Harbor for new live trials. Use the prebuilt archives to verify without launching another world.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/v10 -t .
python -B -m turtlebench.v10.sealed.design --check
python -B -m turtlebench.v10.sealed.audit
bash turtlebench/v10/train.sh --check
python -B -m turtlebench.v10.splits --check
python -B -m turtlebench.v10.collect --replay
python -B -m turtlebench.v10.totals
python -B -m turtlebench.v10.meaning --check
python -B -m turtlebench.v10.cues --check
python -B -m turtlebench.v10.port.audit
python -B -m turtlebench.v10.review --check
```

For fresh live sessions use separate names. All launchers refuse a used directory. Individual worlds can be run in sequence on smaller machines.

```sh
export TB_RUN_ID=repeat10
for i in 0 1 2 3 4; do bash turtlebench/v10/run.sh "$i" || exit 1; done
python -B -m turtlebench.v10.collect repeat10 --archive
python -B -m turtlebench.v10.collect repeat10 --replay
TB_PRIMARY=repeat10 TB_RUN_ID=repeat10control bash turtlebench/v10/totals.sh
```
