# TurtleBench

[Live Minecraft results](REAL-MINECRAFT.md) · [Explore raw decisions](report/index.html) · [Run the live suite](README.md#run-all-harbor-tasks-in-minecraft)

[Read the results](REPORT.md) · [Explore the recorded actions](results/view.html) · [Inspect the public source catalog](research/README.md)

TurtleBench trains a next-action classifier on top of the frozen TACT instruction encoder. It tests the classifier in Harbor and on real CC:Tweaked turtles in disposable Minecraft Java 1.21.1 worlds. The offline HTML includes all the recorded policy runs. Use **Compare models** for the last two rounds, **Autonomous turtle** for onboard inference and **Host-assisted** for the live Python controller.

Review the [training data](training_data/README.md) or [filter examples](training.html). The [live review](report/index.html) includes Minecraft coverage. The earlier model comparison includes the original simulated benchmarks.

## Quick start with the final policy

The recommended model for this experiment is V3 with the reserve comparison enabled. Its [PyTorch weights](models/calibrated.npz) and [Lua weights](portable/calibrated.f32) have the same parameters. The deployment ZIP already names the preferred weights `adapter.f32`. The source tree preserves V1 as `portable/adapter.f32` so historical results are reproducible. Copy `portable/calibrated.f32` as `adapter.f32` when preparing your own V3 disk. See the [Lua API](portable/README.md).

The floppy ZIP has no startup script. A read-only check on a turtle with the accelerator attached is

```text
/disk/recommend.lua /disk/fuel-return.json --reserve
```

It should print `back` and a score for a saved observation. For the complete autonomous experiment use the onboard launcher below. It provides the sensors, disk, controller and test plot. The mining controller blocks unapproved actions. Use the test launchers only with disposable worlds. They place blocks and use fixed computer and disk IDs.

## Offline audit

From the project root use Python 3.12. No model, network, Minecraft or Docker is required to audit archived scores. Use a separate working copy for reruns because regenerated results replace files in that copy.

```sh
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
python -m turtlebench.build_tasks
python -m turtlebench.range_check
python -m turtlebench.followup
python -m turtlebench.final_eval
python -m turtlebench.fuel_sweep
```

To run just the evaluations, skip the training and generation commands. The tasks and all model files are included. The [optional Cobalt checks](portable/README.md) use JDK 21 and the pinned wasmcraft repository. V3 is exported by the calibration command.

## Run all Harbor tasks in Minecraft

Use Java 21, Docker with Compose and the Python environment above. Each run needs a new ID. The default launcher runs the fully onboard return-for-coal task and the [host-assisted Minecraft suites](mc_harbor/README.md), including [beacon construction](beacon/README.md). It checks each distinct task in a disposable Minecraft server with a real CC:Tweaked turtle. Repeated cases across historical splits share evidence only when the task, wording, fixture and scoring agree.

```sh
docker pull python:3.12-slim
bash test/world/fetch.sh
bash turtlebench/run.sh myrun
```

See the [Minecraft report](REAL-MINECRAFT.md), [action viewer](report/index.html), [onboard checks](harbor_onboard/README.md) and [scanner benchmark](speed/README.md). Use the normal-speed onboard trials for timing. The additional coverage servers run with shorter tick intervals.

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
