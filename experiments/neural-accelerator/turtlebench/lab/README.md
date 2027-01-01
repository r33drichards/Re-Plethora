# TurtleLab • What made the turtle change its mind?

[Open the offline review](index.html) · [Research and source code](RESEARCH.md) · [Protocol](PROTOCOL.md) · [Run ledger](ledger.json) · [Minecraft comparison](results/lablive/comparison.json) · [Error analysis](diagnostics.json) · [Floppy guide](port/README.md)

**Keep V8 as the recommended checkpoint.** A learned instruction reader plus a small integer interpreter gave the turtle seven more complete matches on an independently authored test. It still mishandled unfamiliar phrasing, lost one net request on older holdouts and failed the retention requirement. This experimental checkpoint is available separately. Nothing switched automatically.

## Which change helped in Minecraft?

A complete match requires success on two worlds given the **same words**. One observed material or inventory count changes, which switches the required job. Both jobs are executable. Repeating the same job can score half the requests and zero complete matches. The [blind suite](blind/README.md) has 12 scene pairs with four instructions each. The author knew the skill domains. We checked exclusions by fingerprint and locked the policy and ledger before seeing results.

| Fresh 96 | V8 requests | Lab requests | V8 complete | Lab complete |
|---|---:|---:|---:|---:|
| Counting | 26/32 | 26/32 | 13/16 | 13/16 |
| Spatial filters | 28/32 | 28/32 | 14/16 | 14/16 |
| Combined arithmetic | 14/32 | 21/32 | 0/16 | 7/16 |
| **Total** | **68/96** | **75/96** | **27/48** | **34/48** |
| Familiar forms across all three | 39/48 | 46/48 | 16/24 | 22/24 |
| Unfamiliar forms across all three | 29/48 | 29/48 | 11/24 | 12/24 |

Eight requests improved and one regressed. The unfamiliar group traded one win for one loss. Wording comparisons also vary which action corresponds to true, so they cannot isolate wording alone. All 96 independent witness plans passed. Both policies solved every request for which they chose the right job. Both completed all four goals at 7 of 24 sites.

A [second Minecraft run](results/labcross/summary.json) crossed readers and movement controllers using the frozen weights. We measured the same requests again in another world, rotating all five profiles. We did this after selection to identify the mechanism. It adds no independent layouts.

| Instruction reader | Original controller | Perturbed controller |
|---|---:|---:|
| V8 | 68 requests · 27 pairs | 68 requests · 27 pairs |
| Lab | 75 requests · 34 pairs | 75 requests · 34 pairs |

The reader swap reproduced every changed verdict. On these scenes the controller swap changed none. This matters because the development simulator suggested the opposite priority.

Only four scene pairs changed the total, all in arithmetic. Their net changes were +1, +3, +2 and +1 requests. For the +7.29 percentage point difference the exact two-sided paired swap test gives p = 0.125, or 0.75 after Holm correction over the six request comparisons. The exploratory complete-match difference is +14.58 points, p = 0.125. The [analysis](comparison.py) also bootstraps 20,000 samples of whole clusters within each domain. Its positive interval for the new suite is conditional on four improved arithmetic layouts with no losses at the layout level. It cannot represent unseen arithmetic layouts or training-seed variation. Evidence for a broad gain remains weak.

### Where the reader failed

