"""Count contradictory teacher actions under two sensor encodings, training only.

Keys use the exact original request and binary readings before hashing or neural
encoding. Each replay trajectory contributes once under its first original
wording. Other wording variants and recovery demonstrations are excluded.
"""
from collections import Counter, defaultdict
import json

from .demos import paths, simulator, supervision, target
from .policy import NSENS


def counts(labels):
    conflicts = [hist for hist in labels.values() if len(hist) > 1]
    return dict(
        distinct_keys=len(labels),
        ambiguous_keys=len(conflicts),
        ambiguous_rows=sum(sum(hist.values()) for hist in conflicts),
        # A deterministic function of one key can only choose one action.
        minimum_disagreements=sum(sum(hist.values()) - max(hist.values()) for hist in conflicts),
    )


def audit(trajectories):
    labels = {width: defaultdict(Counter) for width in (197, NSENS)}
    steps = 0
    for _, fixture, family, goals, plan, branches in trajectories:
        world = simulator(fixture, family)
        teacher = target(fixture, family, plan)
        for j, action in enumerate(plan):
            rivals = branches.get(tuple(plan[:j]), set())
            bits, y, allowed, done, _, wrong, todo = supervision(world, action, teacher, rivals)
            if not allowed[y] or wrong[y] or done != (action == "stop") or done == any(todo):
                raise ValueError(f"Inconsistent supervision for {family} at decision {j}")
            for width, table in labels.items():
                table[goals[0], bytes(bits[:width])][action] += 1
            if not world.step(action):
                raise ValueError(f"Invalid teacher action for {family} at decision {j}")
            steps += 1
    return dict(steps=steps, sensors={width: counts(table) for width, table in labels.items()})


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    print(json.dumps({part: audit(paths(part)) for part in ("train", "replay")}, indent=2))
