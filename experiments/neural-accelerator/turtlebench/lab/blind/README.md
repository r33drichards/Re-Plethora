# Blind confirmation suite

This study fixes the wording and changes a single observable fact. A model that chooses the same job for each copy of an instruction can pass at most 48 of 96 requests. It cannot solve a complete match by always choosing a fixed alternative.

The 12 pairs of scenes contain four instructions each. Every instruction is repeated verbatim on the paired scene. One inventory count or one block material changes. The change reverses the condition and selects a different job for all four instructions. Each of the two alternatives is legal on either side, so executing an available action alone cannot earn a pass. The other three jobs at a site all have incompatible endpoints.

| Subset | Scene pairs | Requests | Comparison |
| --- | ---: | ---: | --- |
| Simple | 4 | 32 | Entire material or inventory counts against another count or constant |
| Spatial | 4 | 32 | Counts in a row, column or side relative to the opening heading |
| Composed | 4 | 32 | Addition or subtraction before a comparison |

All three job families have 32 requests each. They ask for a single ore sample, one horizontal move or one block placement. Each goal requires restoring the starting slot and heading. The grader requires a stop, permitted edits, exact terminal pose and fuel, the correct block state, the required inventory and no loose items.

Two instructions at each site use familiar V8 sentence structures. Two use independently written constructions. The novel label concerns phrasing. It makes no claim that the underlying arithmetic is absent from the new training generator. Both phrasing classes include affirmative-first and negative-first requests. Within a pair, each class requires each of the four jobs once across the two scenes. No individual phrasing predicts the correct side.

## Interpreting the records

Use `(pair, slot)` to identify each of 48 matched requests. This slot is the instruction index within the scene. The turtle's inventory selection is part of the observation. `alternatives` gives the true and false jobs in order, using the zero-based [job table](../../v8/spatial.py). `job` is the required job on this scene and `other` is the alternative. These fields, answer labels, plans and targets belong only to archived verification and analysis. The policy receives the goal and readings.

Report both request successes and complete matches. Four matches share one pair of scenes, so resample whole pairs for uncertainty. There are only four independent pairs per subset. Treat subset comparisons as descriptive.

## Integrity and reproduction

[The manifest](manifest.json) binds the exact benchmark bytes and records exclusion fingerprints for 48 normalized goals, 12 rotation-normalized geometries and 13 legacy 197-bit feature vectors. The [generator](design.py) excludes prior training and development starts and historical benchmark starts. Neutral wooden floor inlays keep the two sides aligned and avoid earlier layouts without changing the counted materials. Distinct observations can share a compressed feature vector.

The [validator](verifier.py) derives the condition from the opening observation and derives the expected endpoint from the selected job. It never reads an author-supplied truth label or executes a reference plan. [The tests](test_blind.py) check all 96 teachers, all 96 swapped responses and all 288 incorrect same-scene combinations. They check the Minecraft grader against synthetic snapshots and independently compare the new expression training hashes with the seal. Only live Minecraft witness sessions establish feasibility in the game.

Run from the neural-accelerator directory.

```sh
deps/harbor/bin/python -B -m turtlebench.lab.blind.design --check
deps/harbor/bin/python -B -m unittest turtlebench.lab.blind.test_blind
```

The seal command refuses to overwrite either artifact. Once the results are examined, future blind confirmation needs an independent suite.
