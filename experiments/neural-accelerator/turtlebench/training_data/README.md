# Turtle action training data

The JSON Lines files contain the synthetic demonstrations used to fit the action policies. Each line gives a complete starting state, the instructions paired with it, and an ordered list of primitive labels. V1 through V4 use the frozen TACT instruction encoder. The historical sensor-only beacon policy is included for comparison.

| Corpus | Trajectories | Decisions including stop | Goals per trajectory | Examples per epoch |
| --- | ---: | ---: | ---: | ---: |
| [V1](v1.jsonl) | 612 | 2,806 | 2 | 5,612 |
| [V2](v2.jsonl) | 936 | 3,922 | 6 | 23,532 |
| [V3](v3.jsonl) | 1,016 | 5,832 | 6 | 34,992 |
| [V4 general](v4.jsonl) | 1,238 | 9,303 | 6 | 55,818 |
| [Beacon builder](beacon.jsonl) | 108 | 3,156 | 0 | 156 |

## V4 joint training

[The V4 trainer](../train_unified.py) replays all 1,016 V3 trajectories and adds 111 construction scenes with two different goals per scene. The six build instructions require a completed base, centered beacon and parking pose. The six alternative instructions require a left turn followed by stop. The 108 partially built practice scenes and three empty sites use gold, diamond or emerald blocks, with south, east or west starts. None uses the north-facing iron evaluation fixture. The explicit plans are training labels only.

The [V4 manifest](../models/unified.json) records the corpus digest, checkpoint, parent, class sizes, fixed seed and 22 training epochs. Run `python -m turtlebench.train_unified` in the training environment to regenerate the corpus and model, followed by `python -m turtlebench.unified_port.export` for the Lua adapter. The [training browser](../training.html) opens V4 first.

## JSON output training

The [supervised JSON trainer](../json_sft.py) freezes V4’s goal and sensor representation. For each of the same 55,818 examples it replaces the target action label with the BPE tokens of its one-call JSON array and EOS. The model predicts each position independently over a shared 39-token vocabulary. Positions after EOS are ignored by the training loss. See [training counts, token IDs and model hashes](../models/json_sft.json). Run `python -m turtlebench.json_sft` after training V4.

## Earlier data

The versions overlap. V1 uses the [17 base families](../scenes.py) with the first two training phrasings. V2 adds [alternative instructions and scenarios](../augment.py), including the same starting blocks paired with different goals. V3 continues from V2, replays those 936 trajectories in order and adds [80 fuel demonstrations](../calibrate.py). The beacon builder practices on partially built gold, emerald and diamond platforms. Its [trainer](../beacon/train.py) collapses repeated sensor-feature and action pairs before fitting. The base family named `beacon` only approaches a gold marker. The separate construction family is `beacon-build`.

## Read one trajectory

Each `id` is a zero-based export ordinal within its file. Where present, `source_id` identifies the seed scene. Several augmented trajectories may share a seed. The active `family` selects the wording table.

* `fixture` contains the simulator inputs. The turtle starts at the origin with slot 1 selected. East, up and south are positive X, Y and Z. The default floor at Y = −1 is grass. Blocks use `[x,y,z,name]`, drops and the optional fuel chest add a stack count, and inventory uses `[slot,name,count]`. A block named `air` overrides a floor cell.
* `goals` contains the exact unmodified strings used by the training loop. The unused goal originally attached to a seed fixture is omitted. Augmentation can change the task on that fixture. Only the historical beacon specialist has an empty list. The V4 beacon examples include six goals.
* `plan` contains the teacher's primitive labels, including a final `stop`. For each decision the trainer reads the state **before** the action, pairs it with each goal in order, and then advances once. The plan and episode identifiers are excluded from the features.

## Read the examples in Python

Run from the project root. Use Python 3.10+ and NumPy for the construction practice world. Reading V1 through V3 uses only the standard library.

```python
from turtlebench.training_data.examples import examples

goal, observation, action = next(examples("v4"))
print(goal, observation["fuel"], observation["blocks"], action)
```

[examples.py](examples.py) emits inputs before batch shuffling, vector normalization, noise and goal dropout. For the beacon specialist, it yields a null goal and the first observation for each unique feature-label pair, in training order. Run `python -m turtlebench.training_data.examples` to replay all files and check their hashes and class counts.

## Reproduce the V1–V3 and specialist exports

Use the project's [pinned TACT checkout and training environment](../README.md#regenerate-models-and-tasks) for source-level verification. The exporter imports the real trainer modules, which check the upstream files. Export does not train a model or change any checkpoint.

```sh
export TACT_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m turtlebench.training_data.export --check
python -B -m turtlebench.training_data.examples
```

Omit `--check` on the first command to regenerate the four files and [manifest](manifest.json). The exporter replays each saved label, checks the V1/V2 class counts, checks V3's replay prefix and additional count, and compares the beacon features and labels directly with the trainer's arrays. The manifest includes per-file SHA-256, teacher and fit label counts, and a separate digest over the ordered binary feature bytes followed by the action index at each decision.

These are generated training examples from a simplified world. They exclude live Minecraft traces, held-out evaluation episodes, optimizer state and TACT pretraining data. The files alone do not establish generalization. The [real Minecraft report](../REAL-MINECRAFT.md) records performance and failures.
