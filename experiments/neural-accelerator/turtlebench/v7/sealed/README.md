# Sealed V7 rule evaluation

The benchmark isolates **ten new decisions about visible state**. Each rule is tested in two work settings. Each setting contributes two matched sites, which together form a pair. At each site a turtle receives four requests with mutually exclusive outcomes. This gives 40 starting states and 160 requests.

Each matched site differs from its twin by one inventory count or one material in the block scan. The four corresponding requests retain the same condition, alternatives and final obligations, with different phrasing. The changed reading flips the required response. Compare the two requests by the metadata fields `pair` and `slot`. This index is unrelated to the active inventory slot. All 80 matched requests have opposite correct actions on the other side, even though the wrong action is executable.

## What is unseen?

The split follows [IFBench’s separation of instruction rules](https://arxiv.org/html/2507.02833v3#S2). During training the turtle may have seen similar words, resources, edits and primitive commands. The following **predicate definitions** are excluded from the supervised and reinforcement training tasks and both development splits. This is a statement about TurtleBench task design. The frozen text encoder's broader pretraining may contain related concepts.

| Predicate | Question about the opening observation |
|---|---|
| Equal halves | Is the combined stock even? |
| Whole batches | Is the first count an integer multiple of the second? |
| Mirror | Is a material sequence unchanged when reversed? |
| Majority | Does gold hold a strict majority? |
| Lever | Is the signed distance sum of gold tiles about the midpoint zero? |
| Exclusive or | Is exactly one end iron? |
| Path | Can orthogonal steps through gold reach the opposite edge? |
| Palette | Are exactly three different materials present? |
| Ring alternation | Does each material change on every step around the closed perimeter? |
| Longest run | Is the maximum consecutive iron count exactly two? |

Each rule has eight true and eight false examples. The 20 [training rules and four development rules](../rules.py) involve extraction, harvest, construction, delivery, motion and resource conditions. They do not test these ten relationships. The old 319, 480, 120 and earlier training data were reviewed for the same distinction. The new rules operate over raw readings. Learned feature transformations may erase information needed to solve them.

## How to interpret a score

- **Both sides solved** is a stronger measure than individual request success. It requires changing the response under a meaningful change in readings. The paired requests also vary sentence framing, so the effect cannot be attributed exclusively to the changed reading.
- A deterministic model ignoring language could satisfy at most one of four incompatible requests when its actions and environment outcomes are identical. A language-aware strategy that identifies the two possible actions but ignores the condition can score much higher. Perfectly executing the first alternative mentioned would solve 82/160 requests and 23/80 pairs. Perfect execution of a fixed logical branch would get 80/160 and 0/80 pairs. Those are constructed baselines, not extra Minecraft runs.
- Each pair uses every one of the eight sentence framings once. They are assigned by a fixed shuffle. Each framing has 8–12 true conditions out of 20. With hindsight a perfect executor choosing the observed majority branch per framing would solve 90/160. No framing determines the correct choice. Use [the framing audit](audit.py) to reproduce these figures.
- The number of independent settings is limited. Resample the 20 matched pairs together. Treat individual rule scores as descriptive, since each has two matched layouts.

## Integrity

The [seal](manifest.json) commits the exact [benchmark bytes](benchmark.json) and includes SHA-256 digests of 160 normalized instructions, 20 rotation-normalized geometries and 23 legacy initial vectors. These exclusion fingerprints are the only test information needed for training. Shared floor inlays avoid accidental geometry and feature reuse across pairs and earlier training. Several twins intentionally share a 197-bit legacy vector despite their distinguishable raw readings. The inlays are identical between twins.

The [independent validator](verifier.py) computes the required branch and endpoint from raw readings without executing a witness. The original Docker grader checks the actual Minecraft actions, authorized edits, final blocks, pose, selected slot, fuel, inventory, chest contents and item entities. It allows variable wheat seed yield. No witness action enters either learned policy. Unit tests exercise all 160 witnesses, 480 incompatible requests from the same site and 160 executable but wrong responses from the paired site. The separate Minecraft witness run tests feasibility in the live environment.

The test data are public after release. Future blind comparisons need a new sealed set. Regenerate and check the current seal in memory from the neural-accelerator directory.

```sh
deps/harbor/bin/python -B -m turtlebench.v7.sealed.design --check
deps/harbor/bin/python -B -m unittest turtlebench.v7.sealed.test_sealed
deps/harbor/bin/python -B -m turtlebench.v7.sealed.audit
```
