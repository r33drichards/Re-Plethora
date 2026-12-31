# V8 · Choosing a job from sensor readings and carrying it out

[Open the offline review](index.html) · [Protocol](PROTOCOL.md) · [Training and selection](training.json) · [New sealed benchmark](sealed/README.md) · [Raw Minecraft data](results/v8live)

**Keep V6 as the default.** V8 preserved the three older scores and earned 20 more passes on Rules. The newly blind test exposed a remaining failure. V8 solved just one side of six matched instructions and neither side of the other 58. It never solved both sides of an identical instruction when a sensor change reversed the required job. The [predeclared switch criteria](PROTOCOL.md) required a gain in complete matches.

| Fresh Minecraft tasks | V6 | V7 | V8 |
|---|---:|---:|---:|
| Original · 319 | 307 | 300 | **307** |
| Contrast · 480 | 66 | 61 | **66** |
| Sealed · 120 | 16 | 11 | **16** |
| Rules · 160 | 3 | 1 | **23** |
| Transfer · 128 | 3 | 3 | **6** |
| Total · 1,207 | 395 | 376 | **418** |
| Rules, both scenes · 80 pairs | 0 | 0 | **4** |
| Transfer, both scenes · 64 pairs | 0 | 0 | **0** |

The totals weight every request equally. They mix familiar and previously reported tasks with genuinely new ones. The final two rows are stricter measures of the same cases. Only Transfer fixes the precise wording across both states.

**On the turtle.** The [7 MB floppy port](port/README.md) used 3.93 MB including full TACT, leaving 3.07 MB free. An additional onboard GameTest completed the return-for-coal task in 23.728 seconds. Two onboard condition checks selected both correct jobs and completed one. The five-suite table above used host inference with real Minecraft turtles.

## Why the score changed

V8 had 23 new passes and zero lost passes against V6 across 1,207 requests. The first three suites had exactly the same pass and fail IDs. The [paired analysis](results/paired.csv) uses 20,000 resamples of layouts, sites or matched scene pairs. On Rules, the gain was 12.5 percentage points, with a marginal 95% interval of +5.0 to +20.0. Only six of 20 scene pairs improved. The exact cluster swap test gave p = 0.03125 before and 0.375 after Holm adjustment for 15 comparisons. On Transfer, all three gains came from **one scene pair**, on net stock. The difference was +2.34 points, with an interval of 0 to +7.03. Those intervals describe the sampled scenes. They do not include seed or server variation.

| Opening decision | Rules · 160 | Transfer · 128 |
|---|---:|---:|
| Sent to V6 | 123 | 120 |
| Handled by the new conditional network | 37 | 8 |
| Both required jobs among the two predicted candidates | 24 | 6 |
| Selected the correct explicit job | 20 | 3 |
| Selected the correct explicit job and passed | 20 | 3 |
| Passed via V6 | 3 | 3 |

These [diagnostics](results/v8live/diagnostics.json) separate routing from job selection and execution. V8 took the general route on all 319 original tasks, 479 of 480 contrast tasks and 118 of 120 previously sealed tasks. The remaining three used the conditional route. No live request used the new direct route. The covered jobs include movement direction but lack distance. **32 Transfer requests ask for two blocks of travel.** The strict grade still requires both blocks.

### Could it see the change?

The [matched readings](results/v8live/diagnostics.json) differed in all 64 identical-instruction pairs. Both V8’s object rows and count channels distinguished every pair. V7’s first-step features distinguished 40. Only four pairs actually entered the V8 conditional network on both sides, and none switched the chosen job. V8’s first primitive differed on three pairs via the general controller.

In [offline replay](results/v8live/interventions.json), swapping the object rows alone between scenes changed zero V8 job choices on either suite. Swapping counts alone changed two of 160 choices on Rules and zero of 128 on Transfer. Swapping both yielded the same counts. The probabilities moved slightly. Single-channel swaps can produce inconsistent input. A missing job on a general route counts as missing on both sides. These numbers describe the complete policy, including the router.

A [second replay](results/v8live/route_probe.json) forced the conditional route with the same frozen weights. On Transfer the network identified both candidates on 102 of 128 requests, up from six. Explicit job matches increased from 3 to 55. It changed the branch on only 8 of 64 pairs and matched both required jobs on just 3 pairs. On Rules, explicit job matches increased from 20 to 80. This intervention supplied the route, executed no commands and awarded no benchmark credit.

