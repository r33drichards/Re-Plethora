"""Compute the verification vectors once using the local frozen encoder on CPU."""
from pathlib import Path
import numpy as np
from turtlebench.scenes import make
from turtlebench.world import ACTIONS

HERE = Path(__file__).resolve().parent
CASES = [("fuel-return", 0), ("fuel-return", 1), ("fuel-return", 3), ("beacon", 4),
         ("timber", 4), ("wheat", 0), ("carrots", 1), ("sort", 1), ("pickup", 3),
         ("ore", 3), ("repair", 1), ("bridge", 2), ("fuel", 0), ("stairs", 2)]


if __name__ == "__main__":
    from turtlebench.tact_engine import TactEngine
    goals = sorted({make(family, "train", idx)[0]["goal"] for family, idx in CASES})
    pooled = TactEngine(ACTIONS).goals(goals)
    np.savez(HERE/"verification-goals.npz", goals=goals, pooled=pooled)
    print("Cached TACT instruction means", pooled.shape)
