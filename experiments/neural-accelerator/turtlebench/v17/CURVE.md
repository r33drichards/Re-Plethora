# Testing all frozen readers in Minecraft

**V23 won on the development set. V22 completed three more assignments on the new Boundary test.** Moving from V22 to V23 gained four Boundary assignments and lost seven across six layout pairs. The estimated change was −4.7 percentage points, with a 95% interval from −18.8 to +9.4. On Grammar, V23 gained two assignments on one pair. The results leave considerable uncertainty about which reader will transfer better.

The [stopping rule](PROTOCOL.md) triggered after V24 and V25 both fell short of the best development score. In the separate Minecraft runs they also fell behind V23 on Boundary, from 49 complete assignments to 44 and then 35. These comparisons use the same 32 layout pairs per suite across every version. Choosing a new winner based on these results would require fresh evaluation.

### Where the gains came from

The first revision after V17 gained 24 Grammar assignments and 17 Boundary assignments without losing a previously complete assignment on either suite. Grammar then reached the same high of 44 complete assignments in V18, V20 and V21.

On [Boundary](sealed/README.md), V14, V17, V18, V19 and V20 all scored zero of 16 when the prompt included a canceled command. V21 completed 13, V22 completed 14 and V23 completed 15. Discarded measurements remained difficult. No version completed more than eight of those 16 assignments. The [training recipes](fit.py) changed several things together, including the mix of examples, context width and sampling. This comparison alone cannot isolate which change helped.

## Complete assignments and individual passes

| Model | Development / 256 | Grammar episodes / 256 | Grammar complete / 64 | Boundary episodes / 256 | Boundary complete / 64 |
| --- | ---: | ---: | ---: | ---: | ---: |
| V14 | 33 | 170 | 32 | 151 | 20 |
| V17 | 41 | 147 | 20 | 146 | 17 |
| V18 | 93 | 206 | 44 | 183 | 34 |
| V19 | 173 | 190 | 40 | 195 | 40 |
| V20 | 166 | 202 | 44 | 187 | 36 |
| V21 | 212 | 202 | 44 | 214 | 41 |
| V22 | 225 | 190 | 40 | 230 | 52 |
| V23 | 229 | 194 | 42 | 228 | 49 |
| V24 | 203 | 194 | 42 | 219 | 44 |
| V25 | 166 | 184 | 35 | 193 | 35 |

Each complete assignment requires both opening scenes to pass under both clause orders. The development column counts complete assignments on separate simulated scenes. All ten models ran all 512 evaluation cases in Minecraft, with the model on the host and actions in CC:Tweaked. The [checkpoints](freeze.json) were fixed before running these evaluations. Grammar was held out from training, though its results had been studied in prior experiments. Boundary was the new blind test.

## Differences between consecutive readers

| Versions | Grammar gains / losses (pairs) | Change in percentage points [95% interval] | Boundary gains / losses (pairs) | Change in percentage points [95% interval] |
| --- | ---: | ---: | ---: | ---: |
| V14 → V17 | 1 / 13 (8) | −18.8 [−32.8, −4.7] | 2 / 5 (4) | −4.7 [−15.6, +6.2] |
| V17 → V18 | 24 / 0 (13) | +37.5 [+23.4, +53.1] | 17 / 0 (9) | +26.6 [+14.1, +40.6] |
| V18 → V19 | 2 / 6 (4) | −6.2 [−18.8, +6.2] | 6 / 0 (3) | +9.4 [0.0, +18.8] |
| V19 → V20 | 4 / 0 (2) | +6.2 [0.0, +15.6] | 0 / 4 (2) | −6.2 [−15.6, 0.0] |
| V20 → V21 | 0 / 0 (0) | 0.0 [0.0, 0.0] | 13 / 8 (11) | +7.8 [−6.2, +18.8] |
| V21 → V22 | 0 / 4 (2) | −6.2 [−15.6, 0.0] | 13 / 2 (8) | +17.2 [+3.1, +32.8] |
| V22 → V23 | 2 / 0 (1) | +3.1 [0.0, +9.4] | 4 / 7 (6) | −4.7 [−18.8, +9.4] |
| V23 → V24 | 0 / 0 (0) | 0.0 [0.0, 0.0] | 0 / 5 (3) | −7.8 [−15.6, 0.0] |
| V24 → V25 | 2 / 9 (6) | −10.9 [−23.4, +1.6] | 4 / 13 (9) | −14.1 [−29.7, +1.6] |

The counts in parentheses show how many distinct layout pairs contained any changed assignment. Each suite uses 32 pairs. Intervals come from 20,000 paired bootstrap draws, resampling whole pairs within each group. These intervals are descriptive and unadjusted for searching across model versions. The [primary analysis](results/v17live/comparison.json) uses the predeclared comparison of V17 with V14 on Boundary and its own resampling seed.

The [curve summary](results/v17curve/summary.json) records assignments gained and lost by ID, including each later reader against V17. For example, V23 and V24 completed exactly the same Grammar assignments.

## Evidence and reproduction

The comparison verified the same initial observations for all models. It uses the 1,536 sessions from V14, V17 and V23 in the main archive plus 3,584 additional sessions. The two supplementary Minecraft GameTest worlds operated at a 5 ms tick target. They independently deployed V18, V19, V20, V21, V22, V24 and V25 on [Grammar](results/v17curve/grammar/) and [Boundary](results/v17curve/boundary/). Offline replay verified 12,735 model decisions from these worlds. These runs had no role in choosing the [frozen candidate](freeze.json).

Use the environment described in the [main report](README.md). Run these checks from the neural-accelerator directory to verify the archived traces and recreate the comparisons.

```sh
python -B -m turtlebench.v17.curve --replay
python -B -m turtlebench.v17.curve --check
```

To repeat the live supplement after the main experiment with run ID `repeat17`, use a fresh name for the following two worlds.

```sh
TB_RUN_ID=repeatcurve bash turtlebench/v17/curve.sh
python -B -m turtlebench.v17.curve repeatcurve --primary repeat17 --compare
python -B -m turtlebench.v17.curve repeatcurve --primary repeat17 --check
```
