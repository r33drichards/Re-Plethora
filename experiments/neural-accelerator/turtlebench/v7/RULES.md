# V7 training rules

[IFBench](https://arxiv.org/abs/2507.02833) separates verifiable constraints used in training from constraints used to test transfer. Here the verifier checks what happened in a synthetic turtle world. It has no input for prose generation or string matching. A valid answer requires a successful sequence of primitive actions, an explicit stop, the requested final state and the appropriate edits.

## What varies

Each training site has five requests that share the initial fixture. At least two actions are required across their first decisions. The requests have distinct endpoints even when fuel is ignored. Each has two equivalent rewrites. Counts, materials, headings, ripeness, fuel, obstacles, available slots and the destination of cargo can all matter.

Before exclusions, 15 of the 20 training rule families include at least one *identical string* that requires different action sequences on different sites. For example, the same request to use a material on a bridge may require slot selection on one site and immediate placement on another. The four development-only operators never occur as training rules. These are development probes, separate from the sealed Minecraft evaluation.

| Training domain | Rules | Contract |
|---|---|---|
| Extraction | `cap`, `leave`, `seam`, `sample` | Stop digging at a quota or bedrock, preserve a trailing section and deposit the rest, take a run of like materials and return, or take one matching sample without moving. |
| Harvest | `ripe`, `sow`, `first`, `basket` | Harvest until the first unripe crop, replant a limited ripe prefix, work on just the nearest crop, or collect an exact quantity and fly home. |
| Construction | `span`, `edge`, `panel`, `equip` | Use the named material for a fixed span, pave until a marker with the requested slot, place a single panel in the requested direction, or select material without placing it. |
| Logistics | `dispatch`, `consign`, `supply`, `haul` | Deliver the original stack, transfer all fuel between chests, replenish only below a stated threshold, or restock while either keeping or depositing the original cargo. |
| Navigation | `clear`, `steer`, `align`, `range` | Move up to a cap on available fuel, turn to the open side at a barrier, face a marker, or refuel for a fixed retreat only if needed. |
| Development only | `skip`, `vacancies`, `reserve`, `midpoint` | Ignore a number of ceiling tiles before taking a sample, sow only vacant plots, spend only the fuel above a reserve, or reach the midpoint of a lane. |

## How verification works

The [generator](rules.py) keeps the instruction, its structured arguments and an executable witness together. Arguments and witnesses are trainer metadata. Only the instruction and live observations reach the deployed policy. `expectation` reconstructs the required endpoint from the initial fixture and rule arguments, without stepping any actions or reading the witness. It uses the simulator’s inventory routines and simplified crop yields. `verify` checks position, facing, slot, fuel, inventory, chest contents, blocks, item entities and the multiset of edits. A different valid route can pass. Spending extra fuel, briefly changing a protected block, or calling a failed API cannot. Exact fuel and inventory placement make these synthetic checks stricter than some natural-language interpretations. The independent Minecraft grader determines the benchmark outcomes.

The generator produces candidate sites before overlap filtering. The data manifest gives the retained counts. From the neural-accelerator directory run the following checks.

```sh
python3 -B -m unittest turtlebench.v7.test_rules
```

The tests execute all 11,000 synthetic demonstrations, reject each other goal’s endpoint at the same site, check that missing stops, failed calls and extra edits are rejected, and confirm that harmless alternate commands can pass. None of these counts are in-game measurements.
