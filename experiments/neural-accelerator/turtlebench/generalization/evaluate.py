"""Measure held-out teacher predictions and closed-loop offline rollouts separately."""

import argparse
import csv
from functools import lru_cache
from io import StringIO
from itertools import product

import numpy as np
import torch

from ..unified import Policy, features
from ..world import ACTIONS, World, verify
from .design import (
    ARMS,
    EPOCHS,
    FAMILIES,
    RESULTS,
    SEEDS,
    WEIGHTS,
    check,
    digest,
    read,
    segment,
)
from .reconstruct import CACHE
from .train import EXPORT

CONDITIONS = ("layout", "wording", "both")
CURVE = "phase arm seed epoch split condition family successes episodes correct steps".split()
DETAIL = "arm seed condition id family site wording length success correct steps actions".split()


def classify(net, batch):
    return torch.cat([net(x).argmax(1) for x in batch.split(1024)]).tolist()


class Panel:
    """Cache deterministic states by complete action prefix. Never feed a label to a rollout."""

    def __init__(self, policy, design, split):
        self.split = split
        self.rows, self.entries = {}, []
        self.state = lru_cache(maxsize=60000)(self.state)
        self.tensor = lru_cache(maxsize=90000)(self.tensor)
        self.embeddings = {}
        states, self.labels = [], []
        for cond in CONDITIONS:
            for row, goals in segment(design["layouts"], design["wordings"], split, cond):
                key = row["id"]
                self.rows[key] = row
                plan = row["plan"]
                for i, goal in enumerate(goals):
                    if goal not in self.embeddings:
                        self.embeddings[goal] = policy.encode([goal])[0]
                    start = len(states)
                    for j, a in enumerate(plan):
                        states.append(self.tensor(key, tuple(plan[:j]), goal))
                        self.labels.append(ACTIONS.index(a))
                    self.entries.append((cond, key, i, goal, slice(start, len(states))))
        self.teacher = torch.stack(states)
        check(len(self.entries) == 1296, split)

    def state(self, key, history):
        row = self.rows[key]
        w = World(row["fixture"])
        for a in history:
            if not w.step(a):
                return False, None
        if w.stopped:
            ok = verify(row["fixture"], row["target"], list(history))["success"]
            return ok, None
        if len(history) >= row["fixture"]["budget"]:
            return False, None
        return None, np.asarray(features(w.observe()), np.float32)

    def tensor(self, key, history, goal):
        _, obs = self.state(key, history)
        return torch.from_numpy(np.concatenate((self.embeddings[goal], obs)))

    def rollout(self, net):
        pending = list(range(len(self.entries)))
        paths = [() for _ in pending]
        while pending:
            states, active = [], []
            for idx in pending:
                _, key, _, goal, _ = self.entries[idx]
                if self.state(key, paths[idx])[0] is None:
                    states.append(self.tensor(key, paths[idx], goal))
                    active.append(idx)
            if active:
                for idx, pred in zip(active, classify(net, torch.stack(states))):
                    paths[idx] += (ACTIONS[pred],)
            pending = active
        return paths

    def score(self, net, arm, seed, details=None):
        predicted = classify(net, self.teacher)
        correct = np.equal(predicted, self.labels)
        counts = {k: np.zeros(4, dtype=int) for k in product(CONDITIONS, (*FAMILIES, "all"))}
        for (cond, key, i, goal, span), actions in zip(self.entries, self.rollout(net)):
            row = self.rows[key]
            ok = int(self.state(key, actions)[0])
            hits, steps = int(correct[span].sum()), span.stop - span.start
            for fam in (row["family"], "all"):
                counts[cond, fam] += [ok, 1, hits, steps]
            if details is not None:
                details.writerow(
                    [
                        arm,
                        seed,
                        cond,
                        f"{key}-g{i}",
                        row["family"],
                        row["site"],
                        i,
                        row["length"],
                        ok,
                        hits,
                        steps,
                        " ".join(actions),
                    ]
                )
        return [(c, f, *v.tolist()) for (c, f), v in counts.items()]


def load(net, snapshots, epoch, published=None):
    data = {k: snapshots[f"{epoch}/{k}"] for k in net.state_dict()}
    if published:
        with np.load(published, allow_pickle=False) as archive:
            for k, arr in data.items():
                check(np.array_equal(archive[k], arr), f"Wrong final head {published}: {k}")
    net.load_state_dict({k: torch.from_numpy(arr) for k, arr in data.items()})


