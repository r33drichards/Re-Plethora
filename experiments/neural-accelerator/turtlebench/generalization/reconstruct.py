"""Recover V4 epoch states with the original trainer, without overwriting its files."""

import json
from pathlib import Path

import numpy as np

from ..train_unified import WEIGHTS, train

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "deps/generalization"


def reconstruct():
    snapshots = {}

    def save(epoch, net):
        for key, value in net.state_dict().items():
            snapshots[f"{epoch}/{key}"] = value.cpu().numpy().copy()

    history = train(on_epoch=save, write=False)
    meta = json.loads(WEIGHTS.with_suffix(".json").read_text())
    if history != meta["history"]:
        raise ValueError("Training counts differ from the V4 manifest")
    with np.load(WEIGHTS, allow_pickle=False) as archive:
        for key in set(archive.files) - {"actions", "mean"}:
            if not np.array_equal(archive[key], snapshots[f"{len(history)}/{key}"]):
                raise ValueError(f"Final V4 parameter mismatch: {key}")
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez(CACHE / "epochs.npz", **snapshots)
    print("Matched published training counts and final parameter arrays exactly.")


if __name__ == "__main__":
    reconstruct()
