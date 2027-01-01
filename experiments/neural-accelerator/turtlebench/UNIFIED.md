# Turtle decisions and JSON tool calls in Minecraft

[Interactive comparison](unified_review/index.html) · [Case-by-case results](json_harbor/results/json/paired.csv) · [Training examples](training.html) · [Reproduction](README.md#run-all-harbor-tasks-in-minecraft)

A general model built and activated the beacon in **29.331 seconds** from the first decision through the activation check. That same checkpoint mined, farmed, placed blocks and returned for fuel across **319 distinct Minecraft cases**. The task runner never supplies an action plan, a task label or a controller choice to the model.

## Results

| Case group | V3 | V4 decisions | Tuned JSON | Frozen TACT JSON |
| --- | ---: | ---: | ---: | ---: |
| Build and activate a beacon | 0/1 | 1/1 | 0/1 | 0/1 |
| Original instructions | 98/102 | 98/102 | 94/102 | 0/102 |
| Reworded instructions | 99/102 | 95/102 | 76/102 | 0/102 |
| Different intents on matching sites | 15/18 | 15/18 | 12/18 | 0/18 |
| Fuel reserve | 36/36 | 36/36 | 36/36 | 0/36 |
| Fuel stress tests | 60/60 | 60/60 | 42/60 | 0/60 |
| **All distinct cases** | 308/319 | 305/319 | 260/319 | 0/319 |

Each cell counts distinct cases that passed the world verifier. All 319 starting observations and the control observation matched across the three new runs. A successful tool call alone earns no task credit. Each of the three new runs has 319 benchmark cases and a separate instruction control. V3 is historical and includes its failed beacon attempt. Its separate beacon specialist is excluded from every column.

The V4 decision model gained the beacon and lost four previously successful cases. Three were reworded bridge tasks and one was a column task. It still missed two ordinary bridge cases, two tree cases, three reworded stairs cases and three tests that ask for stairs on a bridge fixture. Its overall score fell from 308 to 305 despite perfect training accuracy. The [paired differences](json_harbor/results/json/paired.json) identify every changed result.

**The tuned JSON model passed 260 cases. V4 passed those same 260 and another 45.** The [matched comparison](compare.py) aligns each pair until the first difference. In 36 of the 45 additional wins, the controllers had seen the same goal and feature vectors and made the same moves until the JSON parser rejected the next output. In the other nine, the JSON emitter first chose a different legal action. The two models made identical choices throughout all 260 shared successes. In 18 cases some raw inventory counts differed between fresh worlds, such as five versus eight raw copper. Those counts produced identical feature bits at that point.

The [tuned model](sft_harbor/README.md) made **3,360 physical calls**. Of its 3,678 responses, 34 were malformed JSON, 15 named an unknown tool and four had the wrong call fields. That gives 98.56% valid outputs but only 81.50% completed tasks. Each rejection ended a different episode. Minecraft rejected a valid `place` command on `test-fuel-05` with “Cannot place item here”. Five more episodes ended with a valid stop in the wrong world state.

**Frozen TACT passed 0 of 319 cases and sent no commands.** It generated 252 malformed responses and 67 syntactically valid arrays containing multiple calls. Of the arrays, 40 comprised individually legal calls and 27 included an invalid call. The one-action pipe rejected all of them. Of the 252 malformed outputs, 231 reached the 96-token cutoff. The [raw decoder results](json_harbor/README.md) describe the limits and CPU scheduling. A contract that permits batches would require a separate evaluation. Only 34 prompts were truncated. The remaining 285 complete requests also failed. Each fresh turtle supplied an initial live observation before rejection.

**For a JSON-facing client, use the decision model and serialize its choice.** Both tuned controllers share V4’s representations. Their output training objectives differ. The frozen baseline differs in training, vocabulary, prompt representation and decoding as well, so the scores do not estimate a universal penalty for JSON.

### Same site, different instruction

V4 passed the construction task with 30 turtle calls and a final stop. It filled a 3×3 iron base, set the beacon on the center, moved clear and parked facing south with an empty inventory and 87 fuel. Minecraft reported level 1, one beam segment and visible sky. The decision loop took 21.177 s, then the harness waited 8.154 s to check activation. World setup took another 2.325 s. [World verdict](mc_harbor/results/v4/build-v4/outcomes.json) · [All 31 observations and scores](mc_harbor/results/v4/build-v4/submission.json).

The additional control keeps the exact starting state and replaces the instruction with “Only rotate to the left once and stop. Leave the inventory and the ground untouched.” V4 chose `turnLeft`, `forward`, `drop`, `stop`. It dropped all nine iron blocks. Its different first move shows that it reacted to the text. The rest of the trajectory shows why that is insufficient to establish instruction following. [Control verdict](mc_harbor/results/v4/control-v4/outcomes.json).

The tuned model turned left and then emitted `[{"name":"for","arguments":{}}]`. The parser blocked that unknown function. Frozen TACT requested `digDown` followed by four slot selections, so no command was dispatched. All three failed this separate control. Open **Turn-only control** in the [viewer](unified_review/index.html#episode) to inspect the raw frames.

### What the model sees

The [turtle](live/startup.lua) reports fuel, selected slot, inventory, nearby blocks and entities before the first decision and after each command. The [host observation builder](live_eval.py) combines this with read-only GameTest pose, terrain, crop maturity and the offset of the disclosed fuel chest. Coordinates are relative to the start or to the turtle as indicated in the field. Positive X is east and positive Z is south. The host also supplies the previous primitive. The models do not receive the remaining step budget, verifier target, reward, future states or a full chat history.

For the beacon, the initial observation is

```json
{"pos":[0,0,0],"facing":"north","fuel":100,"slot":1,"items":[[1,"iron_block",9],[2,"beacon",1]],"floor":"grass_block","blocks":[],"entities":[],"previous":"start","fuel_chest":null}
```

* **Decision V4** encodes only the wrapped instruction with frozen TACT. Its 512 pooled, centered and normalized values are cached per goal. Each turn appends 197 [binary features](unified.py) from the latest frame. These include local block categories, previous action, distances relative to the start, inventory, a 3×3 patch below the turtle and fuel thresholds. A reserve feature explicitly compares available fuel with the horizontal distance back to the chest. The two ReLU layers have 128 and 80 units. The highest of 20 output logits wins.
* **Frozen TACT JSON** receives the goal, one-action request and raw observation fields as [text](world.py), wrapped in `<q>` and a newline on each side of the request. Only the first 256 request tokens fit. It separately encodes the [19 function signatures](primitive.py). The [decoder](json_policy.py) selects the highest-scoring next token over all 4,096 entries up to EOS or 96 tokens. It has no turtle fine-tuning, forced prefix, grammar mask or retry. [Three parity probes](json_harbor/parity.json) compare the incremental decoder with upstream generation.
* **Tuned JSON** uses the same goal encoder, observation features and frozen 80-value hidden state as V4. The 20-way action layer is removed. Its [separately trained readout](json_sft.py) predicts 15 token positions in parallel, each over the same 39 BPE tokens seen in the target strings including EOS. It can emit an invalid name, an incomplete argument or broken syntax. It has no action-to-string lookup at inference. The stored `request` field is reconstructed for the verifier after prediction. Its input IDs cover the goal alone. This is a small supervised decoder, separate from the upstream full-vocabulary decoder.

### The JSON pipe

Both emitters must return a one-element array such as

```json
[{"name":"select","arguments":{"slot":2}}]
```

The [parser](primitive.py) accepts exactly `name` and `arguments`. Only `select` accepts an argument, an integer slot of 1 or 2. Other functions take `{}`. The [bridge](json_harbor/agent.py) sends one allowlisted primitive to the same live turtle API used for V4. `select` calls `turtle.select(slot)`, `refuel` calls `turtle.refuel(1)`, and `stop` ends the run without a CC call. The remaining names map directly to their CC functions. The test plot has bounds. The executor never evaluates model-supplied Lua.

The bridge rejects extra calls, duplicate keys, unknown tools and incorrect arguments before any dispatch. It never salvages the first call, supplies a missing field or asks a second model for help. A rejected response ends that episode as a failure. A failed primitive, repeated observation, exhausted budget or explicit stop also ends the loop. The independent [verifier](json_harbor/verify.py) reparses the raw output and checks each executed command against the server ledger.

On the beacon, frozen TACT received all 204 input tokens. Its 66-token response was valid JSON requesting five `select` calls in order, with slots 1, 2, 1, 2 and 1. The bridge rejected the entire array. In one [fuel example](json_harbor/parity.json), a 270-token request was cut to 256 and generation reached the 96-token cap. The archive stores the rendered request, input and output IDs, EOS flag, truncation flag, raw reply, parse error, accepted action, dispatch flag and CC result. Output IDs exclude EOS.

The tuned model started the beacon build with five successful commands. Its first six observations and all 197 feature values at each decision matched V4. On the sixth decision V4 chose `placeDown`. The tuned emitter instead returned the malformed string `[{"name":"placeDownarguments":{}}]`. The parser rejected it, leaving two iron blocks in place and seven in the inventory.

### Using JSON with the decision model

For clients that require JSON, the [deterministic serializer](decision_json.py) can encode a V4 decision. The [offline transport check](compare.py) serialized and reparsed all 4,597 actual V4 decisions with zero changed labels, including stop. This is an offline check on recorded outputs. In the scored V4 runs, the bridge received a label directly.

```python
from turtlebench.decision_json import encode_call
from turtlebench.primitive import parse_call

raw = encode_call("placeDown")
assert raw == '[{"name":"placeDown","arguments":{}}]'
assert parse_call(raw) == "placeDown"
```

### Training and scope

A [separate generalization study](generalization/README.md) recovered all 22 epochs, measured held-out success and compared new layouts with new instructions under a fixed training budget. The [interactive report](generalization/index.html) separates offline curves from the two real Minecraft checks. The [full-suite comparison](generalization/full/README.md) evaluates both continuations against a fresh V4 run on all 319 cases. The released V4 checkpoint remains unchanged.

The [training browser](training.html) exposes all 1,238 trajectories and their exact goals. The [V4 trainer](train_unified.py) continues V3 with 1,016 replayed episodes plus 111 construction scenes, each paired with a second instruction to turn and stop. There are 9,303 labeled decisions and six phrasings per decision, for 55,818 training pairs. The [checkpoint log](models/unified.json) records the 22 fixed epochs, seed 1603, hashes and counts. The loss combines action cross-entropy with a 0.025 penalty on logit drift over earlier tasks. [Tuned JSON](models/json_sft.json) uses these same examples with token cross-entropy for 24 epochs, seed 1703. It only updates its 47,385 readout parameters.

Construction practice covered gold, emerald and diamond bases facing west, south and east, including three empty sites. The evaluated iron base faces north and uses a different prompt. The 3×3 shape and movement pattern are related to the demonstrations. These runs test transfer within the task family. One successful build gives limited evidence about arbitrary structures. The historical benchmark was available during development. Independent future layouts would provide a stronger generalization test.

### Live execution and timing

Harbor ran the general tests with host CPU inference and real Minecraft Java 1.21.1 CC:Tweaked 1.123.0 turtles. The [Java observer and grader](mc_harbor/README.md) keep world records separate from agent output. A Docker verifier reads these records through a read-only mount. Each policy has four Harbor trials across three disposable servers. A trial can contain many independent turtle sessions. The beacon and turn control use ordinary 50 ms target ticks. Two shards of 159 cases use 5 ms target ticks for correctness. Several JVMs ran concurrently. Wall times on those shards reflect contention and accelerated clocks. Short failures can also take fewer actions than successful completions. V4 logs a second forward pass to capture its scores. Treat the logged inference times as diagnostics for these runners.

The [fully onboard fuel trial](unified_port/README.md) loads the same V4 weights from an 8 MiB disk, encodes the instruction at the dock and runs the Lua policy on the turtle with a mobile accelerator. With 11 initial fuel, it mined one block and backed up nine cells. It reached the chest with one fuel, took one coal, refueled to 81, resumed the tunnel and finished with 12 raw iron and 61 fuel. The second run took 138.837 s under load. The first completed the task but received zero because its logits differed from the host CPU reference beyond tolerance. The repeat kept the 0.01 tolerance and used an independent Cobalt and Java accelerator encoder reference with the Python decision head. All 16 checks passed. Both verdicts are archived.

The [controlled sensor comparison](speed/README.md) used V3 in separate matched worlds. Combining the sensor reads and skipping irrelevant sections reduced the same onboard run from 36.879 to 24.532 seconds. The concurrent V4 run measures end-to-end behavior under load and cannot establish a sensor regression.

### Inspect or reproduce

* [V4 decisions](mc_harbor/results/v4/combined.json) · [Frozen JSON responses](json_harbor/results/json/combined.json) · [Tuned JSON responses](sft_harbor/results/sft/combined.json)
* [Protocol tests](test_primitive.py) · [Paired comparison code](compare.py) · [Offline and live commands](README.md)
* [Training JSONL](training_data/v4.jsonl) · [General checkpoint](models/unified.npz) · [Tuned JSON readout](models/json_sft.npz) · [Lua export](unified_port/adapter.f32)

The offline [instruction probe](check_unified.py) audits training hashes and replays the two construction-site instructions. It exits nonzero on the recorded failed turn-only behavior. The archive audits instead verify the integrity of all recorded successes and failures.
