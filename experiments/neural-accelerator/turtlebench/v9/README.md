# V9 • Can the turtle follow the condition in either order?

[Interactive viewer](index.html) · [All 1,559 comparisons](results/v9live/episodes.csv) · [Full report data](results/v9live/comparison.json) · [Program audit](MEANING.md) · [Evaluation contract](PROTOCOL.md) · [Onboard instructions](port/README.md)

**V9 passed the retention checks and solved 19 of 64 new assignments in full.** TurtleLab solved 8 and V8 solved 0. The difference came from associating actions with true and false more reliably. The biggest remaining limitation is translating an unfamiliar condition into the right computation. V9 failed at least one of four episodes on 45 assignments. None of the 16 spatial assignments passed all four. This is a candidate for replication. No deployed default has changed.

## The test

Give the turtle two clauses in one order, then swap them verbatim. The required job must stay the same. Change one inventory count or one block material to flip the condition. Now the job must change, in either clause order.

The [new Order suite](sealed/README.md) has 32 independently designed scene pairs. Each pair has two assignments, each presented in both orders and on both worlds. Sixteen pairs use the same two jobs with opposite meanings. The other sixteen use different alternatives. This creates 128 distinct instructions and 256 episodes. All 256 reference runs passed. The primary unit is one assignment with **four correct end states and stops**. A fixed action or a fixed preference for the first clause cannot solve the group.

The new suite was authored separately. The model team used fingerprints to check for overlap and did not inspect the new prompts or results before the [freeze](freeze.json). There were zero normalized prompt collisions between the new evaluation and 24,000 training instructions or 640 development prompts. Rotation-normalized geometries and legacy feature vectors also had zero exact overlaps with the development set. Novel phrasing means independently written instructions. Individual words, clause fragments and underlying operations can recur. The original 319, Contrast 480, Sealed 120, Rules 160, Transfer 128 and Lab blind 96 were excluded from V9 training and selection. Prior research had already seen the results on those six suites.

## What changed in the seven suites?

| Minecraft requests passed | V8 | TurtleLab | V9 | V9 gains / losses vs Lab |
|---|---:|---:|---:|---:|
| Original, 319 | 307 | 307 | 307 | 0 / 0 |
| Contrast, 480 | 66 | 66 | 66 | 0 / 0 |
| Sealed, 120 | 16 | 16 | 16 | 0 / 0 |
| Rules, 160 | 23 | 22 | 23 | 2 / 1 |
| Transfer, 128 | 6 | 6 | 8 | 2 / 0 |
| Lab blind, 96 | 68 | 75 | 78 | 4 / 1 |
| **Order, 256** | **78** | **104** | **123** | **26 / 7** |

V9 matched every individual V8 grade on the first four suites. The four pre-Lab holdouts together rose from 111 to 113 of 888 versus V8. Transfer still has **zero complete pairs out of 64**. On Lab blind, V9 passed 35/48 two-world matches versus 34 for Lab and 27 for V8. On that suite's 48 unfamiliar requests V9 scored 32 and both controls scored 29.

| New Order outcome | V8 | TurtleLab | V9 | V9 first-action control |
|---|---:|---:|---:|---:|
| True clause first, 128 episodes | 37 | 55 | 59 | 59 |
| False clause first, 128 episodes | 41 | 49 | 64 | 28 |
| Same scene, both orders, 128 pairs | 6 | 19 | 43 | — |
| Same prompt, both worlds, 128 pairs | 5 | 29 | 41 | — |
| **All four, 64 assignments** | **0** | **8** | **19** | **0** |

Complete V9 results by domain were inventory 8/16, spatial 0/16, arithmetic 5/16 and mixed 6/16. Each domain has just eight scene pairs. The [matched analysis](comparison.py) uses whole scene pairs as the independent unit, preserving the two assignments per pair. The exact two-sided tests swap the labels within each pair. Paired bootstrap intervals use 20,000 draws stratified by domain. The two predeclared tests share a Holm adjustment.

| All four | Gained | Lost | Difference in percentage points | 95% interval | Adjusted p |
|---|---:|---:|---:|---:|---:|
| V9 against V8 | 19 | 0 | +29.69 | +15.63 to +43.75 | 0.0039 |
| V9 against Lab | 11 | 0 | +17.19 | +6.25 to +29.69 | 0.0313 |

These estimates concern this set of rules and layouts and exclude retraining variance. The separate **individual-episode** comparison with Lab was +7.42 points, with an unadjusted paired p-value of 0.125. The evidence is stronger for solving all four versions of an assignment than for an increase in overall episode accuracy.

## Did explicit slots cause the gain?

In a [post-freeze control](results/v9position/summary.json) the same V9 reader, integer arithmetic, fallback and controller ran on the 256 Order episodes. For compiled programs, the first stated action was assigned to true and the second to false. Every opening observation matched. This control passed **87/256** with no complete assignments. All 156 fallback grades and all 50 compiled true-first grades stayed the same. On the 50 compiled false-first cases the learned mapping gained 43 and lost seven versus that control. This isolates the learned assignment at inference time. The comparison against Lab also changes the reader, vocabulary and training corpus.

The [semantic audit](MEANING.md) compared the programs with the independently written formulas. Both readers produced the same arithmetic on all 42 texts both could compile. They got the same 35 expressions right. V9 assigned the actions correctly on all 42 versus 31 for Lab. Across V9's 50 compiled texts, all 50 bindings were correct but only 39 conditions were correct. Seven single-world passes used a wrong program. All 19 complete assignments had equivalent programs on both orders. Inspect *Passed with wrong expression* in the [viewer](index.html#inspect).

