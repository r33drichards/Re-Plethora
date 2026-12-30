# Minecraft results on the 319 original cases

Each row counts complete tasks on the same fixtures, instructions and initial observations. The turn-only control is separate. Wording and combined use seed 1901.

| Test group | Cases | V4 | Wording | Combined |
| --- | ---: | ---: | ---: | ---: |
| Construction | 1 | 1 | 1 | 1 |
| Regular | 102 | 98 | 98 | 98 |
| Blind | 102 | 95 | 95 | 95 |
| Intent | 18 | 15 | 18 | 18 |
| Reserve | 36 | 36 | 36 | 36 |
| Stress | 60 | 60 | 60 | 60 |
| All | 319 | 305 | 308 | 308 |

## Instruction overlap with V4 training

Familiar means the exact instruction occurred in the original corpus. None of the 36 new training instructions occurred in this benchmark.

| Category | Cases | V4 | Wording | Combined |
| --- | ---: | ---: | ---: | ---: |
| familiar | 104 | 104 | 104 | 104 |
| unseen | 215 | 201 | 204 | 204 |

## Task families

| Category | Cases | V4 | Wording | Combined |
| --- | ---: | ---: | ---: | ---: |
| beacon | 12 | 12 | 12 | 12 |
| beacon-build | 1 | 1 | 1 | 1 |
| blocked | 12 | 12 | 11 | 11 |
| bridge | 12 | 7 | 7 | 7 |
| carrots | 12 | 12 | 12 | 12 |
| column | 12 | 11 | 9 | 9 |
| delivery | 12 | 12 | 12 | 12 |
| fuel | 12 | 12 | 12 | 12 |
| fuel-return | 72 | 72 | 72 | 72 |
| fuel-sweep | 12 | 12 | 12 | 12 |
| fuel-transfer | 24 | 24 | 24 | 24 |
| ore | 18 | 18 | 18 | 18 |
| pickup | 12 | 12 | 12 | 12 |
| repair | 12 | 12 | 12 | 12 |
| sort | 12 | 12 | 12 | 12 |
| stairs | 18 | 12 | 18 | 18 |
| timber | 12 | 12 | 12 | 12 |
| tree | 18 | 16 | 16 | 16 |
| tunnel | 12 | 12 | 12 | 12 |
| wheat | 12 | 12 | 12 | 12 |

## Paired outcomes

Gains count cases passed by the first model alone. Losses count cases passed by the second alone.

| First model versus second | Gains | Losses | Net | Both passed | Both failed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Wording vs V4 | 6 | 3 | +3 | 302 | 8 |
| Combined vs V4 | 6 | 3 | +3 | 302 | 8 |
| Combined vs wording | 0 | 0 | +0 | 308 | 11 |
| Fresh V4 vs archived V4 | 0 | 0 | +0 | 305 | 14 |

Wording and combined chose different action sequences in 0 of 319 cases. Their first-step logits differed by more than 0.0001 on at least one action in 319 cases. The first-step observations were identical.

Fresh V4 differed from the archived V4 run on 0 action sequences and 0 pass/fail outcomes.

## Sensitivity to repeated instructions

The main score weights each case equally. As a secondary check, compute the pass rate within each of the 88 distinct instructions, then average those rates equally. The table shows the instructions whose pass counts changed.

| Instruction | Cases | V4 | Wording | Combined |
| --- | ---: | ---: | ---: | ---: |
| Can you go one space in the direction you're facing? Only do it if there's fuel and nothing in the way. No digging. | 3 | 3 | 2 | 2 |
| I want a staircase going up in the direction you're facing. Set each selected block below you, climbing one before moving forward one between steps. Stay on the last step when you're out. | 6 | 0 | 6 | 6 |
| Put a block straight ahead, go up one and keep piling them on until the active slot is empty. Don't go up after the last one. | 3 | 2 | 0 | 0 |
| Equal weight per instruction | | 95.08% | 95.08% | 95.08% |

[All instructions and corresponding case IDs](by_prompt.csv)

## Separate turn-only control

| Model | Grader | Exact turn and stop |
| --- | --- | --- |
| V4 | fail | no |
| Wording | fail | no |
| Combined | fail | no |

[Matched cases](paired.csv) · [Family totals and changed case IDs](comparison.json)

The first decision is numbered 1. Blank difference fields mean agreement. Raw observations and the model’s 197 sensor features are compared through the first differing action. Random loot can change an observation without changing a decision. The CSV uses `both` for combined training and `historical` for the archived V4 baseline.
