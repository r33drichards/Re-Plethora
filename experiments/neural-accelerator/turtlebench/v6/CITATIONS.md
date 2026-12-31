# Seventeen references worth trying in TurtleBench

My first experiment would pair **SWE-Trail** with **Web-Shepherd**. On development sites, replay the exact same prefix under two instructions. Branch at the first decision where their obligations change. Keep all next actions with a verified successful continuation, then train a small scorer to prefer the ones serving this request. The turtle would still send a single command each turn.

Consider a turtle that has just mined iron. “Collect the ore and wait” and “Put the ore in the chest” may both require the same dig. Once the ore is in inventory, stopping is right for just one request. A different route to the chest can still succeed. A test that compares next actions against a single trace misses that distinction.

### What happened when we tried branching?

On 1,584 development tasks, V6 completed 1,258 with its first choice. Starting from the same state and letting hindsight select the best of three first commands covered 1,279. That is only **21 extra successes out of 326 failures**. A real ranker has less information than hindsight. The result bounds this particular single-fork intervention with greedy continuations. It does not bound deeper search.

All 3,792 distinct rival commands offered by other instructions at those states were executable. In 32 requests, multiple branches led to success. That supports the Web-Shepherd idea of treating more than one action as valid. It also suggests that checking whether commands can execute will leave goal mistakes unresolved. This experiment used development data after the V6 checkpoint was frozen. No extra attempts were allowed in the scored Minecraft trials.

### Which experiment comes first?

| Observation on training or development sites | What to test | What to record |
|---|---|---|
| Two requests yield the same command at a real fork | Branch on copies of that state and verify alternate completions | Fraction of requests with a successful route among the top three actions and fraction where the top action works |
| The best candidate exists but the policy picks another | Train a progress estimator with sibling goals and hard negatives | How often both sides of the fork succeed, plus unauthorized edits |
| Search helps on some states and hurts on others | Estimate the change in final outcome from extra computation | Paired wins and losses by goal, additional calls and latency |
| A model beats its predecessor by a few cases | Compare the same sites, repeat some fresh resets, vary training seed | Changes across layouts, across runs of one model, and across trained models separately |

These are follow-up experiments. The live V6 comparison stays fixed. The citations below run backward from the three papers to work in their bibliographies. I also checked the other direction. OpenAlex, OpenCitations and DataCite returned no later works citing any of the three as of 31 December 2026 UTC. These December preprints are new enough that indexing can lag.

## Four starting points from Ruler-SI

