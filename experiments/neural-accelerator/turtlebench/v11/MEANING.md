# What changed in the Minecraft decisions

**V11 and V14 assigned the right jobs to true and false every time they built an inspectable Grammar program.** More than a third of prompts still had no inspectable program in V14. Successful episodes alone can conceal misunderstanding. For example, the V14 fallback passed 24 episodes but never passed both worlds for the same prompt.

## Unfamiliar grammar

| Frozen Minecraft policy | V10 | V11 | V14 |
| --- | ---: | ---: | ---: |
| Passed episodes out of 256 | 122 | 160 | 170 |
| Complete four-episode assignments out of 64 | 15 | 28 | 32 |
| Compiled prompts out of 128 | 62 | 68 | 82 |
| Correct complete programs out of 128 | 33 | 56 | 64 |
| Correct mapping when the cue precedes the command | 30/30 | 32/32 | 40/40 |
| Correct mapping when the cue follows the command | 19/32 | 36/36 | 42/42 |
| Left-hand spatial terms recovered out of 140 | 62 | 68 | 76 |
| Right-hand spatial terms recovered out of 144 | 57 | 68 | 84 |
| Individual passes with a wrong compiled program | 16 | 12 | 18 |
| Passes on both worlds with a wrong compiled program | 0 | 0 | 0 |

All three models compiled the same **62 prompts** plus additional prompts for the successors. On the shared subset V10 read the condition correctly on 45 and mapped both jobs correctly on 49. V11 got those parts right on 50 and 62, V14 on 46 and 62. Each successor corrected all 13 of V10's action reversals. Twelve of those repairs also had the correct condition.

V14 compiled 14 more prompts than V11, gaining 12 equivalent programs and losing four. It fixed none of the 12 wrong expressions V11 had already compiled. **Coverage drove V14's net gain** on these instructions. On each model every complete assignment had equivalent programs in both orders.

| Complete assignments by language group, out of 16 | V10 | V11 | V14 |
| --- | ---: | ---: | ---: |
| Shared noun | 2 | 4 | 6 |
| Region before material | 3 | 6 | 8 |
| Combined row and column | 2 | 10 | 12 |
| Signed arithmetic | 8 | 8 | 6 |

Compound filters account for eight of V11's net 13 additional completions. When the same introduction and command patterns are grouped, V11 improved on five of eight wording templates, tied on three and lost on none. One template accounts for six of the 13 gains. The exploratory wording-level two-sided swap test gives p = 0.0625 for V11 versus V10. Removing any single template leaves a positive gain of seven to 13 assignments across the remaining 56. The primary [layout-pair comparison](results/v11live/comparison.json) asks a separate question.

## Where did the spurious filter come from?

All four V11-correct Grammar programs that V14 lost use one condition from layout pair 27. It asks whether the count of emerald blocks on the right exceeds the sum of gold in the center column and diamonds on the left. V14 counted emeralds only in the farthest row on the right. The instruction began “Read the distant panel once.” The tagger interpreted “distant” as a row filter on the first operand.

The [prefix diagnostic](intro.py) reran the two newer taggers after the comparison. It kept all input words, model weights and predicted labels, except for neutralizing labels before the annotated start of the condition. This uses a known boundary from the held-out data. It estimates sensitivity to introductory text, without validating an automatic solution. The check includes **only native programs**, excludes fallback, and issues no Minecraft actions.

| Correct native programs out of 128 | V11 | V14 |
| --- | ---: | ---: |
| Frozen tagger and binder | 52 | 60 |
| With preamble tags masked | 60 | 84 |
| Gained / lost | 8 / 0 | 24 / 0 |

In 16 of the improved V14 prompts the only neutralized label was `distant → s.far`. The other eight, also improved by V11, had the introductory words “Take the opening display as your evidence.” The reader labeled “Take” as a dig command and “as” as a comparison boundary. The [diagnostic records](intro.json) show every affected program. These results suggest testing learned condition boundaries on fresh unseen introductions before adopting any changes.

