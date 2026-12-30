"""After fitting, screen for forgetting on V4 labels and changes to successful archived paths.

Replaying a saved observation cannot establish what would follow a different
decision in Minecraft. Report only the first divergence for each original pass.
"""

import argparse
import json

import torch

from ..training_data.examples import examples
from ..unified import Policy
from ..world import ACTIONS
from .design import RESULTS, TB, WEIGHTS, check, read
from .evaluate import classify
from .train import EXPORT, tensors


@torch.inference_mode()
def screen():
    torch.set_num_threads(1)
    parent = Policy()
    archived = read(TB / "mc_harbor/results/v4/combined.json")
    passes = [r for r in archived["cases"] if r["success"]]
    check(len(passes) == 305, "unexpected original pass count")
    for case in passes:
        parent.encode([case["fixture"]["goal"]])
    frames, labels = tensors(
        ((r["fixture"]["goal"], e["obs"], e["action"]) for r in passes for e in r["trace"]), parent
    )
    x, y = tensors(examples("v4"), parent)
    check(len(y) == 55818, "unexpected training count")
    scores = {}
    paths = [WEIGHTS] + sorted(
        EXPORT / f"{r['arm']}-{r['seed']}.npz" for r in read(RESULTS / "training.json")["runs"]
    )
    for path in paths:
        policy = Policy(weights=path, engine=parent.engine)
        check((policy.mean == parent.mean).all(), "incompatible goal centering")
        matched = int((torch.tensor(classify(policy.head, x)) == y).sum())
        actual = classify(policy.head, frames)
        changes, offset = [], 0
        for row in passes:
            for i in range(len(row["trace"])):
                a = offset + i
                if actual[a] != int(labels[a]):
                    changes.append(
                        dict(
                            id=row["id"],
                            family=row["family"],
                            decision=i + 1,
                            parent=ACTIONS[int(labels[a])],
                            candidate=ACTIONS[actual[a]],
                        )
                    )
                    break
            offset += len(row["trace"])
        if path == WEIGHTS:
            check(not changes and matched == len(y), "V4 predictions differ from the archived data")
        scores[path.stem] = dict(
            training_correct=matched, paths_unchanged=len(passes) - len(changes), first_changes=changes
        )
        print(path.stem, matched, len(changes), flush=True)
    return dict(training_rows=len(y), previous_passes=len(passes), models=scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    dest = RESULTS / "retention.json"
    if parser.parse_args().check:
        check(read(dest) == screen(), "retention differs")
    else:
        dest.write_text(json.dumps(screen(), indent=2) + "\n")
