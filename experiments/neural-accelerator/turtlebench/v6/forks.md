# Could a different first choice help?

Frozen V6 solved **1,258/1,584 (79.4%)** requests greedily. At least one of its three highest-scoring first commands led to success on **1,279/1,584 (80.7%)**. The extra 21 cases measure **oracle coverage**. Choosing those branches would require a way to predict which will succeed.

Rank two added 17 successes and rank three added 4. In 21 of those 21 cases, a successful candidate matched the teacher’s first move. The teacher’s move alone could not guarantee success. V6 made that move on 149 requests it later failed.

| First choice at the fork | Requests |
| --- | ---: |
| Top choice matches teacher | 1,405 |
| Matches teacher and finishes correctly | 1,256 |
| Different top choice and finishes correctly | 2 |
| Stops prematurely | 44 |
| Premature stop recovered by rank two or three | 5 |
| Any successful nonteacher first choice among three | 34 |
| Multiple successful first choices among three | 32 |

For each request we also tried the distinct first commands from other demonstrations at that site. Across requests, 3,792/3,792 rival commands could execute, including 462/462 slot selections. V6 ranked a rival first 143 times and succeeded on just 2 of those requests. [Full counts by rank](forks.json) include failed actions and successful alternatives.

**Later forks.** The V5 generator requires distinct initial choices. A second diagnostic looked for the first divergence after at least one shared command. Among 976 eligible requests, greedy continuation succeeded on 752 and the three-candidate oracle covered 764. These requests overlap the main comparison. Their shared actions were supplied by the demonstrations.

## Method and limits

This diagnostic used V5 validation only. At all 278 sites, the demonstrations first diverged in the starting state. Each of the 4,752 primary continuations took one unfiltered candidate in an independent copy of that state and followed V6 greedily. The model saw the request and current sensors. A failed command, repeated input bits or exhausting 64 decisions including the prefix ended the attempt. Success required stopping at the exact teacher endpoint including fuel, with no extra edits. The greedy totals and failure counts match the frozen development evaluation.

This is a deterministic simulator experiment on development data used in model selection. Prefixes can bypass earlier mistakes. Outcomes cannot establish held-out performance or Minecraft success. The design draws on [SWE-Trail](https://arxiv.org/html/2611.02074#S3) for branching and [Web-Shepherd](https://arxiv.org/html/2505.15277v1#S4.SS2) for identifying valid alternative actions.

From the neural-accelerator directory with the V6 training cache and frozen checkpoint, reproduce with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1 deps/harbor/bin/python -B -m turtlebench.v6.forks --check`.
