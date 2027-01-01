# Frozen TACT with a JSON tool interface

This Harbor benchmark runs the frozen TACT encoder and decoder on the host. It supplies a [tool schema and one-action request](../primitive.py), then greedily generates from the full token vocabulary. The [decoder](../json_policy.py) uses the model's own weights and a per-generation attention cache. It has no trained turtle action head.

Each task starts a fresh CC:Tweaked turtle in a disposable Minecraft Java 1.21.1 GameTest. The 319 cases are the same 318 distinct legacy fixtures and held-out construction goal as V4. The extra turn-only instruction starts with the same inventory and terrain as construction. It is reported separately. Both evaluations use the same hardware, observable state, decision limits and final-state checks.

## Recorded outcomes

The [recorded run](results/json/combined.json) passed **0 of 319 tasks**. Each turtle supplied a real initial observation. The parser rejected every first response, so the harness dispatched zero physical commands. The [session table](results/json/sessions.csv) identifies each starting world and server ledger.

| First response | Cases |
| --- | ---: |
| Invalid JSON when generation hit 96 tokens without an end marker | 231 |
| Invalid JSON despite an end marker | 21 |
| Valid JSON containing three to eight array entries | 67 |

The harness truncated 34 input requests to 256 tokens. All 34 also hit the output cap. The other 285 inputs fit in full. This result is specific to the recorded prompt, limits and one-call protocol.

For [construction](results/json/build-json/submission.json), the model generated five `select` calls, alternating slots 1 and 2. The [separate control](results/json/control-json/submission.json) generated `digDown` and four `select` calls. Both responses violated the one-call rule.

### Scheduling note

The recorded run shared CPU time with other experiments. After 28 completed cases in `json-1` and 30 in `json-2`, the two accelerated Minecraft Java processes were moved from Linux nice 0 to +8. This gave the inference workers more CPU time between observations. The workers themselves and the normal-speed server kept their original priorities. The launcher leaves host scheduling at its default. Use the recorded times for diagnostics only.

## What reaches the turtle

The request includes the instruction, position, heading, fuel, selected slot, previous action, inventory, floor, nearby blocks, loose items and fuel chest offset where present. The host takes the first 256 encoded request tokens. The tool schema has its own encoder input. Each decision is generated independently, with a maximum of 96 output tokens. An end-of-sequence token stops generation and is recorded separately.

The parser accepts exactly one object inside a JSON array, with a declared tool name and an argument object. The only parameterized tool is `select`, with integer slot 1 or 2. The transport maps `refuel` to one unit. Invalid or multiple calls are recorded and rejected before dispatch. The host executes each valid primitive exactly once. There are no retries, substitutions or corrections.

The final records distinguish a rejected output, a failed CC call, repeated identical input, exhaustion of the decision budget and a valid stop. A stop can still fail the world check. The [Docker verifier](verify.py) reconstructs every request from the submitted observations and a read-only Java ledger, parses the raw output again and checks the actual command receipts. It passes the executed prefix and valid stop, if any, to the [same Minecraft grader](../mc_harbor/grade.py) used for V4.

## Reproduce

Follow the [project setup](../README.md#regenerate-models-and-tasks) with the pinned upstream TACT files, CPU PyTorch and Harbor. Prepare the [Minecraft dependencies](../../test/world/fetch.sh) and local Docker image `python:3.12-slim`. Use a new run ID from the repository root.

```sh
bash turtlebench/json_harbor/run.sh trial
```

The normal-speed server hosts construction and the separate control. Two accelerated servers split the remaining 318 cases. Their 5 ms tick floor and 200-tick target measure coverage only. Server load also affects inference time. The harness uses one PyTorch thread in each worker. Jobs and worlds stay under `deps/mc-harbor-trial*`. Archive directories are `results/trial`, `results/trial-1` and `results/trial-2`. The launch script refuses to overwrite prior archives.

Each archive retains its GameTest report and server log, original Java session ledgers, source hashes, schema and schema token IDs, generated token IDs, raw responses, parsed calls, observations, verifier output and Harbor rewards. Use the archive name and session ID together. The normal archive also contains the combined results and a CSV of all sessions.

For an offline audit, substitute your JSON run ID and V4 combined file where appropriate.

```sh
python -B -m turtlebench.json_harbor.collect trial --check
python -B -m turtlebench.json_harbor.collect trial --check --tokens \
  --match turtlebench/mc_harbor/results/v4/combined.json
```

The basic check uses Python's standard library. The optional token check uses the training environment to reconstruct all encoded requests and decode each response. Add `--replay` to regenerate all responses from the frozen model. This can take as long as the original inference. The optional match check verifies identity, family, instructions, starting fixtures and group membership across both models and reports how many initial readings were identical.
