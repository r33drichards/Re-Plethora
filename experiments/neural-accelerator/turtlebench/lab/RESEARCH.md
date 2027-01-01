# What to test after V8

**First distinguish recognizing a conditional from deciding it correctly.** In [V8’s published Minecraft analysis](../v8/README.md#why-the-score-changed), only 8 of 128 Transfer requests reached the conditional path. [Forcing that route offline](../v8/results/v8live/route_probe.json) recovered both candidate jobs on 102 requests, yet selected the required job in both worlds on just 3 of 64 pairs. The intervention supplied privileged routing information and ran no turtle commands. It diagnoses a second problem even if routing improves.

The proposals below are hypotheses for fresh development data. The [experiment contract](PROTOCOL.md) defines the current search and selection rules. Published suites are regression checks. Their wording, answers and rule definitions should stay out of the generator.

## 1. Train on recombinations that have to change behavior

[Andreas’s GECA](https://aclanthology.org/2020.acl-main.676.pdf), Table 1, improved exact sequence match on SCAN’s held-out *jump* compositions from 0% to 87%. The [template builder](https://github.com/jacobandreas/geca/blob/b52b1fbcf443c4c7e8e8b26b769c34878a56a455/data/builder.py#L152-L224) extracts fragments from concatenated input and output. Label consistency matters. In [Akyürek et al.](https://arxiv.org/pdf/2010.03706), §5.3, only 40% of novel *around right* samples and 74% of novel *jump* samples in their audit of learned recombination were exactly correct.

**Test.** At fixed training updates, compare repeated demonstrations, wording changes alone, and recombinations of conditions, argument order, objects and jobs. Regenerate commands from the new job and world. Verify both intended outcomes, reject ambiguous jobs and check that crossing the two plans fails. Include pairs where irrelevant changes preserve the answer. A model that switches indiscriminately should lose those controls.

Separate lexical novelty from structural novelty as [COGS recommends](https://github.com/najoungkim/COGS/blob/165a7b669eade971fa47bf568a2e51925360fed8/README.md#L23-L26). Following [Keysers et al.](https://arxiv.org/pdf/1912.09713), §2, hold out combinations of familiar operators while balancing their individual frequencies. Reserve a separate split for genuinely absent operators. A simple combination holdout approximates one goal of their method without implementing their full divergence metric.

## 2. Compare three ways of grounding a condition

[Neural module networks](https://arxiv.org/pdf/1511.02799), §4, compose computations according to the question. [Hu et al.](https://arxiv.org/pdf/1704.05526) learn layouts. Their [training script](https://github.com/ronghanghu/n2nmn/blob/ccbca1c623f3e208e7cde8d57b00e32dfb7c3c14/exp_clevr/train_clevr_gt_layout.py#L104-L114) combines layout and answer losses. Their [assembler](https://github.com/ronghanghu/n2nmn/blob/ccbca1c623f3e208e7cde8d57b00e32dfb7c3c14/models_clevr/nmn3_assembler.py#L173-L212) checks argument counts, input types and the final result.

[Mao et al.’s NS-CL](https://arxiv.org/pdf/1904.12584), §§3.1–3.2, stages object concepts, relations, complex expressions and joint tuning. Its [executor](https://github.com/vacancy/NSCL-PyTorch-Release/blob/ef493d58a986dcb1ea16a23183a57119abeaff34/nscl/nn/reasoning_v1/quasi_symbolic.py#L153-L237) passes object membership scores between operations. The [released training code](https://github.com/vacancy/NSCL-PyTorch-Release/blob/ef493d58a986dcb1ea16a23183a57119abeaff34/README.md#L91-L97) assumes a pretrained parser, a limitation when reproducing the paper.

**Test.** Freeze routing, job candidates and motor for an isolated comparison. Then restore autonomous routing for the primary score.

| Candidate | Intervention | Evidence against it |
|---|---|---|
| Learned tags and an executor | Compose reusable object filters, regions, counts and comparisons. Supervise intermediate tags only during training. | Well-formed expressions increase while correct choices on both worlds stay flat. |
| [Relation Network](https://arxiv.org/pdf/1706.01427), §§2, 4 | Score ordered object pairs conditioned on the instruction. Test arrangements with equal material totals. | No advantage over pooled counts, or the quadratic cost exceeds the inference budget. |
| [Cross-modal attention](https://aclanthology.org/2021.emnlp-main.166.pdf), Tables 1–4 | Compare a narrow word-to-object attention layer with [separate encoders](https://github.com/google-research/language/blob/865fae65f63ef7e6b2989d4ff8b47f61750415a8/language/gscan/xattn_model/model/models.py#L126-L201). | Attention changes, yet swapping relevant readings still leaves the wrong job unchanged. |

A cheap control for the [five-word reader](reader.py) is to preserve clause boundaries. In the [synthetic grammar](language.py), “on the right if true” can refer to a region or a movement direction once punctuation disappears. A wider network sees the same five inputs. Measure these collisions and whole-expression accuracy before increasing width.

## 3. Separate execution, preconditions and stopping

[Ruis et al.](https://arxiv.org/pdf/2003.05161), Table 1, found GECA helped on new red-square targets but still scored zero exact matches on a withheld direction. Their [split generator](https://github.com/LauraRuis/groundedSCAN/blob/29d2247dff8f060f81910092a3bc01eef6874ff7/GroundedScan/dataset.py#L1473-L1505) isolates target properties, direction, context and modifiers. [Qiu et al.’s cross-modal model](https://aclanthology.org/2021.emnlp-main.166.pdf), Tables 1 and 3, reached the correct target position on 97.91% of split G while scoring zero exact action matches. Minecraft allows equivalent legal trajectories, so use the independent final-state grader.

[Option-Critic](https://arxiv.org/pdf/1609.05140), p. 2, separates initiation, policy and termination but assumes all options are available everywhere in its derivation. [Khetarpal et al.](https://arxiv.org/pdf/2006.15085), Definitions 1–2, connect action availability to intended effects. [SayCan](https://arxiv.org/pdf/2204.01691), Algorithm 1, combines language and feasibility scores. A feasible wrong job still violates a conditional instruction.

**Test.** Add distance to movement jobs and track signed progress from the opening pose. Cross distance with turns, blocked cells and fuel. Compare a distance-only controller with one also predicting whether each next command can achieve its intended effect and when the job is complete. Use auxiliary losses to preserve the primitive API. Measure failed commands, premature stops, overshoots and heading restoration with the intended job supplied in simulation, then score autonomous complete pairs. Fewer failures achieved by stopping early count as a loss.

Keep seeds, sample streams and update budgets paired. Log checkpoint and runtime bytes, opening latency and subsequent decision latency separately. Treat diagnostic improvements as evidence about a component. Require independent Minecraft confirmation for any claim about the turtle.
