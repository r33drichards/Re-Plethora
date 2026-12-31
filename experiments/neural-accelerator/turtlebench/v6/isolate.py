"""The trainer receives only hashes for excluding duplicate instructions."""
from hashlib import sha256
from pathlib import Path

from ..v5.data import FROZEN, HOLDOUT, digest, norm, read


def key(text):
    return sha256(norm(text).encode()).hexdigest()


def exclusions():
    from ..mc_harbor.v4 import suites

    assert digest(HOLDOUT) == FROZEN
    sealed = read(Path(__file__).with_name("sealed") / "manifest.json")
    sets = dict(original={key(c["fixture"]["goal"]) for rows, _ in suites().values() for c in rows},
                contrast={key(c["fixture"]["goal"]) for c in read(HOLDOUT)["cases"]},
                sealed=set(sealed["prompt_hashes"]))
    assert len(sets["contrast"]) == 480 and len(sets["sealed"]) == 120
    return sets

