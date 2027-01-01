# What the turtle understood

**V17 completed three fewer assignments than V14 on the new test.** Its successors show why it matters to teach the reader which words belong to an active command. On [Boundary](sealed/README.md), V23 recovered the correct program on 97 of 128 distinct prompts. V14 did so on 41 and V17 on 38. The biggest change came when the prompt mentioned an action that had been canceled. An irrelevant measurement still caused trouble.

## Recorded programs and Minecraft outcomes

Each exact instruction occurs on two layouts. We read the first committed program and verify that its structure is identical across those two sessions. The program must compare the right quantities and assign the right jobs to both answers to count as equivalent. The Minecraft grader independently checks the final world, inventory, fuel, heading, slot and stop. A prompt without a compiled program can still trigger an action through the earlier V8 policy.

| Boundary, 128 distinct prompts | V14 | V17 | V23 |
| --- | ---: | ---: | ---: |
| Compiled including inherited programs | 58 | 66 | 104 |
| Right comparison | 44 | 42 | 97 |
| Right assignment of jobs | 53 | 60 | 104 |
| Equivalent condition and response | 41 | 38 | 97 |
| Compiled but incorrect | 17 | 28 | 7 |
| No inspectable program | 70 | 62 | 24 |
| Passed both layouts out of 128 prompts | 41 | 38 | 102 |
| Minecraft sessions passed out of 256 | 151 | 146 | 228 |
| Both layouts and both orders passed out of 64 assignments | 20 | 17 | 49 |

V23 mapped both jobs correctly whenever it compiled a program. The 24 uncompiled prompts still count in the denominator. On 98 prompts the new reader produced an explicit pair of goals. We checked the source offsets for the chosen verbs, the material and direction, the target coordinates and the intended result. Both goal spans came from their correct clauses in all 98. Older readers compiled six additional programs. On V17 the two goal spans came from their correct clauses in 56 of 58 native programs.

| Equivalent Boundary programs out of 32 per group | V14 | V17 | V23 |
| --- | ---: | ---: | ---: |
| Neutral context | 28 | 23 | 32 |
| Obsolete measurement | 1 | 3 | 10 |
| Withdrawn action | 0 | 0 | 31 |
| Condition after the commands | 12 | 12 | 24 |

Each group uses a different set of layouts, comparisons and instructions. The differences between groups describe which cases worked. The within-prompt checks below test particular changes.

### A correct result can hide a mistake

V23 passed both layouts on five prompts where the recorded program used the wrong condition. We found a two-block swap that exposes each error without changing material totals. We changed a copy of each recorded sensor reading, ran the frozen policy and independently checked the result with the task verifier. These offline swaps have no impact on scoring or selection.

Four prompts come from `boundary-15`. The dispatch starts “The old label about the farthest row is irrelevant.” The active comparison counts all gold on the left, adds emeralds in the nearest row and asks whether the result is at most the number of iron blocks on the right. V23 counted only the left-hand gold **in the farthest row**. Both expressions agree on both original displays. All eight Minecraft sessions on this pair passed.

On display A, swap the iron at (3 forward, 1 left) with the gold at (5 forward, 1 left). The correct left side is still 3. V23 now counts 2. For `boundary-15-a-1`, the false statement 3 ≤ 2 calls for a step forward, while the model’s 2 ≤ 2 would send it left. Deleting the obsolete first sentence restores the intended program.

In the fifth case, `boundary-27-a-3`, V23 used the nearest emerald count in place of the nearest diamond count. Trading the iron at (3 forward, 2 left) with the emerald at (4 forward, 1 right) changes its reading to 2 ≥ 2. The reference test is 1 ≥ 2, so the false branch calls for a brick above. The reader would put glass on the right. The [records](diagnosis.json) attach each edit to the original prompt under `counterexample`. Each coordinate is a forward distance followed by a signed rightward offset.

## Which boundaries mattered?

The [diagnostic](diagnosis.py) reconstructs region labels from the exact condition and two active clauses in each authoring template. These annotations distinguish background text, the comparison, an action and an answer cue. The label ranges in the [records](diagnosis.json) use half-open offsets into the same token list as the controller. The confusion matrices follow this order, with reference classes in rows and predicted classes in columns. We replayed the frozen reader on **all** prompts, including those sent to a fallback after a failed parse.

