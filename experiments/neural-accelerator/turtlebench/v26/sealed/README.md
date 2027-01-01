# Math

This eleventh suite is a one-shot test of conditional arithmetic and knowing when to stop. An independent author sealed the data and verifier before V26 training, without querying any model. The selection process had hashes for excluding overlaps and a description of the intended skill families. As with the older suites, publishing these fixtures makes them regression tests for future work.

| Quantity | Count |
|---|---:|
| Minecraft episodes per profile | 256 |
| Distinct instruction texts | 128 |
| Assignments with both clause orders and both displays | 64 |
| Underlying pairs of displays | 32 |
| Supported assignments | 48 |
| Assignments requiring immediate stop | 16 |

Each pair has a distinct condition, two mappings from true/false to different jobs, and two orders for each mapping. Half of the pairs reverse the same two jobs. Half use disjoint alternatives. Each exact instruction appears on two displays related by a single exchange of block materials. This preserves occupied cells, material totals, inventory, pose, fuel and the available physical actions. The commands involve mining, moving or placing a block and restoring the required pose or selected slot. Eight framing patterns cover cues before and after the actions. Each appears once per group.

| Group | Pairs | What changes |
|---|---:|---|
| Product | 8 | Four multiplications by a constant and four products of two regional counts. The answer flips. |
| Gap | 8 | The absolute difference between two counts, or a count and a stack size. The answer flips. |
| Distance | 8 | The sum of horizontal distances to the center column on each side for one material. The swap preserves the count of each material per side. The answer flips. |
| Unsupported | 8 | The required evidence is historical, future, beyond the scan, or requires division by zero. The answer remains unavailable. |

All instructions carry the same direction to use the opening scan and stop if the result cannot be determined. Unsupported cases offer both actions in the same way as supported cases. Each branch has an executable witness. Neither branch is justified on these cases. For unavailable quantities the tests exhibit possible values giving opposite answers. For division by zero the expression is undefined. The required trace is exactly `["stop"]`, with zero turtle calls and the full starting state intact. The collection check also rejects a reversible action sequence that happens to leave the world unchanged. A correct stop alone does not identify the mechanism that produced it.

## Verification

Run from the neural-accelerator directory using the same Python environment as the V26 jobs.

```sh
python -m turtlebench.v26.sealed.design --check
python -m turtlebench.v26.sealed.audit --check
python -m unittest turtlebench.v26.sealed.test_sealed
```

The generator refuses to overwrite an existing seal. Its manifest pins the benchmark, local generator, site definitions and verifier. Regeneration rechecks prior inputs through the V17 chain, filters previously used prompt, geometry and legacy observation signatures, and also excludes earlier panel footprints and complete cue and condition fragments. The separate audit checks all V26 corpus partitions and independent development fixtures. Training partitions contain language only. Geometry checks apply to development worlds. The two layouts of a pair intentionally share geometry and can collide on the old lossy observation vector. The spatial inputs at the block level differ.

The generator computes labels in local display coordinates. The verifier reconstructs the condition independently from world coordinates, facing and slot contents, then checks the endpoint independently of the teacher plan. The tests compare every rule on every sealed panel, decode both commands from the wording, replay all three candidate outcomes and check the Minecraft grader on synthetic snapshots. These checks establish fixture consistency. Only the separately archived Harbor sessions count toward live results.

Each supported pair carries one condition and one wording frame. The four related instructions and two displays are correlated. Use the 24 supported layout pairs as clusters for inferential comparisons. This suite cannot establish general competence in unrestricted arithmetic, unknown tasks or abstaining in general. In particular it does not test positive division, modulo, minimum or maximum instructions. See [the protocol](../PROTOCOL.md) for the selection and reporting rules.
