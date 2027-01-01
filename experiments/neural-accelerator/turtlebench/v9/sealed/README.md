# V9 blind evaluation of clause order and changing observations

Can a turtle keep the same goal when two instruction clauses trade places, and change its goal when one observed fact changes?

The [benchmark](benchmark.json) contains **32 independent pairs of layouts**, each with two logical assignments. Each assignment appears in four episodes. The turtle sees one of two worlds and one of two clause orders. The clauses move verbatim. The change between worlds is one item count increasing or decreasing by one, or one block changing material. That fact reverses the correct answer for every instruction in that pair.

| Unit | Count | Success requires |
| --- | ---: | --- |
| Episode | 256 | Finish the requested job and stop |
| Matched request | 128 | Pass both worlds under one exact instruction |
| Same job in two orders | 128 | Pass both clause orders on one world |
| Logical assignment | 64 | Pass both worlds in both orders |
| Layout pair | 32 | Pass both assignments in both orders on both worlds |

A fixed choice based solely on the text can succeed in at most half the episodes. A policy that always takes the first mentioned job has the same ceiling. Neither strategy can solve a complete logical assignment. Compare models by paired layout, keeping all eight episodes together for uncertainty estimates. The small number of layouts limits what the results can establish.

## Task design

Each group has eight layout pairs and 64 episodes.

- **Inventory** compares the two starting stacks or checks a threshold.
- **Spatial** counts blocks in a row, column or region relative to the turtle's initial heading.
- **Arithmetic** uses an explicit sum or signed subtraction of counts.
- **Mixed** combines inventory and world readings.

The display ahead spans three rows at depths three through five and five columns centered on the opening heading. Every row and column contains at least two blocks, with distinct missing cells for each layout pair. Left and right exclude the central column. Changing a block uses two materials that remain present in both worlds. Independent floor inlays avoid previous sensor signatures. The inlays and every other nonessential detail are identical on both sides.

Each site has two incompatible jobs and four distinct prompts. At half the layout pairs the second assignment reverses the mapping of the same two jobs to the condition's answers. The prompts then use the same words, even when they require different actions. At the other half the assignments have disjoint job choices. Both jobs in any one instruction are legal under both starting states and have different first reference actions.

There are 88 ore-sampling, 88 one-block travel and 80 block-placement episodes. The reference plans total 896 decisions including stop. The Minecraft grader checks the terminal state, permitted edits, inventory, loose items, orientation, selected slot and fuel. Offline tests check the plans against both the simulator and grader. Actual Minecraft feasibility requires the live reference runs.

## Reading the archive

Only the goal and current observations belong in policy input. The remaining fields serve the host, independent witness and post-run analysis.

| Fields | Meaning |
| --- | --- |
| `pair`, `site` | Pair of layouts and individual starting world |
| `slot` | Prompt index 1–4 within the pair, independent of inventory selection |
| `assignment`, `order` | Logical assignment 1 or 2 and the clause listed first |
| `binding` | Whether the second assignment uses the inverse mapping or disjoint jobs |
| `alternatives` | True and false jobs, in that order regardless of clause order |
| `job`, `other` | Required and opposite jobs using the [V8 job table](../../v8/spatial.py) |
| `truth`, `rule` | Author labels checked by the [independent validator](verifier.py) on the first observation |
| `novel` | Independently authored wording with no exact normalized prompt overlap |

The novelty test covers exact normalized prompts. Words, grammatical patterns, arithmetic operators and primitive actions may recur across datasets. The compact V4 sensor vector aliases the two worlds in 30 of 32 layout pairs. The raw opening readings and the V8 count channels distinguish all 32. Interpreting a result requires knowing which sensor representation a policy received.

## Integrity and reproducibility

The [manifest](manifest.json) binds the benchmark and its three authoring modules, plus fingerprints for 128 normalized prompts, 32 rotation-normalized geometries and 34 legacy vectors. The [generator](design.py) extends the historical exclusions through V8, the Lab confirmation suite, its expression training set and paired development screen. The [separate V9 audit](audit.py) compares only fingerprints after sealing. It pins 24,000 training prompts, 640 development prompts and 640 development starts. No model weights or results enter the design or audit.

Run from the neural-accelerator directory.

```sh
deps/harbor/bin/python -B -m turtlebench.v9.sealed.design --check
deps/harbor/bin/python -B -m turtlebench.v9.sealed.audit
deps/harbor/bin/python -B -m unittest -v turtlebench.v9.sealed.test_sealed
```

The tests check every reference endpoint against an independently derived expected state, execute both answers on both worlds, decode action clauses, verify exact swaps, reject all incompatible same-site jobs and require an explicit stop. The seal writer refuses to replace either archive file. After inspection this suite can serve as a regression test. Future blind confirmation requires new cases.
