"""Paired demonstrations plus reversible interventions at the first V5 disagreement."""
from collections import defaultdict, Counter
from pathlib import Path

import numpy as np
import torch

from .. import adapter
from ..v5.data import ORIGINAL, reader, digest, read
from ..v5.prepare import DATA, permitted
from ..world import ACTIONS, DIRECTIONS, add
from .policy import features
from ..beacon.train import Practice
from ..world import World

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[1]/"deps/v6-cache"


class AuditedPractice(Practice):
    """Practice handles mineral blocks, but its custom placement omits the edit log."""
    def step(self, a):
        ok = super().step(a)
        if ok and a == "placeDown":
            self.edits.append(("place", add(self.pos, (0, -1, 0))))
        return ok


def simulator(f, family):
    return (AuditedPractice if family in ("beacon-build","partial-platform") else World)(f)


def paths(part):
    if part == "replay":
        for row in reader(ORIGINAL):
            yield row["id"], row["fixture"], row["family"], row["goals"], row["plan"], {}
    else:
        for row in reader(DATA/(part+".jsonl")):
            branch = defaultdict(set)
            for c in row["choices"]:
                for j, a in enumerate(c["plan"]):
                    branch[tuple(c["plan"][:j])].add(a)
            for c in row["choices"]:
                yield row["site"], row["fixture"], c["family"], [c["goal"]], c["plan"], branch


def target(f, family, plan):
    w = simulator(f, family)
    for a in plan:
        assert w.step(a)
    assert w.stopped
    return w


def supervision(w, action, teacher, rivals):
    allowed = permitted(w)
    final = w.state() == teacher.state()
    # Retain only future edits, including authorized operations on the same cell.
    pending = Counter(teacher.edits) - Counter(w.edits)
    edits = [(op, add(w.pos, d)) in pending for op in ("dig", "place")
             for d in (DIRECTIONS[w.face], (0, 1, 0), (0, -1, 0))]
    y = ACTIONS.index(action)
    assert allowed[y] and (not 6 <= y < 12 or edits[y-6])
    # Penalize demonstrably wrong sibling actions. Another legal route may exist.
    wrong = [a in rivals and a != action and (final or a == "stop" or
             (6 <= i < 12 and not edits[i-6])) for i, a in enumerate(ACTIONS)]
    # Pending contract components, never exposed to the policy as input.
    todo = [bool(pending), w.pos != teacher.pos, w.face != teacher.face,
            w.slot != teacher.slot, w.fuel != teacher.fuel, w.items != teacher.items,
            w.cargo != teacher.cargo, w.drops != teacher.drops]
    return features(w.observe()), y, allowed, final, edits, wrong, todo


@torch.no_grad()
def v5_predictions():
    from ..v5.prepare import CACHE as old, inputs
    assert read(old/"tensors.json")["sources"] == inputs()
    model = HERE.parent/"v5/policy.npz"
    assert read(model.with_name("training.json"))["checkpoint_sha256"] == digest(model)
    head = adapter.network(709)
    with np.load(model) as weights:
        head.load_state_dict({k:torch.from_numpy(weights[k]) for k in head.state_dict()})
    head.eval()
    with np.load(old/"train.npz") as data:
        pred = torch.cat([head(x).argmax(-1) for x in torch.from_numpy(data["x"]).split(2048)])
        return data["starts"], data["y"], pred.tolist()


def recovery(w, bad, goal, site, plan, step, teacher):
    from copy import deepcopy

    inverse = {"turnLeft":"turnRight", "turnRight":"turnLeft",
               "select1":"select"+str(w.slot), "select2":"select"+str(w.slot)}
    if bad not in inverse or bad == inverse[bad]:
        return
    err = deepcopy(w)
    assert err.step(bad)
    # If the deviation happens to reach the goal, teach immediate completion.
    fix = "stop" if err.state() == teacher.state() else inverse[bad]
    entry = supervision(err, fix, teacher, set())
    log = dict(site=site, goal=goal, prefix=plan[:step], v5_action=bad, observation=err.observe(),
               correction=fix, continuation=[] if fix == "stop" else plan[step:])
    assert err.step(fix)
    if fix != "stop":
        assert err.state() == w.state()
        for a in plan[step:]:
            assert err.step(a)
    assert err.stopped and err.state() == teacher.state() and err.edits == teacher.edits
    return entry, log
