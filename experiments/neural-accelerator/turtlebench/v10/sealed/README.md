# Spatial, a blind Minecraft evaluation for V10

Each request asks the turtle to use the initial scan to choose one of two legal jobs. The [benchmark](benchmark.json) contains 32 independent layout pairs, 64 logical assignments and 256 episodes.

**Every pair has identical material totals.** Two blocks exchange positions in a distant display. The opening inventory, heading, fuel, occupied cells and nearby work area stay fixed. Exactly one count mentioned in the instruction changes by one. That change reverses the correct job. Even a perfect count of each material across the whole world cannot distinguish the two sides.

## What changes

The display has three rows at distances three through five ahead of the turtle and five columns across. All directions use the opening heading. Left and right exclude the middle column. At least two cells remain in every row and column. For a test of row membership, two materials exchange positions within a column. For a test of column or side membership, both exchanged cells lie in the same row. This keeps counts along the other axis unchanged.

Each group contains eight layout pairs. Within every group the turtle begins facing each of the four directions twice.

| Group | What the turtle must compare |
| --- | --- |
| Region | A count in one row, column or side against a number |
| Compare | Counts from two named regions |
| Arithmetic | A sum or signed subtraction of regional counts against a number or another count |
| Mixed | A regional count combined with stock, a total or another regional count |

Each layout pair has two assignments requiring incompatible jobs on the same opening observation. Half the pairs reverse the mapping between the same two jobs and the two answers. The other pairs offer disjoint choices. For each assignment, swapping the two action sentences verbatim preserves the intended answer. Both sentence orders appear on both sides.

## Scoring and analysis

| Unit | Number | What counts as success |
| --- | ---: | --- |
| Episode | 256 | Correct final state, authorized edits and explicit stop |
| Exact prompt | 128 | Both worlds, fixed wording |
| Assignment | 64 | Both worlds in both clause orders |
| Layout pair | 32 | Both assignments, both worlds and both orders |

Report complete assignments alongside episode success. Resample or exchange model outcomes by whole layout pair. Eight episodes share a layout pair. A policy invariant to these swaps can achieve at most 50% of the episodes and zero complete assignments.

The [Order schema](../../v9/sealed/README.md) is unchanged. The policy receives the goal and observations. The labels, identifiers, jobs, targets and action plans are for grading, witnesses and analysis. The tasks include 88 ore-sampling requests, 88 horizontal moves and 80 block placements. Reference plans require 880 decisions, including stops. Offline checks validate the plans against simulated states. Live witness sessions establish feasibility in Minecraft.

## Integrity

The [manifest](manifest.json) records the exact benchmark digest, the authoring files and exclusion fingerprints. The [generator](design.py) checks legacy training, development and all seven published suites. It excludes previously used normalized prompts, rotation-normalized layouts and 197-bit legacy sensor vectors. It also excludes earlier display footprints after stripping materials, floor details and local hardware. The resulting 32 footprints are distinct. Shared wooden floor inlays avoid legacy feature collisions across pairs. Within 29 of the 32 pairs the two worlds share a legacy sensor vector. Their raw observations and regional count channels differ in every pair.

The [independent validator](verifier.py) measures the condition from raw positions, computes the required endpoint and never executes the teacher. The [tests](test_sealed.py) compare a second interpretation of all formulas using sensor values, check the single exchange, sentence order and job bindings, and reject incorrect plans with the Minecraft grader on synthetic snapshots. The [separate audit](audit.py) checks fingerprints against the V10 corpus without reading answers or scores. Exact exclusion still permits shared vocabulary, operators and primitive actions.

Run from the neural-accelerator directory.

```sh
deps/harbor/bin/python -B -m turtlebench.v10.sealed.design --check
deps/harbor/bin/python -B -m unittest -v turtlebench.v10.sealed.test_sealed
deps/harbor/bin/python -B -m turtlebench.v10.sealed.audit
```

Both archive files are write-once. Once the scores have been inspected, use these cases for regression and create fresh cases for future blind tests.
