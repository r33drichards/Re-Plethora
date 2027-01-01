# What did the compiled instructions mean?

On the **42 Order prompts that both systems compiled**, V9 and TurtleLab produced the same comparison all 42 times and read the same 35 conditions correctly. V9 assigned the two jobs to the right branches on 42 prompts. TurtleLab did so on 31. That difference accounts for nine additional two-world passes on this shared subset. Coverage is the larger remaining problem. Neither system compiled any of the 32 prompts in the spatial group.

| Minecraft Order, after freezing | TurtleLab | V9 |
| --- | ---: | ---: |
| Prompts compiled out of 128 | 48 | 50 |
| Correct expression among compiled | 37 | 39 |
| Correct true and false jobs among compiled | 34 | 50 |
| Individual passes with a wrong program | 11 of 65 | 7 of 85 |
| Two-world passes with a wrong program | 0 of 27 | 0 of 39 |
| Additional two-world passes on uninspectable fallback | 2 | 2 |
| All four episodes passed, both programs equivalent | 8 of 64 | 19 of 64 |

One success can hide a mistake. In `order-24-a-1` and `order-24-b-1`, V9 checked whether slot two alone exceeded eight. It held six items in both worlds. The two stacks together held eight and then nine. Digging overhead happened to be correct on the first run. The second run required digging ahead.

## How to read the counts

The [audit](meaning.py) uses the first logged program and raw observation from each Minecraft session, checks its computed values and committed job, and takes success from the verifier. Each exact prompt appears twice. The two orders of one assignment give four episodes. V8 fallback exposes no comparable symbolic program. Its successes remain in the game scores and are excluded from program accuracy.

The [reference formulas](sealed/sites.py) use `a` and `b` for slots one and two. These always hold bricks and glass respectively. The audit preserves material and spatial scope, counts equal signed terms in any order, and normalizes linear integer comparisons. It recognizes equivalent rearrangements, reversed comparisons, common factors and integer threshold shifts. A complemented test with exchanged jobs also counts as an equivalent decision. No extra matches arose from these algebraic rules. V9 directly names its true and false jobs. TurtleLab's two jobs are reordered when its reverse flag is set.

[Per-prompt evidence](meaning.json) includes the expressions, action mappings, session IDs, primitive commands and outcomes. These results describe the sealed set. Two observed worlds alone cannot establish equivalence on arbitrary future worlds.

```sh
deps/harbor/bin/python -B -m turtlebench.v9.meaning --check
```
