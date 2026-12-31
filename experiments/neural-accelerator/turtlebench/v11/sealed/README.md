# Grammar · A sealed Minecraft test of spatial language

Two instructions can require opposite jobs on the very same turtle. A single instruction can require opposite jobs after two blocks trade places. The [benchmark](benchmark.json) tests both distinctions, then exchanges the order of the action clauses without changing their meaning.

## Cases

There are **32 independent display pairs**, each with two assignments. Each assignment appears on both displays in both sentence orders. This gives 64 assignments, 128 distinct prompts and 256 Minecraft episodes. Half the display pairs require reversing the same two jobs for the second assignment. The other half use different pairs of jobs. Each site has four prompts. Correct direction, selected slot and protected blocks must be preserved. Execution must stop explicitly.

| Grammar group | Pairs | Example of what the turtle must understand |
| --- | ---: | --- |
| Shared noun | 8 | “Fewer gold blocks in the nearest row than in the farthest one” uses gold for both counts. |
| Fronted region | 8 | “In the leftmost column the count of iron blocks exceeds the gold block count on the right” introduces the first region before its material. |
| Compound regions | 8 | “The gold blocks to the left in the nearest row” selects an intersection. A second count in the same question has a different intersection. |
| Signed expressions | 8 | In “the number of iron blocks in the rightmost column equals your second stack size minus the count of diamond blocks in the nearest row,” the subtraction is on the right. |

Eight independent forms express the instructions in each group. Four place the answer cue before the command and four place it after. The two action sentences exchange positions verbatim. Every group includes all four starting headings twice. Starting worlds have 88 ore-sampling requests, 88 one-block trips and 80 single-block placements. The reference plans use 880 decisions including stops.

## What changed in the scan

Coordinates are relative to the starting heading. The display spans depths three to five and columns −2 to +2. Negative columns are left and positive columns are right. Every row and column has at least two marks. Nearest and farthest refer to the display. A pair swaps exactly two materials within one row or column. All material totals, occupied cells, heading, stock, fuel and nearby task hardware stay constant. Exactly one requested count changes by one and the required job switches. Each alternative is legal on both sides. A policy unaffected by that swap can score at most 50% on episodes and cannot complete any assignment.

## Sealing and independent checks

The [specification](sites.py) records each condition with a formula and an operand whose count changes. The [verifier](verifier.py) independently reconstructs all 32 predicates from block coordinates, slot counts and initial heading, then checks the exact endpoint. The [tests](test_sealed.py) cross-check every predicate against all 64 openings, verify one changed operand and reconstruct the jobs and truth labels from each instruction. They test the reference plans and wrong-but-legal alternatives against the Minecraft grader using offline state snapshots. Actual Minecraft reference sessions are logged in [the fresh comparison](../results/v11live/grammar/reference/combined.json).

The [generator](design.py) pins its predecessor's corpus and checks inherited V4–V10 exclusions. Its two outputs were written once before checkpoint selection. The [manifest](manifest.json) contains hashes of the authoring files, normalized prompts, geometry, panel footprints and legacy sensor vectors. It also hashes the 32 condition texts and 16 answer cues with command wording removed. The [separate audit](audit.py) checks these against every V11-series synthetic training and development prompt. It tests full condition and cue fragments as normalized substrings, in addition to exact prompt matching. This permits shared words, grammar components and legal primitive actions. The [audit report](audit.json) records file identities and all overlap counts.

The primary endpoint is the number of assignments passing all four episodes. Statistical comparisons use whole pairs of layouts as the independent units. The [semantic audit](../MEANING.md) measures the first program separately from execution. After disclosure, use this suite as a regression test and seal new instructions for future confirmation.

From the neural-accelerator directory, verify the archived artifacts with these commands.

```sh
deps/harbor/bin/python -B -m turtlebench.v11.sealed.design --check
deps/harbor/bin/python -B -m unittest -v turtlebench.v11.sealed.test_sealed
deps/harbor/bin/python -B -m turtlebench.v11.sealed.audit --check
```
