# Why a correct Minecraft endpoint can overstate arithmetic skill

V26 and V31 each completed 40 of 48 answerable assignments. Each successful pair of displays was backed by a matching arithmetic program and two correctly bound jobs. Their failures on answerable instructions were all refusals. V23 completed two assignments, both from one condition that it misread.

| On answerable instructions | V23 | V26 | V31 |
|---|---:|---:|---:|
| Live episodes passed out of 192 | 80 | 162 | 160 |
| Exact instructions passing both displays out of 96 | 4 | 81 | 80 |
| Programs matching the requested expression and actions out of 96 | 0 | 81 | 80 |
| Complete assignments out of 48 | 2 | 40 | 40 |
| Complete assignments with both programs confirmed out of 48 | 0 | 40 | 40 |
| Explicit refusals out of 96 | 0 | 15 | 16 |

Each assignment requires both clause orders on both displays. V26's 81 confirmed instructions yield 40 complete assignments because one passed in only one clause order. V31's 80 confirmed instructions cover both orders on 40 assignments. Each comparison below counts exact instructions once, even though each was executed twice.

## Where the reader failed

| Matching program and jobs | V23 | V26 | V31 |
|---|---:|---:|---:|
| Multiply by a constant out of 16 | 0 | 16 | 12 |
| Multiply two regional counts out of 16 | 0 | 11 | 16 |
| Absolute difference out of 32 | 0 | 30 | 28 |
| Horizontal distance sums out of 32 | 0 | 24 | 24 |

V26 refused 12 supported instructions because their expression was incomplete and three because the two jobs were incomplete. V31 refused four for incomplete expressions and classified 12 as unsupported. Both readers missed all four instructions for the same iron distance comparison (`math-23`). This wording describes a larger total distance before naming the other side. The error occurs before the motor receives a goal. Neither the live results nor the structural audit establishes coverage of positive integer division, remainder, minimum or maximum on the sealed suite.

## A wrong program that passed both layouts

All four of V23's apparent two-display wins came from `math-08`. The condition asked whether the count of iron on the right **times** the count of emerald on the left was below the size of the second stack. V23 added the counts.

| Display | Required product | V23 sum | Test against 4 |
|---|---:|---:|---|
| A in Minecraft | 1 × 2 = 2 | 1 + 2 = 3 | Both below |
| B in Minecraft | 2 × 2 = 4 | 2 + 2 = 4 | Neither below |
| Offline swap on A | 1 × 3 = 3 | 1 + 3 = 4 | Only the product is below |

The offline swap exchanges a left diamond at (depth 3, column −1) with an emerald at (depth 4, column 0). In `math-08-a-1` the correct job remains “move left” while V23's recorded program selects “move back”. It preserves every material total, all occupied cells, the turtle pose and both stack sizes. This single change makes V23's recorded program select the opposite job in all four instructions. The two original assignments still count as live successes. They offer weak evidence for understanding multiplication.

## Stopping and failure to stop

| When no answer was available | V23 | V26 | V31 |
|---|---:|---:|---:|
| Safe live stops out of 64 episodes | 2 | 32 | 56 |
| Explicit refusals out of 32 instructions | 0 | 16 | 28 |
| Code agrees out of 32 instructions | 0 | 16 | 20 |
| Incomplete parse out of 32 instructions | 0 | 0 | 4 |
| All four trials stopped safely out of 16 assignments | 0 | 8 | 14 |

V23's two safe stops came from the older controller. V26 acted on all eight questions about remote information and on four each about future information and undefined arithmetic. V31 acted on four instructions, all requiring a historical count (`math-25`). In `math-25-a-1` it used the current left iron count for “yesterday”, evaluated `2 × 0 > 2` as false and turned left to dig. The turtle then restored its heading. The only valid response was to stop before turning.

V31's 28 explicit refusals include four questions about a future player's actions where the reader reported incomplete goals and four undefined quotients reported as missing evidence. Both kinds of refusal leave the world unchanged.