The [language audit](results/v8live/language.json) found that 29.7% of Transfer word occurrences map to a single unknown token in the new network, including “minus”, “twice”, “between”, “positive” and “negative”. The corresponding rate was 8.2% in conditional training and 15.3% on development prompts. The training corpus contained 90.5% of distinct five-token windows from conditional development and only 10.8% from Transfer. This measures a vocabulary and phrasing gap. It cannot attribute individual failures to unknown words.

### Where the next experiment should spend the space

Use the spare floppy capacity to test wider text and spatial encoders against the same smaller model. First improve the curriculum. Mix direct and conditional paraphrases with similar multi-step instructions, add examples where counts agree but arrangements differ, and vary travel distance and adjacent obstacles. Measure routing recall, both candidate jobs, branch switching and motor execution on independent development scenes. Compare equal training budgets with and without the curriculum. Keep these five published suites for regression checks and seal new examples before choosing another model.

## What was held out

The original 319 check familiar behavior. The 480 contrast cases, 120 earlier sealed cases and 160 Rules cases were held out from the new curriculum and candidate selection. Prior versions had already been scored on those three sets. The [data manifest](data/manifest.json) reports zero collisions for normalized prompts, rotation-normalized layouts and legacy opening features between the four excluded suites and the checked training and development data. Fingerprint checks do not establish that semantically related tasks are absent.

Only [Transfer](sealed/README.md) was newly blind. A separate author fixed the [128 cases](sealed/benchmark.json) and [seal](sealed/manifest.json) before training. They combine stock counts with spatial rules, such as indexing into a row, comparing two rows after a shift, or counting material changes. The 32 sites come in 16 pairs. Every site has four incompatible jobs. Each instruction reappears byte for byte at the paired site. A single stack count or block identity changes, switching the correct answer. A policy that always executes the same branch perfectly can pass half and complete zero pairs.

## What ran in Minecraft

Six Harbor jobs coordinated disposable Minecraft Java 1.21.1 GameTest worlds with CC:Tweaked. Each job contains many live turtle sessions. The three policies ran once per request in the accepted batches, with all models rotating order in the shared beacon and Transfer worlds. The 1,070 other historical tasks ran in separate worlds for each policy. Beacon sites used normal game speed. Other worlds targeted 5 ms ticks. Timing on the latter cannot be read as stock player wait time. Another world ran all 128 Transfer reference plans, which passed **128/128**. They are excluded from the model totals.

The first shared Transfer batch had invalid starting states. Before either turtle acted, the readings for sessions [198](results/discarded/world-4/ledger/198.jsonl) and [199](results/discarded/world-4/ledger/199.jsonl) showed missing mature wheat and loose items at the same cell. The [collector](collect.py) rejected that batch. We discarded all 384 model sessions together and reran the entire batch on a fresh world with identical specifications, stack and weights. No scores from that batch enter the comparison. The [incident audit](discarded.py) checks both archives and confirms all replacement starts were valid.

The [raw archive](results/v8live) includes Java world snapshots, sensor replies, command receipts, unnormalized action scores and the independent Docker verifier outputs. The [decision explorer](index.html) works offline and includes a trace for every request. Use [individual outcomes](results/outcomes.csv), [paired comparisons](results/paired.csv), [rule families](results/rules.csv) or the [full comparison](results/comparison.json) to analyze the results separately.

## What the turtle receives

[One instruction and the latest reading](policy.py) are the only public inputs. The current observation includes the previous command, pose, facing, fuel, inventory, selected slot, nearby blocks and dropped items in relative coordinates, immediate floor and any fuel-chest offset. The in-game CC:Tweaked turtle and its sensor supply the inventory, fuel, slot, block and item readings. The read-only GameTest observer also contributes pose, heading, floor, terrain details and crop age. For the five Harbor comparisons the model runs on the host. Separate [onboard tests](port/README.md) run the same weights in Lua. Each decision emits one primitive action or a stop out of 20 labels. There is no action mask. A failed command, unauthorized edit, wrong endpoint or missing stop can fail the job.

```text
                       one instruction
                              │
               learned routing and span detection
                  │           │             │
               general      direct      conditional
                  │           │             │
                  │           │       two candidate jobs
                  │           │             │
                  │           │       choose from the opening
                  │           │       object tokens and counts
                  │           │             │
                  │           └─────┬───────┘
                  │           remember one job
                  │                 │
           frozen V6 + TACT   primitive controller
            current reading   current pose, slot, inventory,
                  │           local blocks, previous action
                  │                 │
                  └────────┬────────┘
                      one CC call
                 or an explicit stop
```

