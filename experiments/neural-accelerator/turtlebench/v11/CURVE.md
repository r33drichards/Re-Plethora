# Seven frozen versions in Minecraft

The development score rose from 198 of 256 complete assignments on V11 to 256 on V14. V15 and V16 both fell short of that result, which triggered the [planned stop](PROTOCOL.md). V14 was already at the development ceiling. This experiment measures whether the same pattern carries over to the two held-out suites.

Spatial reached 52/64 complete assignments on V12 and never surpassed that score. Grammar gained 13 complete assignments in the first step from V10 to V11, then six more over the remaining five versions combined. V16 scored highest at 34/64 on Grammar, two above V14. That difference comes from a single layout pair and warrants fresh testing. These outcomes did not influence the choice of V14.

## Completion and individual passes

| Model | Dev complete / 256 | Spatial passed / 256 | Spatial complete / 64 | Grammar passed / 256 | Grammar complete / 64 |
| --- | ---: | ---: | ---: | ---: | ---: |
| V10 | 105 | 180 | 33 | 122 | 15 |
| V11 | 198 | 212 | 44 | 160 | 28 |
| V12 | 233 | 232 | 52 | 164 | 30 |
| V13 | 233 | 232 | 52 | 170 | 32 |
| V14 | 256 | 232 | 52 | 170 | 32 |
| V15 | 239 | 228 | 50 | 172 | 32 |
| V16 | 251 | 232 | 52 | 176 | 34 |

An assignment counts only if both worlds and both clause orders passed. The same opening observation was verified across all seven versions for each of 512 cases. Development used separate simulated scenes. Spatial and Grammar used live CC:Tweaked commands in Minecraft with host inference.

## Adjacent versions

Each row compares the later version with its immediate predecessor. Gains and losses count complete assignments. Changes are in percentage points with paired 95% bootstrap intervals in brackets.

| Versions | Spatial gained / lost | Spatial change | Grammar gained / lost | Grammar change |
| --- | ---: | ---: | ---: | ---: |
| V10 → V11 | 17 / 6 | +17.2 [−1.6, +35.9] | 14 / 1 | +20.3 [+7.8, +34.4] |
| V11 → V12 | 8 / 0 | +12.5 [+3.1, +25.0] | 6 / 4 | +3.1 [−9.4, +15.6] |
| V12 → V13 | 0 / 0 | 0.0 [0.0, 0.0] | 2 / 0 | +3.1 [0.0, +9.4] |
| V13 → V14 | 0 / 0 | 0.0 [0.0, 0.0] | 0 / 0 | 0.0 [0.0, 0.0] |
| V14 → V15 | 0 / 2 | −3.1 [−9.4, 0.0] | 0 / 0 | 0.0 [0.0, 0.0] |
| V15 → V16 | 2 / 0 | +3.1 [0.0, +9.4] | 2 / 0 | +3.1 [0.0, +9.4] |

These comparisons are descriptive. There are only 32 independent layout pairs in each suite. Every interval uses 20,000 draws of whole layout pairs within group. No selection or multiple-comparison correction is applied to this exploratory set. See the [primary analysis](results/v11live/comparison.json) for the confirmatory V11 versus V10 comparison.

## Evidence and reproduction

The [summary](results/v11curve/summary.json) combines 1,536 sessions for V10, V11 and V14 from the main archive with 2,048 additional sessions for V12, V13, V15 and V16. Offline replay verified all 7,336 supplemental decisions. The two additional GameTest worlds used 5 ms target ticks and rotated the lead profile across the eight slots of each pair. The four additional models ran only on [Spatial](results/v11curve/spatial) and [Grammar](results/v11curve/grammar). The [selection file](freeze.json) pins the original checkpoints. No weights or selection decisions changed.

From the neural-accelerator directory, use the same environment as the [main comparison](README.md). Replay and verify the shipped archives with the following commands.

```sh
python -B -m turtlebench.v11.curve --replay
python -B -m turtlebench.v11.curve --check
```

To repeat the live experiment in two disposable worlds after archiving a fresh primary run called repeat11, choose a new run ID. The shell launcher creates and verifies a separate archive. The compare command joins it with the primary run.

```sh
TB_RUN_ID=repeatcurve bash turtlebench/v11/curve.sh
python -B -m turtlebench.v11.curve repeatcurve --primary repeat11 --compare
python -B -m turtlebench.v11.curve repeatcurve --primary repeat11 --check
```