## Did the changes fix the original Spatial errors?

Both successors corrected all 16 previously wrong spatial comparisons and all 12 action reversals among V10's compiled Spatial prompts. Both jobs and the condition were correct after each repair. Each successor also lost 12 previously correct programs.

| Spatial replay | V10 | V11 | V14 |
| --- | ---: | ---: | ---: |
| Passed episodes out of 256 | 180 | 212 | 232 |
| Complete assignments out of 64 | 33 | 44 | 52 |
| Correct programs out of 128 | 68 | 88 | 104 |
| Correct action mapping among compiled prompts | 84/96 | 100/100 | 120/120 |
| Left-hand spatial terms recovered out of 164 | 128 | 120 | 140 |
| Right-hand spatial terms recovered out of 64 | 36 | 52 | 56 |

The new condition errors all introduced an extra far-row filter on the first operand. Each came from one of two introductions mentioning a “distant display” or “distant panel.” For example, `spatial-03` asked whether fewer than two gold blocks were on the right. Both successors counted only those in the farthest row on the right.

[Masking the preamble tags](spatial-intro.json) with the same privileged boundaries as in the Grammar diagnostic changed correct native programs from 76 to 96 of 128 for V11 and from 96 to **128 of 128** for V14. Every gain removed only `distant → s.far`. There were zero losses. The count of native programs before masking excludes fallback routes, so it is lower than the whole-policy figure in the table. This result isolates a language error on a previously seen test. Automatic identification of the condition boundary and execution of revised instructions remain untested.

## How to read these measurements

Each exact prompt is paired across both worlds. A pair of action clauses and its reverse form one assignment. A model gets a complete assignment only if all four Minecraft sessions pass the independent endpoint grader. These tables count the **first program** committed by the controller. Correct plans sometimes arise without a matching symbolic program. Inspecting the chosen action on a single world can overstate understanding.

- **Compiled** means the trace contains an inspectable program. The V11 and V14 totals include inherited V10 and V9 routes. A V8 fallback has no symbolic form and contributes to game outcomes but receives no credit for an explicit condition, operand or job mapping.
- **Operand recovery** requires the correct side of the comparison, material, sign and all applicable axes on a single term. Reordered additions count. A duplicated term cannot cover a missing one. Only spatial terms are counted. Stock and literal values still matter to the complete comparison.
- **Correct condition** uses normalized integer comparisons. The audit converts each material mask to a linear sum over 15 display cells and checks signed counts from the starting scan. Equivalent algebraic rearrangements count. Stock aliases are valid because the two inventory slots always hold bricks and glass in that order.
- **Correct mapping** requires both candidate actions assigned to the correct truth labels, independently of whether the condition was correctly parsed. **Equivalent program** requires the right condition and mapping, or the complemented condition with reversed mapping. This is a conservative symbolic check. Some equivalent Boolean decisions under additional domain restrictions may escape recognition.
- **Wording sensitivity** groups by the eight complete action templates. Each occurs with four display pairs, covering eight assignments. The exploratory calculation jointly exchanges model labels within each template, enumerating all 256 combinations. It does not replace the prespecified layout-pair analysis. Eight forms leave substantial uncertainty about unfamiliar language beyond this suite.

The [trace analysis](meaning.py) uses the frozen checkpoint identities, job receipts, opening scans, public formulas and independent verifiers. It does not call any policy. The [Grammar records](meaning.json) and [Spatial records](spatial-meaning.json) include observed operands, truth values, cue position, precommitted jobs and primitive calls. Any counterexample is a hypothetical change found by the audit and carries no Minecraft credit.

Run from the neural-accelerator directory.

```sh
deps/harbor/bin/python -B -m turtlebench.v11.meaning --check
deps/harbor/bin/python -B -m turtlebench.v11.meaning --spatial --check
deps/harbor/bin/python -B -m turtlebench.v11.intro --check
deps/harbor/bin/python -B -m turtlebench.v11.intro --spatial --check
```
