"""Report observation aliasing before training. No game benchmark inputs."""

import argparse
import json
from collections import Counter, defaultdict

import numpy as np

from .prepare import CACHE, HERE, inputs, read


def audit(split):
    with np.load(CACHE / (split + ".npz"), allow_pickle=False) as data:
        x, y, mask, starts = [data[name] for name in ("x", "y", "allow", "starts")]
    assert x.shape == (len(y), 709) and mask.shape == (len(y),20)
    assert mask[np.arange(len(y)), y].all()
    labels = defaultdict(Counter)
    sensor_only = defaultdict(Counter)
    sensors = np.packbits(x[:,512:].astype(np.uint8),axis=1)
    for state, bits, action in zip(x, sensors, y, strict=True):
        k = bits.tobytes()
        labels[(state[:512].tobytes(), k)][int(action)] += 1
        sensor_only[k][int(action)] += 1

    def missed(groups):
        return sum(sum(counter.values())-max(counter.values()) for counter in groups.values())

    opening = defaultdict(Counter)
    exact = defaultdict(Counter)
    for idx in starts:
        k = sensors[idx].tobytes()
        opening[k][int(y[idx])] += 1
        exact[(x[idx,:512].tobytes(), k)][int(y[idx])] += 1
    return dict(
        teacher_rows=len(y), initial_rows=len(starts),
        distinct_inputs=len(labels), distinct_starts=len(exact),
        distinct_sensor_vectors=len(sensor_only),
        ambiguous_full_inputs=sum(len(v)>1 for v in labels.values()),
        ambiguous_initial_inputs=sum(len(v)>1 for v in exact.values()),
        ambiguous_sensor_inputs=sum(len(v)>1 for v in sensor_only.values()),
        minimum_errors_without_text=missed(sensor_only),
        minimum_errors_with_text=missed(labels),
        minimum_opening_errors_without_text=missed(opening),
        minimum_opening_errors_with_text=missed(exact),
        excluded_action_pairs=int((~mask).sum()),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    assert read(CACHE / "tensors.json")["sources"] == inputs()
    report = {part:audit(part) for part in ("train","validation","replay")}
    target = HERE/"data/aliasing.json"
    if args.check:
        assert read(target) == report
    else:
        target.write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    print(report)


if __name__ == "__main__":
    main()