V8 is a modular extension of V6. V6 is the stronger previous general controller. Both the base and TACT remain frozen. A learned router chooses among the base, a single direct job and a conditional choice between two jobs. Direct predictions below 0.97 confidence defer to V6. The added language network uses ordered word embeddings, a small synonym vocabulary, convolutional context and token-level action and direction scores. The narrow job vocabulary represents a dig or harvest, a move or a placement with one of four materials, plus a direction. It has no distance field. The code for two consecutive moves, for example, cannot be requested explicitly through that vocabulary. General goals can still run on the V6 path.

The [sensor encoder](spatial.py) creates a separate row for each block, dropped stack, inventory slot and floor. It retains the provided coordinate, heading-relative coordinate, quantity, slot, crop age, known material flags and a short code for the full identifier. The saved trace's `features` field holds the exact UTF-8 bytes of the canonical observation. The network consumes structured values derived from that observation. The review page exposes those values separately. The 32-bit identifier code can collide. The auxiliary count channels cover six materials and eight spatial regions, inventory, fuel and loose items. They do not encode the answers to benchmark predicates.

The [decision model](net.py) learns which two quantities to read, how to compare them and whether the first or second stated job goes with a true condition. An attention layer also takes the raw object rows and contributes a learned correction. The job is chosen once. It persists even if a subsequent turn or edit changes the readings. The [separate controller](net.py) repeatedly scores commands using that job, the opening orientation, and the current local state. Subsequent steps do not re-evaluate the opening condition. The general route uses the V6 representation. The new spatial inputs do not reach all three routes equally.

## Curriculum and selection

The [protocol](PROTOCOL.md) fixed the screen before training. The [generator](corpus.py) supplies demonstrations, including verb offsets, candidate jobs, quantity references, comparison, polarity and trajectories. Those annotations are training labels. They are absent at deployment. The [manifest](data/manifest.json) and [training data](data/train.jsonl.gz) describe 5,000 groups with 19,757 distinct normalized requests. Each group offers four prompts. Mixed wording can invert the order of the alternatives independently. As a result, 1,479 of 1,800 mixed training groups have two or three different target jobs per scene, despite the stronger claim in the generator comment. Across both conditions, the four jobs each appear twice. The sealed tasks require all four distinct outcomes at every site.

| Phase | Training examples | Objective |
|---|---:|---|
| Primitive completion | 23,464 teacher decisions from 6,400 direct jobs | Start with one operation and stop. Add turns, selecting a material, restoring heading and slot, and stopping. |
| Direct language | 6,400 jobs on 1,600 sites | Locate a requested action, direction and material. Distinguish a short task from a longer general goal. |
| Simple choices | 12,800 requests in 1,600 paired groups | Choose between two jobs from quantities in the observation. Keep matched worlds together in the batch. |
| Mixed choices | 14,400 requests in 1,800 paired groups | Vary spatial subsets, comparison language and the order of alternatives. Replay easier examples. |

The first two phases share direct examples. Total new task instances are **33,600**. The language curriculum also replays [4,310 earlier instruction strings](data/general.json.gz) as examples to route to V6. [Training](train.py) uses 800 updates of 256 action examples for the controller. The decision model uses 200, 400 and 480 updates of 96 requests in the three language phases. Their weights and optimizers are separate. The comparison uses the same samples and schedule at each width for each seed. It does not isolate the effect of curriculum order against shuffled training.

### Does capacity matter?

| Width · seed | Added parameters | Direct /480 | Conditional /2,560 | Both scenes /1,280 | Given correct job /2,560 | General routed to V6 /2,822 |
|---|---:|---:|---:|---:|---:|---:|
| 24 · 8101 | 13,869 | 150 | 2,257 | 1,047 | 2,560 | 2,812 |
| 24 · 8102 | 13,869 | 111 | 2,219 | 1,062 | 2,560 | 2,819 |
| 64 · 8101 | 59,729 | 134 | 2,488 | 1,220 | 2,560 | 2,820 |
| **64 · 8102** | **59,729** | **243** | **2,511** | **1,234** | **2,560** | **2,819** |

