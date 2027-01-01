# Four instructions per Minecraft site

Harbor scored 1,920 live sessions. The scripted witness passed 480/480 instructions. Each model used its own turtle. Only the game verifier determines success. A model can pass with a different action sequence.

At 120/120 sites the 16 initial observations agreed after sorting loose items, and all 12 initial model feature vectors agreed. The witness emits no neural features. Entity order alone varied at 0 sites. The game produced 120 distinct 197-value starting vectors.

## Whole tasks passed

| Cases | Count | V4 | Wording | Combined | Witness |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 480 | 36 | 36 | 37 | 480 |
| Construction | 120 | 3 | 2 | 3 | 120 |
| Forestry and farming | 120 | 11 | 9 | 11 | 120 |
| Mining and fuel | 120 | 14 | 17 | 16 | 120 |
| Navigation and logistics | 120 | 8 | 8 | 7 | 120 |

## Planned turtle calls

Count actions before stop in the frozen witness, including turns and slot changes. A shorter model attempt stays in its original band. Length alone cannot establish difficulty.

| Calls | Set | Cases | V4 | Wording | Combined |
| --- | --- | ---: | ---: | ---: | ---: |
| 0-2 | All | 181 | 23 | 23 | 23 |
| 3-5 | All | 201 | 7 | 5 | 5 |
| 6-9 | All | 71 | 3 | 4 | 5 |
| 10+ | All | 27 | 3 | 4 | 4 |

## Matched differences

Gains and losses compare the first model with the second on the same instruction. Equal paths include every action through termination. Percentage point differences give each site equal weight, averaging the eligible goals within it.

| Cases | Comparison | Gains | Losses | Equal paths | Changed paths | Difference (pp) | 95% range (pp) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| All | Wording vs V4 | 6 | 6 | 358 | 122 | +0.00 | -1.46 to +1.46 |
| All | Combined vs V4 | 6 | 5 | 367 | 113 | +0.21 | -1.04 to +1.67 |
| All | Combined vs Wording | 3 | 2 | 434 | 46 | +0.21 | -0.62 to +1.04 |

Ranges are percentile intervals from 5,000 paired bootstrap samples within the four domains. Each draw keeps all eligible instructions and models at a sampled site together. These ranges describe sensitivity to the sites tested. They exclude retraining variation.

## Four-goal sites

The first five columns count sites by number of successful goals. The final columns count sites on which all four instructions led to one first action or one complete action sequence. Different goals can legitimately begin with the same action.

| Model | 0 | 1 | 2 | 3 | 4 | Same first action | Same path |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V4 | 84 | 36 | 0 | 0 | 0 | 58 | 33 |
| Wording | 87 | 30 | 3 | 0 | 0 | 62 | 36 |
| Combined | 85 | 33 | 2 | 0 | 0 | 60 | 34 |
| Witness | 0 | 0 | 0 | 0 | 120 | 0 | 0 |

The next table counts sites by how many distinct action sequences each controller chose in response to the four instructions. Each site contributes to one column per controller.

| Model | 1 path | 2 paths | 3 paths | 4 paths |
| --- | ---: | ---: | ---: | ---: |
| V4 | 33 | 33 | 34 | 20 |
| Wording | 36 | 34 | 31 | 19 |
| Combined | 34 | 31 | 36 | 19 |
| Witness | 0 | 0 | 0 | 120 |

## First actions and alternative routes

Matches are against the planned witness. The paired CSV records the actual first action of each run. The first difference uses one-based action indices. A blank difference means agreement.

| Model | Same first action | Same planned path | Passed another way | Turtle calls |
| --- | ---: | ---: | ---: | ---: |
| V4 | 148 | 34 | 2 | 1368 |
| Wording | 140 | 35 | 1 | 1293 |
| Combined | 142 | 36 | 1 | 1326 |

[Paired outcomes and calls](paired.csv) · [Site diagnostics](sites.csv) · [All counts, domain contrasts and changed cases](comparison.json)