The candidate generated a complete expression for **16 of 48 instructions**. Across their 32 requests the comparison was correct 32 times. Four times, on two instructions, the reader associated the truth value with the wrong action. In one case the first action preceded “except when” and the second described the exception. The reader selected the first action for a true condition. Open the [viewer](index.html#worlds) and choose *Episode regression* to see both readings for `lab-09-*-1`. The other case began the action clauses with “When it fails”. The remaining 64 requests used V8's selector. Those had 47 passes and account for 17 of the 21 failures. [Exact results by wording, order, rule and selected path](diagnostics.json)

### Regression checks

| Published Minecraft suite | Archived V8 | Fresh Lab | Wins / losses | Complete pairs, V8 → Lab |
|---|---:|---:|---:|---:|
| Original | 307/319 | 307/319 | 0 / 0 | — |
| Contrast | 66/480 | 66/480 | 0 / 0 | — |
| Sealed | 16/120 | 16/120 | 0 / 0 | — |
| Rules | 23/160 | 22/160 | 1 / 2 | 4 → 3 of 80 |
| Transfer | 6/128 | 6/128 | 0 / 0 | 0 → 0 of 64 |

Those four prior holdouts fell from 111 to 110 of 888. Only ten Rules requests reached the new interpreter and no Transfer request did. In both Rules losses the reader treated “longest streak of adjacent iron blocks” as the total iron count. The one Rules gain was accidental. It compared the literal row length five with three when asked about distinct materials. A syntactically complete expression can still discard a critical concept. [Rules traces](results/lablive/rules/trial/combined.json)

The first run used 1,495 live sessions across four disposable Minecraft Java 1.21.1 worlds. These cover 1,207 published tasks for Lab plus three profiles on the new 96. Pinned historical V8 openings matched all 1,207 fresh openings. The new profiles had matching openings on all 96. The second run added 480 sessions, for **1,975 new Harbor sessions**. Harbor grouped tasks into world batches with one fresh session per request and profile. These are real CC:Tweaked calls with host inference, verified world changes and a separate grader. Beacon cases ran at normal tick length, the other worlds targeted 5 ms ticks. The ledger captures actions, scores, sensor readings and final states. Replay verified 9,430 model decisions in the first run. The [three onboard tests](port/README.md) ran separately with the entire model on the custom floppy.

## How we tested competing hypotheses

We adapted the baseline, fixed metric, experiment log and keep/discard loop from [David Cortés at Shopify](https://shopify.engineering/autoresearch), [pi-autoresearch](https://github.com/davebcn87/pi-autoresearch) and [Karpathy's program](https://github.com/karpathy/autoresearch/blob/master/program.md). The [finite Python loop](search.py) uses 19 model configurations including the baseline, with five diagnostic controls. Some configurations deliberately repeat the same weights. It holds updates fixed, records parents and guardrails and retains the best eligible checkpoint. No Pi installation or continuing process is required.

Following [Analysis of Competing Hypotheses, pp. 14–15](https://www.cia.gov/resources/csi/static/Tradecraft-Primer-apr09.pdf), we specified what could contradict each explanation in the [protocol](PROTOCOL.md). The explanations can coexist. We give the most weight to interventions that distinguish them. Training accuracy, a shared improvement across related probes and repeating the same worlds carry little independent weight. [Research notes](RESEARCH.md) connect the alternatives to source implementations of compositional augmentation, neural execution, grounded language and action feasibility.

| Explanation | Most informative conflicting or supporting evidence | Judgment |
|---|---|---|
| A. Routing alone | Using conditional cues routed 960/960 development requests, up from 882. Complete pairs only rose 219 → 225 and legacy routing fell 2,819 → 2,118 of 2,822. | Reject as sufficient. |
| B. Soft numbers alone | Executing the top V8 operands exactly added just one more pair, 225 → 226. | Grounding operands and clauses matters. |
| C. A wider reader | After suppressing unknown tags, width 32 scored 414 and 422. Width 96 scored 424 and 420 under the same two seeds. | Width advantage reverses. More storage alone has weak support. |
| D. Compositional reading | One learned reader on the V8 controller raised correct job pairs 314 → 423. Its advantage survived the live controller swap, concentrated on arithmetic. | Supported within a narrow domain. |
| E. Controller sensitivity to neighboring cells | With the correct job supplied, randomized inputs raised 292 → 480 pairs on each seed. Autonomous matched runs rose 265 → 423. In live matched trials the controller added zero. | Strong for sparse development layouts. Weak explanation of these live errors. |
| F. Following wording alone | Swapping the opening readings between twins for job choice alone dropped 424 → 2 pairs. Adding a distant irrelevant oak log changed zero action paths for either model. | Specific readings drive decisions on this screen. |
| G. Unknown words generate stray operators | With the same controller, suppressing tags at unknown token centers changed 314/423/399/312 to 414/424/422/420 across the four fits. It can also discard an essential concept such as “streak”. | Helps stability. Unsafe as a universal default. |

The [pilot](pilot/ledger.json) motivated G before live evaluation. Its archived scripts are snapshots. Use the top-level scripts to reproduce the complete two-stage search. The winner must keep at least 98% of general development prompts on their legacy path, stay within two percentage points on familiar pairs and fit a conservative 7,000,000-byte bound. Its [freeze](freeze.json) pins the checkpoint, candidate curves, data and code. A second training run reproduced all eight component weight files and their metadata byte for byte.

## What runs on the turtle

1. The new reader sees a five-token window at each instruction word. A learned embedding and two linear layers with SiLU predict 50 semantic tags for operands, regions, relations and actions. The selected width-96 reader adds 38,498 parameters. It ignores tags at unknown centers while preserving neighboring context.
2. A hand-written compiler assembles a limited two-job integer expression. It reads quantities from the opening block rows, inventory, position-relative regions and other V8 channels. A missing expression returns control to V8's selector. The general path still uses the frozen TACT and V6 stack. This is a hybrid policy with explicit semantic supervision.
3. The selected job stays fixed. The conditional controller predicts one primitive at a time from the job, progress and current observations. The API receives no task ID, answer labels, grader signals or teacher plan. The [Lua code](port/program.lua) implements the extra path. [Disk and trial instructions](port/README.md)

The [reader corpus](expressions.jsonl.gz) has 12,000 distinct synthetic instructions and 402,548 labeled tokens. Both seeds at both widths use 1,000 AdamW steps of 512 token windows each, with neighboring words randomly masked. The [motor experiment](motor.py) retrains both seeds from the same 23,464 V8 training states and 160 short plus 640 full updates. The treatment randomizes non-target cells and sometimes removes inventory indicators from non-building examples. Training labels and target cells stay fixed.

The [development screen](screen.jsonl.gz) has 480 **pairs** across 320 source sites. It is separate from the published 480 **requests**. Arithmetic and paraphrase subsets share 160 sites. The [independent audit](screen_audit.json) verified 960 successful teachers and 960 rejected swapped plans, and found no exact overlaps by the tested fingerprints with the four held-out suites or the new blind set. Interpreting “difference” as absolute instead of ordered subtraction would change 21 development labels. The selected policy rose from 219 to 424 complete development pairs. This is a selection score. The live suite and development score are on different distributions.

## Next experiment

Train an explicit pair of true and false action slots with clause boundaries and a prediction for unsupported operations. Generate four forms per scene by independently flipping the condition and swapping the action clauses. Two transformations preserve the job and two reverse it. Cross sparse versus crowded layouts with each and score correct predictions on all four forms. Require that an unsupported operation cannot silently become a total. Use independent authors and more unseen layouts for confirmation. The current 96 have now been examined and must be treated as regression cases.

## Reproduction

Start in the neural-accelerator directory with the [benchmark environment](../README.md#regenerate-models-and-tasks) and [V8 dependencies](../v8/README.md). Use the pinned Torch and NumPy versions for checksum comparisons. Keep Python assertions enabled.

```sh
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/lab -t .
python -B -m turtlebench.lab.blind.design --check
bash turtlebench/lab/train.sh --check
python -B -m turtlebench.lab.check_screen --replay
python -B -m turtlebench.lab.collect lablive --replay
python -B -m turtlebench.lab.factor labcross
python -B -m turtlebench.lab.diagnostics --check
python -B -m turtlebench.lab.review --check
```

The fresh launches require the [live Minecraft prerequisites](../README.md#run-all-harbor-tasks-in-minecraft), Docker, the disposable server cache and acceptance of the Minecraft EULA. Use unused run names. The first launch starts four server processes. For less memory, pass one world number per invocation with the same run name until all four finish.

```sh
export TB_RUN_ID=repeatlab
bash turtlebench/lab/run.sh
python -B -m turtlebench.lab.collect "$TB_RUN_ID" --archive
python -B -m turtlebench.lab.collect "$TB_RUN_ID" --replay
TB_RUN_ID=repeatcross bash turtlebench/lab/factor.sh
```

The [primary archive](results/lablive) contains raw server ledgers per world, Harbor submissions and verdicts, and combined results per suite. The [crossed run](results/labcross) retains every profile including the reference. Only frozen model arrays are needed to replay. The full retrain rebuilds eight component checkpoints in `deps/lab`. The [decision file](decisions.json.gz) preserves every screen outcome in ledger order by candidate name.
