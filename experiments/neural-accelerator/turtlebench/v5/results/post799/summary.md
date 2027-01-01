# V5 on the two Minecraft benchmarks

V5 ran on 799 cases. The archived V4, wording and combined runs used the same instructions and Minecraft fixtures. The turn-only control is excluded. Counts use the full Harbor verdict, including command receipts and final state. An alternative action sequence can pass.

| Suite | Cases | V4 | Wording | Combined | V5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 319 | 305 (95.6%) | 308 (96.6%) | 308 (96.6%) | 251 (78.7%) |
| Four goals per site | 480 | 36 (7.5%) | 36 (7.5%) | 37 (7.7%) | 53 (11.0%) |

**Original** had 319/319 matched first observations and 197-value model inputs across the four policies. Loose item order alone varied in 0 cases.

**Four goals per site** had 480/480 matched first observations and 197-value model inputs across the four policies. Loose item order alone varied in 0 cases.

## Gains and losses

A gain is a V5 pass where the other policy failed. A loss is the reverse. Changed paths count any difference in the complete action sequence. Differences are in percentage points.

| Suite | V5 against | Gains | Losses | Net | Changed paths | Difference | 95% range |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | V4 | 0 | 54 | -54 | 61 | -16.93 | — |
| Original | Wording | 0 | 57 | -57 | 67 | -17.87 | — |
| Original | Combined | 0 | 57 | -57 | 67 | -17.87 | — |
| Four goals per site | V4 | 29 | 12 | +17 | 404 | +3.54 | +1.04 to +6.04 |
| Four goals per site | Wording | 28 | 11 | +17 | 401 | +3.54 | +1.04 to +6.25 |
| Four goals per site | Combined | 28 | 12 | +16 | 398 | +3.33 | +0.83 to +5.83 |

The ranges use 5,000 paired bootstrap draws. Each draw resamples physical sites within each domain and keeps each site's four goals and four policies together. The ranges describe sensitivity to site selection and exclude retraining variation. The original suite lacks this four-goal design.

## Complete tasks by group

| Suite | Group | Cases | V4 | Wording | Combined | V5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original | Blind | 102 | 95 | 95 | 95 | 67 |
| Original | Construction | 1 | 1 | 1 | 1 | 1 |
| Original | Intent | 18 | 15 | 18 | 18 | 9 |
| Original | Regular | 102 | 98 | 98 | 98 | 97 |
| Original | Reserve | 36 | 36 | 36 | 36 | 36 |
| Original | Stress | 60 | 60 | 60 | 60 | 41 |
| Four goals per site | Construction | 120 | 3 | 2 | 3 | 3 |
| Four goals per site | Forestry and farming | 120 | 11 | 9 | 11 | 15 |
| Four goals per site | Mining and fuel | 120 | 14 | 17 | 16 | 20 |
| Four goals per site | Navigation and logistics | 120 | 8 | 8 | 7 | 15 |

### Original cases by V4 instruction overlap

This retrospective split uses exact text matches against V4 replay. A match says nothing about the layout. Other requests can also differ in difficulty and task type.

| Instruction in V4 replay | Distinct texts | Cases | V4 | Wording | Combined | V5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Yes | 34 | 104 | 104 | 104 | 104 | 104 |
| No | 54 | 215 | 201 | 204 | 204 | 147 |

The 68 pairs below use the same fixture, budget and target. One request has the exact V4 training text and one uses a new phrasing. Both runs start fresh. Initial observations differed across policies or wordings in 0 pairs. The original CSV links these pairs in the wording_twin column.

| Model | Familiar passed | Rewrite passed | Different first action | Different path |
| --- | ---: | ---: | ---: | ---: |
| V4 | 68 | 63 | 0 | 5 |
| Wording | 68 | 63 | 3 | 5 |
| Combined | 68 | 63 | 3 | 5 |
| V5 | 68 | 45 | 7 | 24 |

## Where attempts ended

Each failure appears once. A failed turtle command takes precedence over missing stop. Opening refuel failures are a subset of failed commands. Wrong stops followed at least one call.

| Suite | Model | Command failed | Of those, refuel failed first | No stop | Immediate stop | Wrong stop |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original | V4 | 0 | 0 | 0 | 0 | 14 |
| Original | Wording | 3 | 0 | 0 | 1 | 7 |
| Original | Combined | 3 | 0 | 0 | 1 | 7 |
| Original | V5 | 9 | 0 | 11 | 0 | 48 |
| Four goals per site | V4 | 203 | 79 | 5 | 62 | 174 |
| Four goals per site | Wording | 203 | 91 | 2 | 69 | 170 |
| Four goals per site | Combined | 204 | 86 | 4 | 66 | 169 |
| Four goals per site | V5 | 81 | 0 | 11 | 56 | 279 |

## Four goals from the same start

At 120/120 sites, all 16 runs shared the same initial observations and model features. Columns 0 through 4 count sites by goals passed.

| Model | 0 | 1 | 2 | 3 | 4 | Same opening on all four | Same path on all four |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V4 | 84 | 36 | 0 | 0 | 0 | 58 | 33 |
| Wording | 87 | 30 | 3 | 0 | 0 | 62 | 36 |
| Combined | 85 | 33 | 2 | 0 | 0 | 60 | 34 |
| V5 | 74 | 39 | 7 | 0 | 0 | 28 | 6 |

Each site contributes six pairs of goals, for 720 pairs total. A split means V5 took different paths where the earlier policy took identical paths. A merge means the reverse. Different goals can share a correct opening.

| Compared with | Opening splits | Opening merges | Path splits | Path merges |
| --- | ---: | ---: | ---: | ---: |
| V4 | 247 | 77 | 252 | 71 |
| Wording | 259 | 81 | 265 | 72 |
| Combined | 253 | 79 | 254 | 74 |

### Did a failed attempt satisfy a different goal?

The verifier checked each archived run against the three other goals at its site, retaining the original observations and commands. These checks include allowed edits, fuel, budget, stop and beacon settling. Each matching failure counts once. The shuffle column gives the expected number of passes if the four attempts were randomly assigned to the four goals.

| Model | Passed assigned goal | Failed assigned goal | Passed another goal instead | Of those, stop only | Expected after shuffle |
| --- | ---: | ---: | ---: | ---: | ---: |
| V4 | 36 | 444 | 72 | 17 | 27.00 |
| Wording | 36 | 444 | 65 | 18 | 25.25 |
| Combined | 37 | 443 | 67 | 17 | 26.00 |
| V5 | 53 | 427 | 61 | 10 | 28.50 |

These diagnostics do not change the official grades. The JSON also reports failures where fuel was the only discrepancy and checks selected passes for cargo slot and placement order.

[Original cases](original.csv) · [Four-goal cases](contrast.csv) · [Counts and diagnostics](comparison.json)
