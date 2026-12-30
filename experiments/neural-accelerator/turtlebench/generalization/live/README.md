# Matched Minecraft check

Each [case](job.json) starts a new advanced CC:Tweaked turtle for each checkpoint in an isolated Minecraft Java 1.21.1 GameTest. The server clears the plot between episodes. The host rotates checkpoint order across cases, reads each checkpoint from its recorded path, then supplies only the goal and the latest observation to V4. The check uses the same [Lua turtle](../../live/startup.lua), [single-action loop](../../mc_harbor/agent.py), [server observer](../../live/LiveBench.java) and [independent world verifier](../../mc_harbor/grade.py) as the earlier V4 evaluation. Every action is chosen by the running model. Reference plans and targets stay out of the agent instruction.

Harbor runs one task with a separate score per checkpoint. Docker mounts the server ledger read-only. A command must have a corresponding CC receipt. Successful episodes must explicitly stop and satisfy all expected world, inventory, pose, chest and edit constraints. The host checks that every case started with the same readings across checkpoints. The server targets 5 ms ticks for coverage. Shared CPU and faster ticks rule out real-time speed comparisons.

## Inspect the run

* [Matched counts, passes per family and pairwise wins and losses](results/pilot/summary.json)
* [Per-case pass matrix](results/pilot/paired.csv) with one column per checkpoint. A 1 indicates a pass, a 0 a failure. Two goals share each physical layout, so the 24 rows cover 12 layouts.
* [One row per Minecraft turtle session](results/pilot/sessions.csv)
* [Raw goals, observations, features, logits and actions](results/pilot/generalization/submission.json)
* [Server snapshots and CC receipts by session number](results/pilot/ledger/)
* [Docker verdicts](results/pilot/generalization/outcomes.json) and [Harbor trial](results/pilot/generalization/trial.json)
* [SHA-256 digests for code and model files](results/pilot/generalization/model.json) and [server and verifier checksums](results/pilot/sha256.json)

## Supplementary run

After reviewing the pilot, we added a [separate job](supplement.json) covering the two missing held-out phrasings in each family. Site 1 uses wording 1 and site 6 uses wording 3, both zero-indexed. This post hoc selection uses the same checkpoints on a second disposable server. Its 12 cases share six physical layouts. The other 24 cases remain the primary result. Together these runs cover each test phrasing once per family, with a different site for each phrasing. They do not measure every phrasing on every layout.

* [Supplementary paired outcomes](results/supplement/paired.csv), [sessions](results/supplement/sessions.csv) and [summary](results/supplement/summary.json)
* [Decision traces](results/supplement/generalization/submission.json), [server ledgers](results/supplement/ledger/) and [verifier outcomes](results/supplement/generalization/outcomes.json)

Server session numbers restart in each world. Use the run name and session number together to locate a trace.

## Distinguish failure patterns

The optional diagnostic checks whether the full action sequence matched the requested plan, the plan for the other instruction on that layout, or neither. It also compares the two goals' initial readings. Only the world verifier assigns pass or fail. In the pilot, 13 of 16 failures exactly followed the other goal's plan, including all five original V4 failures.

```sh
python3 -B -m turtlebench.generalization.live.diagnose pilot
python3 -B -m turtlebench.generalization.live.diagnose supplement
```

## Run integrity

The pilot wrapper reported a shell parsing error after the archive and numerical replay were complete. The launch script was being edited to support the second run while the pilot was finishing. The checked-in script passed a shell syntax check. Separate audits and logit replays reproduced all 900 pilot decisions and 437 follow-up decisions. Both GameTest servers shut down cleanly and the supplement wrapper exited successfully.

## Reproduce

Run from the experimental project's root. The standard library audit checks the archived task, checkpoints, sources, Java observer, start frames, decision traces, terminal states, Docker scores and session counts. It requires no services.

```sh
python3 -B -m turtlebench.generalization.live.collect pilot
python3 -B -m turtlebench.generalization.live.supplement --check
python3 -B -m turtlebench.generalization.live.collect supplement
```

To recompute all action choices and logits with PyTorch, use the [CPU environment](../../README.md#regenerate-models-and-tasks).

```sh
TACT_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  deps/harbor/bin/python -B -m turtlebench.generalization.live.collect pilot --replay
TACT_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  deps/harbor/bin/python -B -m turtlebench.generalization.live.collect supplement --replay
```

For a fresh trial, prepare the [live Minecraft prerequisites](../../README.md#run-all-harbor-tasks-in-minecraft) and choose a new ID. The script builds a disposable world and Docker task, runs Harbor, stops the world, archives evidence, and checks the run against the models. Generated worlds, libraries and Docker task directories stay under `deps/`.

```sh
bash turtlebench/generalization/live/run.sh repeat01
python3 -B -m turtlebench.generalization.live.supplement
bash turtlebench/generalization/live/run.sh extra01 --supplement
```