**The missing capability is recognizing the condition.** V9 compiled only 50/128 instructions and reverted to the V8 selector for the other 78. It passed 85/100 compiled episodes and 38/156 fallback episodes. Those subsets differ in difficulty. Neither reader compiled a single one of the 32 spatial prompts. The next experiment should supervise explicit operand spans, material, spatial region and arithmetic separately, including omitted repeated nouns. Keep the slot head frozen and vary one reading at a time. Require the computed values and final world state to be right. The current Order suite is now a regression suite. Confirmation needs fresh layouts and independent wording.

## Architecture and training

```text
instruction → 5-token tagger → expression and two jobs in textual order
                        │
                        └── structural roles and punctuation → shared two-logit head
                                                         ┌── TRUE job
                                    best joint mapping ──┤
                                                         └── FALSE job
opening block rows and inventory → integer condition → one committed job
current reading and progress + committed job → Lab controller → one turtle call
```

The [slot head](slots.py) sees only a structural window of six roles on each side of each action. The preceding reader sees instruction words. The slot head sees no task IDs, gold roles, execution plans, sensor values, job identities or grader feedback. Its two outputs per action are trained with a per-action loss and a joint assignment loss. Inference chooses the higher-scoring bijection. The [policy](policy.py) evaluates the expression against the opening reading and commits to one job until reset. Missing or unsupported expressions fall back to the V8 selector. Direct and conditional jobs use the frozen Lab motor. The general route uses the older TACT/V6 stack. A fallback can still be wrong. It is not a reliable request for clarification.

[Training](fit.py) uses a 43,882-parameter local tagger and a 5,330-parameter slot head. Total new trainable parameters are **49,212**. The [generator](language.py) creates 12,000 paired examples with explicit role tags. There are 24,000 prompts including 2,090 unsupported examples. The slot classifier trains on supported pairs and versions with punctuation removed. Both seeds have the same 2,200 tagger and 800 assignment updates. This is a hybrid with a learned parser and deterministic, limited arithmetic.

| Development simulator | Compiled episodes / 1,280 | Passed episodes / 1,280 | All four / 320 |
|---|---:|---:|---:|
| Seed 9201 | 66 | 644 | 34 |
| **Seed 9202** | **1,144** | **1,161** | **255** |
| 9202 with first action assigned to true | 1,144 | 637 | 2 |

The [selection rule](select.py) picked 9202. Both seeds retained 2,819 of 2,822 legacy routing probes. The [prefix stress test](prefix.json) ran after selection. Removing just “Use the first reading.” raised seed 9201 from 34 to 227 complete groups. It often tagged “first” as inventory slot one. Seed 9202 moved from 255 to 256. Both weight files and their training metadata reproduced byte for byte on this machine. That repeat verifies reproducibility, while the seed gap shows sensitivity to incidental phrasing.

## Evidence and disk

The [primary Harbor archive](results/v9live) contains **2,327 fresh sessions**. V9 played 1,303 historical requests. On the new 256, V8, Lab, V9 and a separate witness rotated through 1,024 sessions. Every historical V8 and Lab comparison uses pinned real Minecraft results, with matching opening readings and fixtures. Those 2,606 older sessions are separate from the new count. We checked 11,828 model decisions in replay. The [position control](results/v9position) added 256 fresh sessions for **2,583 new Harbor sessions**. Host inference issued primitive commands in Minecraft Java 1.21.1 with CC:Tweaked, verifying the terminal world, allowed edits and explicit stops in a separate grader. Beacon trials used normal ticks. The other worlds targeted 5 ms ticks. Timings across these worlds are not comparable to ordinary play.

Three additional [onboard GameTests](port/README.md) ran autonomous CC:Tweaked inference from a custom floppy. The disk used **4,143,705 of 7,000,000 bytes**. The turtle returned for coal and finished with 12 raw iron, then chose correctly on the separate two- and three-gold tests. All 51 onboard decisions matched Python replay. Cobalt agreed on 1,065/1,065 decisions when given identical pooled TACT vectors. These checks do not establish full-suite performance under onboard timing or memory constraints.

## Reproduce

Use the [benchmark environment](../README.md#regenerate-models-and-tasks) from the neural-accelerator directory. This run used Python 3.12.14, Torch 2.8.0 CPU and NumPy 2.3.5. Byte-level checks can depend on CPU kernels and compression versions. Do not disable Python assertions.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/v9 -t .
python -B -m turtlebench.v9.sealed.design --check
python -B -m turtlebench.v9.sealed.audit
bash turtlebench/v9/train.sh --check
python -B -m turtlebench.v9.prefix --check
python -B -m turtlebench.v9.collect v9live --replay
python -B -m turtlebench.v9.position
python -B -m turtlebench.v9.meaning --check
python -B -m turtlebench.v9.review --check
```

For new Minecraft runs, use [the live prerequisites](../README.md#run-all-harbor-tasks-in-minecraft), Docker and disposable server cache with the Minecraft EULA accepted. Use new run IDs. The primary run starts four worlds. On smaller machines pass one world number, 0 through 3, per launch under the same ID. Archive after all four exit.

```sh
export TB_RUN_ID=repeatv9
bash turtlebench/v9/run.sh
python -B -m turtlebench.v9.collect "$TB_RUN_ID" --archive
python -B -m turtlebench.v9.collect "$TB_RUN_ID" --replay
TB_PRIMARY=repeatv9 TB_RUN_ID=repeatposition bash turtlebench/v9/position.sh
```
