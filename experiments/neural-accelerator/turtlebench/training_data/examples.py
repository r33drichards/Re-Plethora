"""Read the saved corpus as ordered (goal, observation, action) examples."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from ..world import ACTIONS, World

HERE = Path(__file__).resolve().parent


def examples(profile):
    """Generate the unshuffled inputs for one epoch, before noise and goal dropout."""
    manifest = json.loads((HERE / "manifest.json").read_text())
    spec = manifest["profiles"][profile]
    raw = (HERE / spec["file"]).read_bytes()
    if sha256(raw).hexdigest() != spec["sha256"] or manifest["actions"] != ACTIONS:
        raise ValueError(f"Corpus or action vocabulary mismatch for {profile}")
    if profile == "beacon":
        from ..beacon.train import Practice, features
        distinct = {}
        factory = Practice
    else:
        factory = World
    for line in raw.splitlines():
        row = json.loads(line)
        world = factory(row["fixture"])
        for action in row["plan"]:
            obs = world.observe()
            if profile == "beacon":
                # Match np.unique(..., axis=0, return_index=True) on the binary
                # features plus action index. Keep the first observation per key.
                key = (*features(obs), ACTIONS.index(action))
                distinct.setdefault(key, (None, obs, action))
            else:
                for goal in row["goals"]:
                    yield goal, obs, action
            if not world.step(action):
                raise ValueError(f"{row['id']} failed on {action}")
        if not world.stopped:
            raise ValueError(f"{row['id']} missing stop")
    if profile == "beacon":
        for key in sorted(distinct):
            yield distinct[key]


def main():
    manifest = json.loads((HERE / "manifest.json").read_text())
    for name, spec in manifest["profiles"].items():
        counts = Counter(action for _, _, action in examples(name))
        if sum(counts.values()) != spec["fit_rows"] or counts != Counter(spec["fit_labels"]):
            raise ValueError(f"Unexpected label distribution for {name}")
        print(name, sum(counts.values()), "examples verified")


if __name__ == "__main__":
    main()
