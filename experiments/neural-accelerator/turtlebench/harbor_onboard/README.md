# Harbor on a real, autonomous CC turtle

[Job result](results/tb-onboard-fuel/result.json) · [Verifier checks](results/tb-onboard-fuel/return-for-coal__Ggp7bWg/verifier/checks.json) · [Original submission](results/tb-onboard-fuel/return-for-coal__Ggp7bWg/agent/run.json) · [Performance comparison](../speed/README.md)

The [Harbor agent](agent.py) boots a fresh Fabric GameTest and waits for the turtle. The Lua controller loads TACT and V3 from its disk, uses the in-game neural accelerator, reads the sensors and chooses each action. The host never picks a move. The Java observer samples the world separately. The policy stops after 46 successful calls. The reward was 1.0 and the time from Lua startup to stop was 24.065 seconds. The whole job took about 131 seconds including setup and shutdown.

The trusted host uploads the logs, observer records and game result to Harbor's Docker verifier. This is a regression check for one frozen controller on a fixed task. The verifier checks actual server transitions, fuel, cargo, chest contents, action results and the GameTest verdict. It compares digests of the prompt, disk, sensor data, model predictions and world to the stock run. Changed weights or another valid route can fail this exact comparison. For grading a policy against task goals, use the [Minecraft task suite](../mc_harbor/README.md).

## Repeat

From the project root, use Java 21, Python 3.12, uv and Docker with Compose. Use a fresh name each time. The launcher uses a disposable Minecraft 1.21.1 world. The first start may download game libraries.

```sh
uv venv deps/harbor --python 3.12
uv pip install --python deps/harbor/bin/python -r turtlebench/requirements.txt
bash test/world/fetch.sh
docker pull python:3.12-slim
bash turtlebench/harbor_onboard/run.sh tb-onboard-replication
```

Inspect `deps/harbor-jobs/tb-onboard-replication/` for the verdict and the agent's run ID. The game saves its raw records under `deps/tb-speed/<run ID>/`. A second copy of the audited data goes in `turtlebench/speed/results/<run ID>/`.

To repeat the archived grade with Python alone, run `python3 turtlebench/harbor_onboard/audit.py`. It regenerates the stock digests, verifies the reward and rejects six altered submissions, including a missing sensor frame, missing observer data and a false refuel amount.
