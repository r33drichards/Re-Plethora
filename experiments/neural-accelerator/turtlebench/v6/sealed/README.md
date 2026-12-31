# Sealed V6 evaluation

These 120 requests share 30 starting scenes. Every scene has four different
instructions, at least two different first witness actions, and four mutually
incompatible accepted endpoints. A policy that ignores the request and behaves
deterministically can solve at most one request per scene, or 25%, when its
observations are identical. The ceiling is conditional because Minecraft can
vary drops and other observations.

The independent, hand-written scenarios in `sites.py` include 32 building,
28 extraction, 28 farming and forestry, and 32 navigation and logistics cases.
The 859 witness decisions span all 20 commands, including stop. The witnesses
range from 1 to 20 decisions with a shared 24-decision cap. Witnesses establish
feasibility. Policies get the request and readings, never the witness or target.

## Leakage and integrity checks

`design.py` excludes normalized prompts, rotation-normalized block and drop
geometries, and initial V4 sensor vectors found in V4 replay, V5 train and
validation, or either previous evaluation. It also excludes the recorded first
vectors from the V5 Minecraft evaluation. A floor marker can distinguish
otherwise aliased starts. Markers are shared across all four requests.
These checks do not rule out related wording or similar action sequences.

`manifest.json` contains the SHA-256 digest of the exact benchmark bytes and
sorted SHA-256 digests of the normalized UTF-8 requests using `v5.data.norm`.
A trainer may check prompt overlap using the manifest alone. Keep the cases,
plans, targets, outcomes and generator out of training and selection.
This is a public, versioned holdout. After inspection, reserve a fresh suite
for the next independently sealed comparison.

From the experiment root run

```sh
deps/harbor/bin/python -B -m turtlebench.v6.sealed.design --check
deps/harbor/bin/python -B -m unittest turtlebench.v6.sealed.test_sealed
```

The check regenerates both files in memory and compares every byte. The
original `--seal` operation uses exclusive creation and refuses existing files.
Give a new benchmark a different directory instead of modifying this one.

## Scoring

The existing Minecraft verifier checks authorized edits, final position,
heading, selected slot, fuel, block states, inventory totals, chest contents
and remaining item entities. It allows extra carrot or seed yields for the
respective harvested crops. Exact fuel means a detour can fail despite a correct
construction. Alternative action sequences can pass if they meet all checks.
Unit tests check every reference endpoint against all four sibling targets,
including 360 negative comparisons that must differ beyond fuel.
Only the separate Harbor runs on Minecraft supply measured scores.
