# Matched instructions in two Minecraft scenes

This suite asks whether an agent can use a reading to change its behavior **while the entire instruction stays fixed**. V7’s earlier rule suite varied both wording and state across paired requests. This suite holds the wording byte-for-byte identical and changes a single stack size or a distant block material.

There are 128 requests at 32 sites. The sites form 16 pairs. Each site has four different jobs with mutually incompatible endpoints. The four instructions reappear at the paired site with their conditions reversed. The resulting 64 distinct instructions cover eight new combinations of inventory and spatial reasoning. Each combination has one pair with a stock change and another with a panel change. Each pair contributes four trials on each side.

## Reading a trial

Each turtle starts with bricks in slot one and glass in slot two. The panel sits three to five blocks forward, with left and right defined by the starting heading. The panel contains gold, iron, diamond or stone. The requested job depends on both the stocks and the panel.

| Rule | Condition on the opening observation |
| --- | --- |
| Indexed gold | Number a row of five from one on the left. Is the block at the brick count gold? |
| Net stock | Does the brick count minus glass count equal gold count minus iron count across the five tiles? |
| Diagonal count | Is there one gold tile per glass item across the four corners and center of a three-by-three grid? |
| Boundary count | Does the number of adjacent material changes along a five-block row equal the brick count? |
| Row shift | Does shifting a four-block row right by the glass count, with wraparound, reproduce the farther row? |
| Edge load | Is the brick count twice the number of iron tiles sharing an edge with the center tile? |
| Open window | Is there exactly one diamond strictly between the two positions indexed by the stack counts? |
| Column matches | Does the glass count equal the number of same-material columns across two rows of four? |

The selected branch asks for an ore sample, a block placement, a harvest, or a two-block trip with the starting heading restored. Each activity accounts for 32 requests. A correct branch still requires a valid sequence, authorized edits, the specified final state, and an explicit stop. The live grader permits variable wheat seed drops. It checks that no items remain loose.

## What to measure

Compare total successes out of 128 and **both scenes solved** out of 64. An agent that perfectly executes one fixed branch per prompt can solve exactly half the requests and zero complete matches. An agent taking the same effective action sequence for all four jobs at one site can satisfy at most one of those four jobs. Changing the first action by itself earns no credit. Different legal routes may lead to the same endpoint.

For paired analysis, group the two scenes by `pair` and the corresponding requests by `(pair, slot)`. The metadata field `slot` means the instruction index within its site. The inventory slot appears inside the observation. All four goals on each side share the same scene, so uncertainty estimates should resample whole scene pairs. There are only two scene pairs per rule. Per-rule rates are descriptive.

## How the seal works

The [manifest](manifest.json) commits the exact bytes of the [benchmark](benchmark.json). It also provides SHA-256 fingerprints of 64 normalized instructions, 16 rotation-normalized layouts and 19 distinct initial 197-bit legacy vectors. Some distinct raw observations have identical legacy encodings. [Generation](design.py) rejects overlaps with prior training and development sets, the original Minecraft tasks and the previous 480, 120 and 160 holdouts. Neutral emerald floor inlays distinguish layouts from earlier data and are fixed across each pair. New training and development data use the three fingerprint lists for exclusion.

Only the natural-language goal and current observations belong in the learned policy. Rule names, labels, alternative indices, reference trajectories and targets are evaluator metadata. [The independent verifier](verifier.py) derives the condition and terminal requirements directly from the initial observation and alternatives. It never reads the author's truth label or executes the reference plan.

[Tests](test_sealed.py) check all 128 witnesses, 384 crossed jobs from the same scene and 128 legal but wrong paired responses. They require a single reading change, the same instruction and a different first witness command in every match. These are offline contract checks. Separate Minecraft witness runs check feasibility in the actual game.

From the neural-accelerator directory, verify the archived bytes and run the tests.

```sh
deps/harbor/bin/python -B -m turtlebench.v8.sealed.design --check
deps/harbor/bin/python -B -m unittest turtlebench.v8.sealed.test_sealed
```

The generator refuses to overwrite either sealed file. After publication these tasks are useful as regression checks. Future blind evaluations require another independent seal.
