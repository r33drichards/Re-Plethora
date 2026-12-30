# Turtle action training data

These four JSON Lines files contain the synthetic demonstrations used to fit the action policies. Each line gives a complete starting state, the instructions paired with it, and an ordered list of primitive labels. The first three policies use the frozen TACT instruction encoder. A separate sensor-only policy learns to build a beacon.

| Corpus | Trajectories | Decisions including stop | Goals per trajectory | Examples per epoch |
| --- | ---: | ---: | ---: | ---: |
| [V1](v1.jsonl) | 612 | 2,806 | 2 | 5,612 |
| [V2](v2.jsonl) | 936 | 3,922 | 6 | 23,532 |
| [V3](v3.jsonl) | 1,016 | 5,832 | 6 | 34,992 |
| [Beacon builder](beacon.jsonl) | 108 | 3,156 | 0 | 156 |

The versions overlap. V1 uses the [17 base families](../scenes.py) with the first two training phrasings. V2 adds [alternative instructions and scenarios](../augment.py), including the same starting blocks paired with different goals. V3 continues from V2, replays those 936 trajectories in order and adds [80 fuel demonstrations](../calibrate.py). The beacon builder practices on partially built gold, emerald and diamond platforms. Its [trainer](../beacon/train.py) collapses repeated sensor-feature and action pairs before fitting. The base family named `beacon` only approaches a gold marker. The separate construction family is `beacon-build`.

## Read one trajectory

Each `id` is a zero-based export ordinal within its file. Where present, `source_id` identifies the seed scene. Several augmented trajectories may share a seed. The active `family` selects the wording table.

* `fixture` contains the simulator inputs. The turtle starts at the origin with slot 1 selected. East, up and south are positive X, Y and Z. The default floor at Y = −1 is grass. Blocks use `[x,y,z,name]`, drops and the optional fuel chest add a stack count, and inventory uses `[slot,name,count]`. A block named `air` overrides a floor cell.
* `goals` contains the exact unmodified strings used by the training loop. The unused goal originally attached to a seed fixture is omitted. Augmentation can change the task on that fixture. Construction has an empty list because language is never supplied to its policy.
* `plan` contains the teacher's primitive labels, including a final `stop`. For each decision the trainer reads the state **before** the action, pairs it with each goal in order, and then advances once. The plan and episode identifiers are excluded from the features.

## Read the examples in Python

Run from the project root. Reading the three TACT corpora uses Python 3.10+ and the standard library. The beacon trainer's practice world also imports NumPy.

```python
from turtlebench.training_data.examples import examples

goal, observation, action = next(examples("v3"))
print(goal, observation["fuel"], observation["blocks"], action)
```

[examples.py](examples.py) emits inputs before batch shuffling, vector normalization, noise and goal dropout. For the beacon specialist, it yields a null goal and the first observation for each unique feature-label pair, in training order. Run `python -m turtlebench.training_data.examples` to replay all files and check their hashes and class counts.

## Reproduce the export

Use the project's [pinned TACT checkout and training environment](../README.md#regenerate-models-and-tasks) for source-level verification. The exporter imports the real trainer modules, which check the upstream files. Export does not train a model or change any checkpoint.

```sh
export TACT_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m turtlebench.training_data.export --check
python -B -m turtlebench.training_data.examples
```

Omit `--check` on the first command to regenerate the four files and [manifest](manifest.json). The exporter replays each saved label, checks the V1/V2 class counts, checks V3's replay prefix and additional count, and compares the beacon features and labels directly with the trainer's arrays. The manifest includes per-file SHA-256, teacher and fit label counts, and a separate digest over the ordered binary feature bytes followed by the action index at each decision.

These are generated training examples from a simplified world. They exclude live Minecraft traces, held-out evaluation episodes, optimizer state and TACT pretraining data. The files alone do not establish generalization. The [real Minecraft report](../REAL-MINECRAFT.md) records performance and failures.