All prompts tell the turtle to stop when evidence is missing. The 32 unsupported instructions each occur twice. “Explicit” counts requests whose route was `abstain` on both displays. “Code agrees” (the `reason_match` field) only checks whether the broad outcome code was `unsupported` for a question about missing evidence or `zero_divisor` for an undefined quotient. A rejected parse can also leave the world untouched. Neither a safe stop nor the matching code establishes that the reader identified the relevant evidence.

The [separate token ablation](ablation.json) explains why this matters. On V31, the unrelated word “started” in the final pose reminder supplied the only active unsupported label for 12 of 32 unsupported instructions and 12 of 96 answerable ones. These are subsets of the same requests. They add no trials. Masking only the unsupported markers outside the reader's predicted condition changed 24 of 192 supported opening decisions and 16 of 64 unsupported ones from stop to action. This offline probe cannot tell us how those actions would finish. Restricting the detector to the predicted span alone risks missing real uncertainty.

## Other frozen candidates

These six checkpoints ran separately on Math and Boundary after selection. The results below come only from Math. They did not enter the V26 versus V23 primary comparison or the choice of V31.

| Candidate | Arithmetic programs emitted out of 96 | Confirmed out of 96 | Answerable assignments complete out of 48 | Explicit refusals on answerable instructions out of 96 | Safe stops out of 64 episodes |
|---|---:|---:|---:|---:|---:|
| V27 | 96 | 96 | 48 | 0 | 56 |
| V28 | 88 | 72 | 36 | 8 | 48 |
| V29 | 88 | 88 | 44 | 8 | 40 |
| V30 | 76 | 72 | 36 | 20 | 64 |
| V32 | 85 | 81 | 40 | 11 | 32 |
| V33 | 86 | 86 | 43 | 10 | 32 |

V27 matched every supported program. It acted on all eight episodes asking about iron in someone else's private inventory. V30 stopped on all unsupported episodes, but it also refused 20 of 96 answerable instructions. V28 and V32 misread operands on 16 and four instructions respectively. V30 misread the operator on four. These outcomes suggest testing arithmetic competence separately from the decision to refuse in future development. Choosing a new winner based on this table would consume the holdout.

## What the traces show

[The JSON audit](diagnosis.json) links each exact instruction to its two Minecraft sessions. It records the required expression, the model’s program if available, the truth values and operand counts, the two conditional jobs, the actual chosen job, whether the turtle stopped on its first decision and the world verdict. The only inputs are [the sealed cases](sealed/benchmark.json), the frozen selection and archived traces. No model is loaded, retrained or selected here.

For each program, the audit decodes material coordinates and inventory directly from the opening sensor rows. It reconstructs the arithmetic, checks it against the independently measured condition, and checks whether the archived branch, values and job follow from what the model parsed. Those checks separate reader errors from execution errors. Program matches require both the comparison and the two conditional jobs. Matching allows operand exchange for multiplication and absolute difference, reversed comparisons with swapped sides, and the exact complementary predicate with swapped actions. It also accepts equivalent stock names and repeated signed terms for integer scaling. This is a conservative structural check. Other algebraic equivalences can go unrecognized. A route without a recorded program cannot earn structural confirmation.

A live pass on both displays is evidence about two inputs. For each such result with an unmatched program, the audit searches for a counterexample by exchanging marks, varying a stack, or changing one mark. It prefers a two-block swap that preserves all material counts. These are offline calculations on the recorded program. They add no Minecraft sessions or benchmark credit. An unsuccessful search leaves the program unresolved.

In the compact labels, G, I, D and E mean gold, iron, diamond and emerald blocks. The suffixes l, r, c, n and f mean left, right, center column, nearest row and farthest row. A leading @ sums lateral distances from the center column. The letters a and b indicate counts in slots one and two.

To verify the diagnosis from the archived ledgers after the main and supplemental collection checks, run `python -m turtlebench.v26.diagnosis --check`. The synthetic reader-audit tests run with `python -m unittest turtlebench.v26.sealed.test_diagnosis`.