@torch.inference_mode()
def main():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    meta = read(RESULTS / "training.json")
    check(digest(RESULTS / "design.json") == meta["design_sha256"], "design changed")
    check(digest(WEIGHTS) == meta["parent_sha256"], "V4 changed")
    for run in meta["runs"]:
        check(digest(EXPORT / f"{run['arm']}-{run['seed']}.npz") == run["sha256"], "head changed")
    design = read(RESULTS / "design.json")
    policy = Policy()
    net = policy.head.eval()
    val = Panel(policy, design, "validation")
    rows = []

    def record(phase, arm, seed, epoch, split, scores):
        rows.extend((phase, arm, seed, epoch, split, *s) for s in scores)
        print(phase, arm, seed, epoch, split, [s[2] for s in scores if s[1] == "all"], flush=True)

    with np.load(CACHE / "epochs.npz", allow_pickle=False) as snapshots:
        for epoch in range(1, 23):
            load(net, snapshots, epoch, WEIGHTS if epoch == 22 else None)
            baseline = val.score(net, "v4", 1603)
            record("original", "v4", 1603, epoch, "validation", baseline)
    for seed, arm in product(SEEDS, ARMS):
        record("extension", arm, seed, 0, "validation", baseline)
        stem = f"{arm}-{seed}.npz"
        with np.load(CACHE / stem, allow_pickle=False) as snapshots:
            for ep in range(1, EPOCHS + 1):
                load(net, snapshots, ep, EXPORT / stem if ep == EPOCHS else None)
                record("extension", arm, seed, ep, "validation", val.score(net, arm, seed))

    # Score test once, at the prespecified endpoints. Include the untouched parent as a control.
    test = Panel(policy, design, "test")
    with (RESULTS / "test.csv").open("w", newline="") as f:
        details = csv.writer(f, lineterminator="\n")
        details.writerow(DETAIL)
        with np.load(CACHE / "epochs.npz", allow_pickle=False) as snapshots:
            load(net, snapshots, 22, WEIGHTS)
            original = test.score(net, "v4", 1603, details)
            print("parent test", [s[2] for s in original if s[1] == "all"], flush=True)
        for seed, arm in product(SEEDS, ARMS):
            stem = f"{arm}-{seed}.npz"
            with np.load(CACHE / stem, allow_pickle=False) as snapshots:
                load(net, snapshots, EPOCHS, EXPORT / stem)
                record("extension", arm, seed, EPOCHS, "test", test.score(net, arm, seed, details))
    with (RESULTS / "curve.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(CURVE)
        writer.writerows(rows)


@torch.inference_mode()
def check_endpoints():
    """Replay saved checkpoints with no epoch cache, training or game services."""
    torch.set_num_threads(1)
    design = read(RESULTS / "design.json")
    meta = read(RESULTS / "training.json")
    check(meta["design_sha256"] == digest(RESULTS / "design.json"), "design changed")
    policy = Policy()
    val = Panel(policy, design, "validation")
    test = Panel(policy, design, "test")
    with (RESULTS / "curve.csv").open(newline="") as f:
        archive = {tuple(r[:7]): tuple(map(int, r[7:])) for r in list(csv.reader(f))[1:]}
    data = StringIO()
    details = csv.writer(data, lineterminator="\n")
    details.writerow(DETAIL)
    for arm, seed in [("v4", 1603), *((arm, seed) for seed, arm in product(SEEDS, ARMS))]:
        parent = arm == "v4"
        model = policy if parent else Policy(weights=EXPORT / f"{arm}-{seed}.npz", engine=policy.engine)
        check(np.array_equal(model.mean, policy.mean), "mean changed")
        for panel in (val, test):
            scores = panel.score(model.head, arm, seed, details if panel is test else None)
            if parent and panel is test:
                continue  # parent test records are stored in test.csv
            for condition, family, *counts in scores:
                k = (
                    "original" if parent else "extension",
                    arm,
                    str(seed),
                    "22" if parent else str(EPOCHS),
                    panel.split,
                    condition,
                    family,
                )
                check(archive[k] == tuple(counts), f"score changed {k}")
    check(data.getvalue() == (RESULTS / "test.csv").read_text(), "test trajectory mismatch")
    print("Reproduced all 13 endpoints and the 16,848 test trajectories.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Recompute published endpoints without fitting"
    )
    if parser.parse_args().check:
        check_endpoints()
    else:
        main()
