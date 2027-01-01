# Boundary · sealed paired Minecraft test

The test asks a turtle to decide which condition is active, what task each answer calls for and which parts of the message to disregard. The [256 episodes](benchmark.json) use 32 independently generated display pairs. Each pair tests two distinct job assignments with the same comparison. Both possible jobs are physically legal. Each assignment is tested on both layouts under both clause orders. The primary score requires four passes per assignment, for a maximum of 64.

## What varies in the instructions

| Context | Pairs | Example or arrangement |
| --- | ---: | --- |
| Context | 8 | A neutral dispatch note precedes the comparison. |
| Record | 8 | A discarded reading precedes the comparison. “Disregard the old report of four gold blocks on the right.” |
| Retired | 8 | A withdrawn command precedes the active order. “The previous order to dig the ore on your right was canceled.” |
| Deferred | 8 | The two answer clauses precede the comparison. “The condition follows its two possible outcomes.” |

The first sentence never affects the correct answer. Each group has eight distinct comparisons. Two compare regions of the same material, two compare different materials, two intersect a row and a side and two require addition or subtraction. Every group includes all eight wording templates once. Four put the answer cue before the command and four put it after. The independently authored conditions, job assignments and scenes differ across groups. Differences in scores across groups cannot isolate the causal effect of an introduction.

Each opening scene has four prompts. The same commands trade answers in half the pairs. The two assignments use disjoint sets of commands in the other half. Reversing the two sentences within one assignment leaves the required job unchanged. The prompts include 88 ore samples, 88 one-block moves and 80 block placements. Every initial compass heading occurs twice per group.

## What varies in the world

The panel occupies depths three through five and columns −2 through +2 relative to the opening heading. Each row and column has at least two marks. The reference formulas count gold, iron, emerald and diamond blocks. They can also use the two inventory stack sizes. Each independent layout pair trades two blocks. All material totals, occupied cells, fuel, inventory, task hardware and heading are fixed. Only one requested operand changes by one, reversing the truth value. Ignoring relative position limits a controller that always executes the same job on a matched pair to at most 50% individual passes and zero complete assignments.

The [generator](sites.py) reuses the validated panel sampler, task hardware and primitive commands of the earlier studies. The [verifier](verifier.py) reconstructs all predicates directly from world coordinates and checks endpoints independently. [Contract tests](test_sealed.py) check all 32 predicates against all 64 openings, rederive commands from active clauses, test the reference plans against the Minecraft grader on offline snapshots, and reject legal but incorrect alternatives. The reference actions total 904 decisions including stops. The [live reference archive](../results/v17live/boundary/reference/combined.json) is separate from these checks.

## Seal and exclusions

The [manifest](manifest.json) hashes the dataset, its generator sources, earlier inputs and exclusion keys. It was written before model selection. [Prior exclusions](design.py) include the nine earlier benchmark suites and the historical training and development inputs. The seal includes 32 new panel footprints independent of material assignment, 32 task geometries, 35 legacy observation signatures and 128 distinct normalized prompts. A legacy signature is a coarse encoding and can repeat inside this benchmark.

The [audit](audit.json) tested 52,000 distinct training and 512 development prompts. It found no overlap with the new prompts, with the 32 complete condition phrases or with any of the 16 answer cues after removing command wording. This check strips punctuation and spaces and ignores case. Geometry, panel footprints and legacy observation vectors also had zero overlap with the new development openings. Vocabulary and command primitives intentionally overlap.

The [diagnostic](../DIAGNOSIS.md) uses the known spans only after freezing. Newer training runs should treat these disclosed prompts as a regression test.

Run from the experiment root with its Python environment.

```sh
python -B -m turtlebench.v17.sealed.design --check
python -B -m turtlebench.v17.sealed.audit --check
python -B -m unittest turtlebench.v17.sealed.test_sealed turtlebench.v17.sealed.test_diagnosis
python -B -m turtlebench.v17.diagnosis --check
```