[Li et al., Ruler-SI, Appendix A, page 13](https://arxiv.org/pdf/2612.43788v1#page=13) cites all four works below in its discussion of self-improvement, adaptive computation and variance. Its learned decision rule needs calibration runs. A full evaluation of three fixed policies does not need that gate.

1. **[SWE-Trail, Li et al., §§3–4](https://arxiv.org/html/2611.02074#S3).** Use previous attempts to find a promising place to branch. Let the model propose actions from its normal context. Run alternatives from one checkpoint and choose using execution evidence. With five prior attempts, resolution rose by 2.33 and 1.60 percentage points over independent collection on two code benchmarks, averaged over three training runs. Increasing history from five attempts to ten added 0.22 and 0.14 points at 12.9% higher recorded token cost. For the turtle, spend collection time where outcomes diverge. Keep the teacher and history outside its observation. Generating useful labels on simulated mining still requires independent checks in Minecraft.

2. **[DIAL, Li et al., §§3.2, 4, 5.3](https://arxiv.org/html/2605.06908#S3.SS2).** The association between uncertainty and the benefit of rollouts can reverse across environments and backbones. Run greedy and search continuations from matched training states. Learn when search changes a failure to a success and when it causes a regression. A low-confidence turn could warrant planning. No extra planning can reveal hidden chest contents without a new observation. DIAL studied language agents and expensive rollouts. A small gate must earn its own cost on this controller.

3. **[ProPlay, Ma et al., §3 and Table 2](https://arxiv.org/pdf/2606.12780v1).** The agent records reliability for transitions between procedures, then tests predicted consequences during real interaction. In ScienceWorld, removing reliability changed the two reported metrics from 37.4 and 70.2 to 35.6 and 70.1. The small difference on one metric is a reason to test before adding memory. For the turtle, track whether an expected change in cargo or fuel actually happened and invalidate stale predictions. Keep fuel arithmetic exact. Procedure abstractions are weakest at precise quantities.

4. **[Agarwal et al., Deep Reinforcement Learning at the Edge of the Statistical Precipice, §4](https://arxiv.org/abs/2108.13264).** The paper advocates interval estimates and performance profiles when training runs are scarce. Plot the fraction of sites where at least one, two, three or all four goals succeed. Report how the results change across training seeds. An interval from resampling sites for a single fixed checkpoint cannot recover training variability. The interquartile mean proposed for continuous scores can hide a floor of zero on binary tasks.

[DataCite’s Ruler-SI record](https://api.datacite.org/dois/10.48550/arxiv.2612.43788) listed zero citing works on 31 December 2026 UTC. [OpenAlex](https://api.openalex.org/works?filter=cites:W7255071198) also returned zero matches.

## What the variance paper changes for TurtleBench

[Li, *Variance Reduction in LLM Evaluation via Unbiased Adaptive Allocation*, §§3–4](https://arxiv.org/html/2612.43785v1#S3) estimates one model’s expected accuracy by repeating stochastic trials on a fixed set of questions. Its independence assumption and repeat budget matter. A greedy turtle that always sees the same inputs may repeat exactly the same mistake. The first question is how often the Minecraft outcome actually changes on a fresh reset.

**Keep the full paired comparison.** Report gains and losses on identical tasks and how often a policy solves all four requests at one site. Resampling sites describes sensitivity to the layouts in the benchmark. It cannot tell us how much a different training seed or a fresh server run would change those scores.

### Two more references that matter for goal understanding

**[IFBench, Pyatkin et al., §§2 and 4.1–4.2](https://arxiv.org/html/2507.02833v3#S4.SS1)** appears in [the paper’s benchmark selection](https://arxiv.org/html/2612.43785v1#S5.SS1.SSS1.p2.1). It separates 58 new test constraints from 29 new training constraints and studies how combinations of training constraints transfer. The important borrowing is to reserve whole types of rule. Train on “collect everything” and “leave the youngest crop”, then test a new conditional rule such as “collect only if at least two ripe crops would remain”. Report unseen rules separately from familiar rules in new language. The study concerns output constraints in text. Its numerical gains do not predict turtle performance.

**[ProEval, Huang et al., §§2–3](https://arxiv.org/abs/2604.23099)** appears in [the allocation paper’s bibliography](https://arxiv.org/html/2612.43785v1#bib.bib16). It separates finding failures from estimating overall performance. Use a development failure to generate nearby worlds that vary one factor, such as distance to the fuel chest. Check whether increasing fuel by one unit changes the right choice. Score that targeted set separately so oversampled problems do not distort an overall success rate. ProEval’s surrogate uses historical performance across models. Three highly related controllers supply limited diversity for that approach.

### Five references on measuring a change

1. [Kotawala, *Resolution Diagnostics for Paired LLM Evaluation*, §§3–4](https://arxiv.org/html/2605.30315#S3) ([cited in §1](https://arxiv.org/html/2612.43785v1#S1.p1.1)). Decide which gap would justify a model change before sizing the next test. Count where models disagree and account for multiple comparisons. Four instructions sharing one layout can fail together. Use site-level paired differences for planning, since a calculation that treats all 120 sealed tasks as independent overstates the independent sample size.

2. [Ayyad et al., *Trajectory-Aware Benchmark Subset Selection*, §4](https://arxiv.org/html/2609.24928#S4) ([cited in §2.1](https://arxiv.org/html/2612.43785v1#S2.SS1.p1.1)). Build a quick development check from diverse action traces. Strip task identifiers and verifier outcomes from the trajectory features, then retain whole sites including all conflicting goals. The paper studies software repair. Compare this selection rule with a simple random sample of development sites before relying on its coverage.

3. [Cai and Rafi, *On the Performance of the Neyman Allocation with Small Pilots*, §§4.2 and 6.2](https://arxiv.org/html/2206.04643#S4.SS2) ([cited in §2.1](https://arxiv.org/html/2612.43785v1#S2.SS1.p2.1)). Variance estimates from a small pilot can make adaptive allocation worse than balanced sampling. A pair of identical outcomes is weak evidence of stability. Start with equal repeats and shrink any proposed reallocation toward equal coverage. Their two-arm result motivates this caution but gives no optimal budget for Minecraft.

4. [Shen et al., *Speculative Evaluation of Stochastic LLMs*, §3.1](https://arxiv.org/html/2609.28560#S3.SS1) ([cited and compared in §5.1.2](https://arxiv.org/html/2612.43785v1#S5.SS1.SSS2.p1.1)). If repeat variation is measurable, pool information across similar tasks to estimate which ones need more samples. Fix pilot and continuation weights in advance. For the turtle comparison, estimate the variability of the **paired difference**. A task that varies the same way for both policies may contribute little uncertainty to the gap.

5. [Zhou et al., *Celeus*, §§2–4](https://arxiv.org/html/2606.20820#S2) ([cited in §2.1](https://arxiv.org/html/2612.43785v1#S2.SS1.p1.1)). Anytime-valid intervals are useful if a future evaluation may stop early once precision is sufficient. Their population guarantee assumes a fixed model and independent inputs. A curated set of 30 sites with four related goals each needs a sampling design at the site level. Repeatedly checking a conventional bootstrap interval would not establish that guarantee.

**Next experiment.** On development sites, freeze two policies, pair them on the same fresh layouts and repeat entire sites under independent resets. Record starting sensor differences alongside wins and losses. If the paired outcomes are stable, spend the remaining budget on new layouts. If outcomes vary, compare uniform and adaptive repeats at equal cost against an independent high-repeat estimate. Keep the sealed set out of that decision.

[OpenAlex’s forward-citation index](https://api.openalex.org/works?filter=cites:W7255063918) returned zero citing works on 31 December 2026. The preprint was only days old and indexing can lag. Each of the five links above traces a citation from Li’s paper to the original source.

## What SWE-Xplorer’s citations suggest for TurtleBench

**First test whether the turtle can rank two legal actions that serve opposite goals.** If it ranks the same action first on both requests, a longer search could simply carry it farther down the wrong path.

[SWE-Xplorer §4.3](https://arxiv.org/html/2612.44936v1#S4.SS3.p3) reports **54.6% to 61.4%** on SWE-bench Verified with GPT-5-mini as search increases from three to five iterations. The [single-trajectory baseline was 53.2%](https://arxiv.org/html/2612.44936v1#S4.SS2.p1). The authors report roughly [5× the cost and 7.6× the runtime](https://arxiv.org/html/2612.44936v1#A2.p1). Even at the largest budget, [5.6 percentage points](https://arxiv.org/html/2612.44936v1#S4.SS6.p1) separated finding a correct candidate from selecting one. These figures describe coding tasks. They give no expected lift for Minecraft.

### Use execution to screen training examples

**[SWE-smith, Yang et al., §§2–4](https://arxiv.org/abs/2504.21798)** is [cited in the experiments](https://arxiv.org/html/2612.44936v1#bib.bib21). The authors keep generated code changes that break existing passing tests. The comparable test here is to change one instruction or block, require the intended solution to pass, then check which previously successful plans fail. Keep truly incompatible requests as hard alternatives. If a previous solution still works, label the overlap or discard the pair. Keep test scripts, answer keys and repair hints out of the model input.

### Five references on search and verification

1. **[Web-Shepherd, Chae et al., §4.2](https://arxiv.org/html/2505.15277v1#S4.SS2).** [SWE-Xplorer Appendix C.3](https://arxiv.org/html/2612.44936v1#A3.SS3.p1) cites this work when discussing alternative scoring methods. Web-Shepherd labels progress against subgoals and filters out false negatives where a different action is also valid. On newly generated training scenes, compare a valid mining move with an equally legal move that serves a different request. Reward observable progress such as collecting the requested cargo or leaving the protected block intact. Keep equivalent routes as positives. A small classifier could learn these labels without generating a checklist at runtime.

2. **[WebOperator, Dihan et al., §§3.2–3.3](https://arxiv.org/html/2512.12692v1#S3.SS2).** [Appendix C.2](https://arxiv.org/html/2612.44936v1#A3.SS2.p1) explicitly credits WebOperator for three action-generation techniques. A separate, useful insight is the distinction between reversible and destructive interactions. Branch on copies of the observed pose, heading and fuel. Stop a hypothetical branch at a dig, placement, transfer or unknown cell when the consequence cannot be predicted. A turn back cannot restore a mined block or fuel. Browser-specific recovery rules do not transfer.

3. **[DARS, Aggarwal et al.](https://aclanthology.org/2025.acl-long.973/) and [SWE-Replay, Ding & Zhang, §§2.1–2.3](https://arxiv.org/html/2601.22129v1#S2.SS1).** [Section 2](https://arxiv.org/html/2612.44936v1#S2) cites both. DARS revisits consequential decisions using execution feedback. SWE-Replay restores earlier states and branches from selected archive steps. In development worlds, branch at the first wrong turn or premature stop and compare the top two actions after a fresh reset. Verify that the pre-action observations match. Random drops can invalidate a replay. A second attempt measures candidate coverage and cannot count as first-attempt success.

4. **[Tree Search for Language Model Agents, Koh et al., §§3.2–3.3](https://arxiv.org/html/2407.01476v1#S3.SS2).** Cited in the [introduction](https://arxiv.org/html/2612.44936v1#S1.p2) and [Appendix C.3](https://arxiv.org/html/2612.44936v1#A3.SS3.p1). The paper separates candidate generation from estimating future reward using visible observations and history. Only try depth-two search after a goal-conditioned progress score distinguishes competing actions on development scenes. Compare greedy selection and search with the same live command budget, recording candidate coverage, actual successes, failed calls and added latency. A high next-action probability alone does not establish progress.

**Scope.** These are proposals for a separate development experiment. Keep both holdouts and their action histories out of training and selection. The current three-model comparison stays unchanged.

**Forward citations.** On 31 December 2026 UTC the [DataCite record](https://api.datacite.org/dois/10.48550/arXiv.2612.44936) listed zero citing works and zero references despite the preprint’s bibliography. [OpenAlex](https://api.openalex.org/works?filter=cites:W7255051926) also returned zero matches. Semantic Scholar rate-limited the lookup. No forward citation was independently verified. The five references above were checked against the paper’s own in-text links and their original sources.