V23 marked all 2,724 comparison tokens correctly, but it also marked 592 background tokens and 26 cue tokens as comparisons. V17 found 2,680 of the 2,724 and marked 1,237 other tokens as comparisons. Neither reader matched every region label on any whole Boundary prompt. Exact comparison spans are a more useful measure of where the reader isolated the test successfully.

The following results measure native reader programs offline, before fallback. They do not include any additional Minecraft actions.

| Boundary, 128 prompts | V17 | V23 |
| --- | ---: | ---: |
| Recovered exact test span | 44 | 96 |
| Native program compiled | 58 | 98 |
| Native program equivalent | 33 | 93 |
| Equivalent with the correct test region supplied | 75 | 109 |
| Equivalent with all four region labels supplied | 127 | 118 |
| Equivalent after deleting the first sentence | 70 | 109 |

Supplying the test region changes the predicted membership of comparison tokens only. A false comparison token outside the claim becomes background. Supplying all regions additionally corrects membership in active commands and answer cues. The original material, direction, comparison and action tags are unchanged in both probes. Job binding and arithmetic run with the same frozen weights. The last probe removes the leading note and reruns all predictions from the shorter text.

V17 benefited from the correct test region but still failed every withdrawn-action prompt in that intervention. Giving it all region labels recovered 32 out of 32. V23 already got 31 of those 32. Its remaining sensitivity was concentrated in obsolete measurements. Giving V23 the correct test region on that group raised native equivalent programs from 10 to 26. Removing the obsolete note also yielded 26. Neither probe establishes that a general reader can recover those boundaries automatically.

## Earlier Grammar suite

| Grammar, 128 distinct prompts | V14 | V17 | V23 |
| --- | ---: | ---: | ---: |
| Compiled including inherited programs | 82 | 82 | 90 |
| Right comparison | 64 | 49 | 84 |
| Right assignment of jobs | 82 | 75 | 90 |
| Equivalent condition and response | 64 | 44 | 84 |
| Compiled but incorrect | 18 | 38 | 6 |
| No inspectable program | 46 | 46 | 38 |
| Passed both layouts out of 128 prompts | 64 | 46 | 84 |
| Minecraft sessions passed out of 256 | 170 | 147 | 194 |
| Both layouts and both orders passed out of 64 assignments | 32 | 20 | 42 |

On Grammar the V23 reader produced 80 correct native programs, with four additional correct programs supplied by older readers. Supplying all region labels also yielded 80 correct native programs. No prompt switched from wrong to right or from right to wrong. V17 rose from 30 to 70 correct native programs when given all the region labels. Improving region boundaries alone cannot address every remaining miss.

## Checks and uncertainty

The [semantic comparison](../v10/meaning.py) expands each region into a sum of material indicators on the 15 cells. It normalizes signed integer comparisons, including reordered sums and aliases for the first and second inventory slots. An opposite comparison with swapped jobs is also equivalent. This is a conservative check. Some expressions can agree under additional restrictions on valid worlds.

Two V17 programs (`grammar-09-a-2` and `grammar-09-a-4`) passed both layouts but counted all gold in place of right-hand gold. The records include the same type of independently replayed swap as on Boundary.

The primary analysis treats layout pairs as units. The eight answer templates on Boundary recur in four pairs each. A descriptive sensitivity check instead swaps model labels jointly across every use of one wording template. On Boundary V23 completed between one and six more assignments than V14 on every wording template. All eight gains totaled 29. Leaving out any one template gives a gain of 23 to 28. Only two of 256 possible joint sign choices produced a change at least this extreme in absolute value. For V17 the same check gave 128 of 256. On Grammar the V23 gain of ten came from just three of the eight templates, and 64 of 256 sign choices were as extreme. These are descriptive checks on repeated templates. They do not quantify uncertainty on future writers or environments.

Run `python -B -m turtlebench.v17.diagnosis --check` from the experiment root with the project dependencies installed to recompute all records. The primary [score table](results/v17live/comparison.json) remains separate from the offline checks.
