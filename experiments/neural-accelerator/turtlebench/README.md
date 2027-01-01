# TurtleBench

[V26–33 and eleven suites](v26/README.md) · [Inspect arithmetic and abstentions](v26/index.html) · [Onboard V26 and V31](v26/port/README.md)

[V17–25 and ten suites](v17/README.md) · [Inspect word roles and goals](v17/index.html) · [Onboard V17 and V23](v17/port/README.md) · [V11–16 and nine suites](v11/README.md) · [Explore the model comparisons](v11/index.html) · [Onboard V11 and V14](v11/port/README.md) · [V10 training and eight suites](v10/README.md) · [Inspect V10 spatial reasoning](v10/index.html) · [Onboard V10](v10/port/README.md) · [V9 training and seven suites](v9/README.md) · [Swap V9 action clauses](v9/index.html) · [Onboard V9](v9/port/README.md) · [TurtleLab experiments](lab/README.md) · [Inspect matching worlds](lab/index.html) · [V8 training and five live suites](v8/README.md) · [V8 decision explorer](v8/index.html) · [V8 on a 7 MB disk](v8/port/README.md) · [V7 training and four live suites](v7/README.md) · [V7 decision explorer](v7/index.html) · [V6 training and three live suites](v6/README.md) · [Research references](v6/CITATIONS.md) · [V5 training and both Minecraft suites](v5/README.md) · [Four goals per site](contrast/README.md) · [Full Minecraft comparison](generalization/full/README.md) · [Held-out experiment](generalization/README.md) · [Validation curves](generalization/index.html) · [V4 general model](UNIFIED.md) · [Minecraft decisions](unified_review/index.html) · [Training examples](training.html) · [Run the suite](#run-all-harbor-tasks-in-minecraft)

TurtleBench fits one next-action classifier on top of the frozen TACT instruction encoder. The default V4 evaluation uses the same model for all 319 distinct Harbor tasks, including beacon construction, on CC:Tweaked turtles in disposable Minecraft Java 1.21.1 worlds. Two JSON models face the same tasks. The [comparison](UNIFIED.md) covers the frozen TACT decoder and a supervised JSON head that shares V4’s state.

## Use the general checkpoint

The [Python inference code](unified.py) loads [unified.npz](models/unified.npz). The [Lua adapter](unified_port/adapter.lua) loads the [float32 export](unified_port/adapter.f32) on a CC turtle. Each forward pass takes a 512-value instruction vector and 197 observation features and scores 20 primitive labels. There is no task ID, reference route or specialist selection in that interface.

The V4 floppy contains the exact files from the autonomous mining run. It has no automatic startup script. Its recorded goal is a mining instruction. The [onboard controller](unified_port/startup.lua) includes a mining-specific safety guard. The [full general evaluation](mc_harbor/v4_agent.py) runs inference on the host and executes the primitive decisions in Minecraft, including the beacon placements.

Keep the test launchers in disposable worlds. They place blocks and use fixed computer and disk IDs. The earlier [V3 record](REAL-MINECRAFT.md), [model comparisons](REPORT.md), [V3 replay](report/index.html) and [source catalog](research/README.md) document the preceding experiments.

## Offline audit

From the project root use Python 3.12. No model, network, Minecraft or Docker is required to audit archived scores. Use a separate working copy for reruns because regenerated results replace files in that copy.

```sh
python3 -B -m turtlebench.v8.collect v8live
python3 -B -m turtlebench.v7.collect v7live
python3 -B -m turtlebench.v6.collect v6live
python3 -B -m unittest turtlebench.test_primitive
python3 -B -m turtlebench.unified_port.audit tb-onboard-v4
python3 -B -m turtlebench.unified_port.audit tb-onboard-v4-native
python3 -B -m turtlebench.mc_harbor.v4 v4 --check
python3 -B -m turtlebench.json_harbor.collect json --check --match turtlebench/mc_harbor/results/v4/combined.json
python3 -B -m turtlebench.sft_harbor.collect sft --check
python3 -B -m turtlebench.compare --check
python3 -B turtlebench/unified_review/build.py
python3 -B -m turtlebench.mc_harbor.coverage --check
python3 -B turtlebench/harbor_onboard/audit.py
python3 -B turtlebench/report/build.py
python3 -B turtlebench/training_view.py
python3 -m turtlebench.collect --offline
python3 turtlebench/view.py
python3 turtlebench/onboard/verify.py
for name in second terse final; do
  TB_RUN="$name" python3 turtlebench/onboard/verify.py
done
```

The collector checks trial and verifier rewards, replays actions and matches each recorded observation. The onboard verifier compares Lua choices with scanner frames, independently captured turtle state changes and the resulting world. Logs, submissions and Docker verdicts are in [results/harbor](results/harbor). An individual trial often contains multiple cases or heads. Use [followup.csv](results/followup.csv) for counts. Harbor's job mean weights trials equally and can treat a missing model key in a trial as zero.

### Run a checkpoint replay

The CPU environment below also supports numerical replays. The frozen JSON replay repeats full autoregressive generation and takes longer. For token verification without sampling every step, replace `--replay` in the final command with `--tokens`.

```sh
python -B -m turtlebench.mc_harbor.v4 v4 --check --replay
python -B -m turtlebench.sft_harbor.collect sft --check --replay
python -B -m turtlebench.json_harbor.collect json --check --replay
```

## Regenerate models and tasks

Use Python 3.12, uv, Docker with Compose and Bash. Install the platform-appropriate PyTorch build. The CPU build and all commands here correspond to the recorded run. The archive includes the MIT-licensed TACT files needed by the Python evaluator. For a source checkout, populate the ignored upstream directory at the pinned revision before running. To use the original project's full upstream Git checks, start from a checkout with full upstream repositories.

```sh
if [ ! -e upstream/TACT/tact/model.py ]; then
  git clone https://github.com/Glimmer-X/TACT-tiny-function-calling-model.git upstream/TACT
  git -C upstream/TACT checkout --detach 194f93902d60180a5ff8990407bc165dcbac7a5b
fi
uv venv deps/harbor --python 3.12
uv pip install --python deps/harbor/bin/python -r turtlebench/requirements.txt
uv pip install --python deps/harbor/bin/python 'torch==2.8.0+cpu' --index-url https://download.pytorch.org/whl/cpu
source deps/harbor/bin/activate
export PYTHONPATH="$PWD" TACT_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HARBOR_DISABLE_TELEMETRY=1
python -m turtlebench.scenes
python -m turtlebench.tact_engine
TACT_THREADS=2 python -m turtlebench.decoder --shards 1
python -m turtlebench.adapter
python -m turtlebench.adapter --augment
python -m turtlebench.portable.export
python -m turtlebench.calibrate
python -m turtlebench.train_unified
python -m turtlebench.json_sft
python -m turtlebench.training_data.examples
python -m turtlebench.unified_port.export
python turtlebench/training_view.py
python -m turtlebench.build_tasks
python -m turtlebench.range_check
python -m turtlebench.followup
python -m turtlebench.final_eval
python -m turtlebench.fuel_sweep
```

To run just the evaluations, skip the training and generation commands. The tasks and all model files are included. The [optional Cobalt checks](portable/README.md) use JDK 21 and the pinned wasmcraft repository. The [training data guide](training_data/README.md) explains the V4 replay and matched language controls. Re-training changes the checkpoint hashes, so audit the published runs on an unchanged checkout.

## Run all Harbor tasks in Minecraft

Use Java 21, Docker with Compose and the Python environment above. Each run needs a new ID. The default launcher runs the fully onboard return-for-coal task and the [host-assisted Minecraft suites](mc_harbor/README.md), including [beacon construction](UNIFIED.md). It launches V4, frozen TACT JSON and tuned JSON in sequence. Each gets a fresh CC:Tweaked turtle per case. The final comparison pairs each of their 319 distinct cases with the archived V3 evaluation and writes `paired.csv`, `paired.json` and the offline `review.html` in the new frozen JSON results directory. The turn-only control is separate.

```sh
docker pull python:3.12-slim
bash test/world/fetch.sh
bash turtlebench/run.sh myrun
```

To run a single controller and its separate instruction control, choose one of the following commands. Use distinct IDs for each.

```sh
bash turtlebench/mc_harbor/unified.sh v4-repeat
bash turtlebench/json_harbor/run.sh json-repeat
bash turtlebench/sft_harbor/run.sh sft-repeat
python -m turtlebench.compare --decision v4-repeat --json json-repeat --sft sft-repeat
python turtlebench/unified_review/build.py --decision v4-repeat --json json-repeat --sft sft-repeat --out review-repeat.html
```

Every suite runs the beacon and the control at normal speed. The 318 other cases use two faster-ticking servers to measure correctness. See the [V4 report](UNIFIED.md), [action viewer](unified_review/index.html) and [onboard checks](unified_port/README.md).

For the historical V3 protocol, including the original comparison with a separate beacon specialist, use `bash turtlebench/run_v3.sh legacy`. Its [scanner benchmark](speed/README.md) measures normal-speed trials only.

## Reproduce the historical simulated Harbor results

These optional commands use the original offline environment for comparison with past training runs. They are separate from the default Minecraft evaluation.

The host agent uses local CPU inference. Harbor launches a separate verifier with the Python 3.12 slim Docker image for each task. The Docker image used here was pulled by the `python:3.12-slim` tag. Prepare the image locally if needed. Start with an empty `deps/harbor-jobs` directory and no prior job of the same name. All agent actions are restricted to the 20 labels in [world.py](world.py).

```sh
docker pull python:3.12-slim
CONCURRENCY=3 bash turtlebench/offline.sh oracle
CONCURRENCY=3 bash turtlebench/offline.sh paired
CONCURRENCY=1 bash turtlebench/offline.sh range
CONCURRENCY=2 bash turtlebench/offline.sh follow
CONCURRENCY=2 bash turtlebench/offline.sh cal
python -m turtlebench.collect
python turtlebench/view.py
```

The original 17 tasks have six worlds each. The two range tasks allow any safe turnaround. The four follow-up tasks compare V1 and V2 and remove the V2 goal in a control. The last two tasks rescore V3 and compare all variants on new fuel layouts. Trials use independent model histories. Task solutions and verifier targets are packaged for Harbor and never included in policy inputs. The custom agent can read host files, so this setup assumes trusted agent code.

For a new family, add its instructions, training fixtures and reference actions in [scenes.py](scenes.py). Add supplemental training wordings in [augment.py](augment.py) and put independently drafted evaluation wordings in [paraphrases.json](paraphrases.json). Add world semantics and real fixture support if the new task needs them. Rebuild the tasks and run the oracle before training. Adjust the explicit trial and case counts in the audit if you change the benchmark size.

## Real Minecraft

Use JDK 21, Bash and Python. The included test JARs contain the custom code only. Run `bash test/world/fetch.sh` to obtain the pinned CC, Fabric API, GameTest API and Fabric launcher. GameTest can download its game libraries on first start. The launchers reuse a populated local server cache if available. The original disposable setup used CC:Tweaked 1.123.0, Fabric Loader 0.18.0 and Minecraft Java 1.21.1.

For a fresh, fully onboard V3 replicate, run

```sh
export TB_RUN=repeat03
TB_HEAD=turtlebench/portable/calibrated.f32 \
TB_GOAL_FILE=turtlebench/onboard/terse-goal.txt \
bash turtlebench/onboard/launch.sh
python3 turtlebench/onboard/verify.py --collect
```

Choose a fresh run name each time. The [onboard guide](onboard/README.md) describes the hardware and the original V1 trial. The Java GameTest is only the world fixture and observer. The computer loads its own code and disk, encodes the goal, and chooses and executes individual commands.

For the larger host-assisted sample, start `bash turtlebench/live/launch.sh` and use another terminal with the same Python environment. Each set takes fresh readings and issues one primitive at a time. The script skips completed JSON records by design. For a fresh V3 run use a clean working copy and move the archived `turtlebench/results/live-v3` folder aside first. For V1 omit the version flag, and for V2 use `--v2`. The associated folders are `live` and `live-v2`.

```sh
python -m turtlebench.live_eval --v3
python turtlebench/live/client.py --stop
```

The [live protocol](live/README.md) describes Java snapshots and the supplements used with the original scanner. As with any server run, concurrent work, disk I/O and tick lag affect elapsed times.