These are synthetic [development](data/dev.jsonl.gz) runs. The 480 **direct development** requests here are independent of the 480 contrast benchmark. General routing measures how often requests took the frozen path, independent of whether V6 could complete them. All four candidates passed the 98% routing threshold. The [selection score](select.py) averages direct success, paired success and general routing. The winning [checkpoint](policy.npz) is fixed in the [manifest](training.json) as `f8e13febf308bf703f54303fdf7de9c2a2e4f7d2ea08a773d96b65a6c7513de0`.

Across the two seeds the wider model solved **95.9% of development pairs**, up from 82.4%. The controller given the correct job solved every conditional development episode at both widths. This points to capacity helping the decision stage on this curriculum. Only the selected model faced the live benchmarks.

A [post-selection check](direct.json) helps explain the direct results. Among 480 direct requests the model ranked the direct route first on 363. Only 234 cleared the confidence threshold. V6 received the other 246. The combined policy passed 243. Telling the model each request was direct and letting it predict the job lifted this to 478. Giving it the actual job lifted it to 480. This artificial intervention uses information a deployed router would lack. No threshold was adjusted after looking at the results.

### Does it fit in a turtle?

The [storage audit](capacity.json) measures the extension separately from its dependencies. V8 adds 49,341 decision and 10,388 execution parameters. The compressed extension is 231,207 bytes. Its standalone weights could fit the recorded 1,000,000-byte internal quota. It also needs the V6 checkpoint and TACT. With the current dense controller layout, packed support, encoder tensors and tokenizer, the estimate is **3,013,187 bytes before code**. The standard floppy holds 125,000 bytes. The [native port](port/README.md) includes the full TACT files and Lua code. The 7,000,000-byte custom disk reported **3,933,898 bytes used and 3,066,102 free**. This is room for at most 766,525 more float32 entries if nothing else grows. The actual allowance is smaller once code and metadata grow. Disk use does not establish a working-memory or latency budget.


## Reproduce the experiment

Run from the neural-accelerator directory. The first two commands regrade the accepted and discarded batches with stock Python 3.12. Neural replay and training use the [CPU environment and TACT files](../README.md#regenerate-models-and-tasks). Keep assertions enabled. The complete project download includes the pinned TACT files.

```sh
python3 -B -m turtlebench.v8.collect v8live
python3 -B -m turtlebench.v8.discarded
export PATH="$PWD/deps/harbor/bin:$PWD/deps/jdk/bin:$PATH" PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1
python -B -m unittest discover -s turtlebench/v8 -t .
python -B -m turtlebench.v8.sealed.design --check
python -B -m turtlebench.v8.corpus --check
python -B -m turtlebench.v8.capacity --check
python -B -m turtlebench.v8.abstention --check
python -B -m turtlebench.v8.collect v8live --replay
python -B -m turtlebench.v8.diagnose --check
python -B -m turtlebench.v8.probe --check
python -B -m turtlebench.v8.route_probe --check
python -B -m turtlebench.v8.coverage --check
python -B -m turtlebench.v8.analyze --out deps/v8-audit
python -B -m turtlebench.v8.review --comparison deps/v8-audit/comparison.json --check
bash turtlebench/v8/train.sh --check
```

The [training script](train.sh) checks the datasets, builds input tensors, trains both seeds at both widths, screens all four candidates and checks the frozen winner and manifest. Exact equality assumes the same numerical libraries and CPU settings.

For a new live run, follow the [disposable server setup](../README.md#run-all-harbor-tasks-in-minecraft). Use a fresh ID each time and keep output separate. To lower peak memory, invoke `run.sh` once per world index from 0 to 5 with the same run ID.

```sh
export TB_RUN_ID=repeat1207
bash turtlebench/v8/run.sh
python -B -m turtlebench.v8.collect "$TB_RUN_ID" --archive
python -B -m turtlebench.v8.collect "$TB_RUN_ID" --replay
archive="turtlebench/v8/results/$TB_RUN_ID"
python -B -m turtlebench.v8.diagnose --archive "$archive"
python -B -m turtlebench.v8.probe --archive "$archive"
python -B -m turtlebench.v8.route_probe --archive "$archive"
python -B -m turtlebench.v8.coverage --archive "$archive"
python -B -m turtlebench.v8.analyze --archive "$archive" --out deps/repeat1207
python -B -m turtlebench.v8.review "$TB_RUN_ID" --comparison deps/repeat1207/comparison.json --out deps/repeat1207.html
```
