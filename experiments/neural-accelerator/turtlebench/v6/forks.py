"""V5 validation-only counterfactual continuations under frozen V6."""

import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import torch

from ..world import ACTIONS, compact
from .demos import CACHE, DATA, HERE, digest, paths, read, simulator, target
from .policy import Policy, WEIGHTS, combine, distance, features

BUDGET = 64
SLOTS = {"select1", "select2"}


class Scores:
    """Use the frozen policy and the same cached vectors as select.Development.

    Load just the validation rows. Development() itself would also load the
    V4 retention split. The scorer has no access to plans, targets or masks.
    """

    def __init__(self, requests, table, model):
        self.model = model
        with np.load(table, allow_pickle=False) as arrays:
            index = {g: i for i, g in enumerate(arrays["names"])}
            ids = [index[g] for g in requests]
            self.tact = torch.from_numpy(arrays["tact"][ids])
            self.lexical = torch.from_numpy(arrays["lexical"][ids])

    def __call__(self, ids, observations):
        m = self.model
        x = torch.tensor(observations, dtype=torch.float32)
        prior = m.head(torch.cat((self.tact[ids], x[:, :197]), 1))
        learned = m.net(torch.cat((self.lexical[ids], x), 1))[0]
        return combine(prior, learned, distance(x, m.support), m.center)


def step(world, action):
    try:
        return world.step(action)
    except (ValueError, AssertionError):
        return False


@dataclass
class Fork:
    site: str
    prefix: tuple
    world: object
    seen: set
    teacher: str
    siblings: set
    endpoint: object


def forks(min_prefix):
    requests, rows, contexts = [], [], {}
    skipped = 0
    for site, fixture, family, goals, plan, branches in paths("validation"):
        # Find the earliest prefix where another request at this same site
        # demands a different primitive. No plan action is used after the fork.
        j = next((i for i in range(min_prefix, len(plan))
                  if len(branches[tuple(plan[:i])]) > 1), None)
        if j is None:
            skipped += 1
            continue
        prefix = tuple(plan[:j])
        world = simulator(fixture, family)
        seen = set()
        for a in prefix:
            token = bytes(features(world.observe()))
            assert token not in seen
            seen.add(token)
            assert step(world, a) and not world.stopped
        obs = world.observe()
        assert len(prefix) < BUDGET and bytes(features(obs)) not in seen
        # Different goals must be presented with the same pre-action world.
        signature = compact([obs, world.state(), world.edits])
        assert contexts.setdefault((site, prefix), signature) == signature
        rows.append(Fork(site, prefix, world, seen, plan[j], branches[prefix] - {plan[j]},
                         target(fixture, family, plan)))
        requests.append(goals[0])
    return requests, rows, skipped


@dataclass
class Trial:
    index: int
    world: object
    seen: set
    first: str
    calls: int
    status: str = ""
    first_ok: bool = False

    def apply(self, action):
        ok = step(self.world, action)
        self.calls += 1
        if not ok:
            self.status = "invalid"
        elif self.world.stopped:
            self.status = "stop"
        elif self.calls == BUDGET:
            self.status = "budget"
        return ok

    def grade(self, goal):
        assert self.status and self.calls <= BUDGET
        if Counter(self.world.edits) - Counter(goal.edits):
            self.status = "wrong_edit"
        elif self.status == "stop":
            self.status = "pass" if self.world.state() == goal.state() else "wrong_stop"


def simulate(score, rows):
    bits = [features(row.world.observe()) for row in rows]
    logits = score(list(range(len(rows))), bits)
    choices = logits.argsort(dim=1, descending=True, stable=True)[:, :3].tolist()
    trials = []
    for i, (row, candidates) in enumerate(zip(rows, choices, strict=True)):
        group = []
        for k in candidates:
            first = ACTIONS[k]
            trial = Trial(i, deepcopy(row.world), row.seen | {bytes(bits[i])}, first, len(row.prefix))
            trial.first_ok = trial.apply(first)
            group.append(trial)
        trials.append(group)

    active = [t for group in trials for t in group if not t.status]
    while active:
        current, sensors = [], []
        for t in active:
            x = features(t.world.observe())
            key = bytes(x)
            if key in t.seen:
                t.status = "cycle"
                continue
            t.seen.add(key)
            sensors.append(x)
            current.append(t)
        if not current:
            break
        actions = score([t.index for t in current], sensors).argmax(1).tolist()
        for t, a in zip(current, actions, strict=True):
            t.apply(ACTIONS[a])
        active = [t for t in current if not t.status]
    # Grading begins only after every candidate has finished its own trajectory.
    for row, group in zip(rows, trials, strict=True):
        for t in group:
            t.grade(row.endpoint)
    return trials


def summarize(rows, trials):
    stats = Counter()
    outcomes = [Counter() for _ in range(3)]
    first_success = Counter()
    for row, group in zip(rows, trials, strict=True):
        stats["nonempty_prefix"] += bool(row.prefix)
        winners = [i + 1 for i, t in enumerate(group) if t.status == "pass"]
        first_success[str(winners[0]) if winners else "none"] += 1
        stats["multiple_successes"] += len(winners) > 1
        stats["nonteacher_success"] += any(t.status == "pass" and t.first != row.teacher for t in group)
        stats["teacher_in_three"] += any(t.first == row.teacher for t in group)
        stats["rescued_without_teacher"] += bool(winners and winners[0] > 1) and all(
            t.first != row.teacher for t in group if t.status == "pass")
        for i, t in enumerate(group):
            out = outcomes[i]
            out[t.status] += 1
            out["teacher_match"] += t.first == row.teacher
            out["teacher_success"] += t.first == row.teacher and t.status == "pass"
            out["other_success"] += t.first != row.teacher and t.status == "pass"
            out["executable"] += t.first_ok
            out["premature_stop"] += t.first == "stop" and t.status == "wrong_stop"
            out["sibling"] += t.first in row.siblings
            out["sibling_executable"] += t.first in row.siblings and t.first_ok
            out["sibling_success"] += t.first in row.siblings and t.status == "pass"
            out["slot"] += t.first in SLOTS
            out["slot_executable"] += t.first in SLOTS and t.first_ok
            out["slot_success"] += t.first in SLOTS and t.status == "pass"
            out["decisions_after_prefix"] += t.calls - len(row.prefix)
        # Test the simulator's preconditions for every distinct sibling action,
        # even when absent from the top three. These probes cannot add a success.
        for action in row.siblings:
            ok = step(deepcopy(row.world), action)
            stats["siblings"] += 1
            stats["executable_siblings"] += ok
            stats["slot_siblings"] += action in SLOTS
            stats["executable_slot_siblings"] += action in SLOTS and ok
        stats["top1_premature_stop_rescued"] += group[0].first == "stop" and bool(winners) and winners[0] > 1
    top1 = first_success["1"]
    oracle = len(rows) - first_success["none"]
    assert sum(first_success.values()) == len(rows) and top1 == outcomes[0]["pass"]
    assert top1 <= oracle <= len(rows)
    return dict(requests=len(rows), sites=len({r.site for r in rows}), continuations=3*len(rows),
                top1=top1, oracle_top3=oracle, gain=oracle-top1, first_success=first_success,
                rank=outcomes, counts=stats)


@torch.inference_mode()
def run():
    if not __debug__:
        raise ValueError("Run with assertions enabled")
    meta = read(HERE / "training.json")
    table = CACHE / "table.npz"
    assert digest(WEIGHTS) == meta["checkpoint_sha256"]
    assert digest(table) == meta["training"]["table.npz"]
    model = Policy()

    def evaluate(min_prefix):
        requests, rows, skipped = forks(min_prefix)
        score = Scores(requests, table, model)
        trials = simulate(score, rows)
        return dict(**summarize(rows, trials), skipped_no_fork=skipped)

    primary = evaluate(0)
    later = evaluate(1)
    assert primary["requests"] + primary["skipped_no_fork"] == later["requests"] + later["skipped_no_fork"]
    # V5 constructed all validation sites with at least two initial actions.
    # Check the unbranched path against the frozen development evaluation.
    assert not primary["skipped_no_fork"] and not primary["counts"]["nonempty_prefix"]
    selected, = (s for arm in meta["screen"]
                 if arm["arm"] == "full" and arm["seed"] == meta["selected_seed"]
                 for s in arm["closed_loop"] if s["midpoint"] == meta["midpoint"])
    assert (primary["requests"], primary["top1"]) == (selected["n"], selected["development"])
    assert all(primary["rank"][0][k] == v for k, v in selected["status"].items())
    return dict(**primary, later=later, budget=BUDGET,
                checkpoint_sha256=digest(WEIGHTS), table_sha256=digest(table),
                validation_sha256=digest(DATA / "validation.jsonl"),
                source_sha256=digest(Path(__file__)))


def note(report):
    n, a, b = report["requests"], report["top1"], report["oracle_top3"]
    c, top = report["counts"], report["rank"][0]
    later = report["later"]
    return f"""# Could a different first choice help?

Frozen V6 solved **{a:,}/{n:,} ({a/n:.1%})** requests greedily. At least one of its three highest-scoring first commands led to success on **{b:,}/{n:,} ({b/n:.1%})**. The extra {b-a:,} cases measure **oracle coverage**. Choosing those branches would require a way to predict which will succeed.

Rank two added {report['first_success']['2']} successes and rank three added {report['first_success']['3']}. In {b-a-c['rescued_without_teacher']} of those {b-a} cases, a successful candidate matched the teacher’s first move. The teacher’s move alone could not guarantee success. V6 made that move on {top['teacher_match']-top['teacher_success']} requests it later failed.

| First choice at the fork | Requests |
| --- | ---: |
| Top choice matches teacher | {top['teacher_match']:,} |
| Matches teacher and finishes correctly | {top['teacher_success']:,} |
| Different top choice and finishes correctly | {top['other_success']:,} |
| Stops prematurely | {top['premature_stop']:,} |
| Premature stop recovered by rank two or three | {c['top1_premature_stop_rescued']:,} |
| Any successful nonteacher first choice among three | {c['nonteacher_success']:,} |
| Multiple successful first choices among three | {c['multiple_successes']:,} |

For each request we also tried the distinct first commands from other demonstrations at that site. Across requests, {c['executable_siblings']:,}/{c['siblings']:,} rival commands could execute, including {c['executable_slot_siblings']:,}/{c['slot_siblings']:,} slot selections. V6 ranked a rival first {top['sibling']} times and succeeded on just {top['sibling_success']} of those requests. [Full counts by rank](forks.json) include failed actions and successful alternatives.

**Later forks.** The V5 generator requires distinct initial choices. A second diagnostic looked for the first divergence after at least one shared command. Among {later['requests']:,} eligible requests, greedy continuation succeeded on {later['top1']:,} and the three-candidate oracle covered {later['oracle_top3']:,}. These requests overlap the main comparison. Their shared actions were supplied by the demonstrations.

## Method and limits

This diagnostic used V5 validation only. At all {report['sites']:,} sites, the demonstrations first diverged in the starting state. Each of the {report['continuations']:,} primary continuations took one unfiltered candidate in an independent copy of that state and followed V6 greedily. The model saw the request and current sensors. A failed command, repeated input bits or exhausting 64 decisions including the prefix ended the attempt. Success required stopping at the exact teacher endpoint including fuel, with no extra edits. The greedy totals and failure counts match the frozen development evaluation.

This is a deterministic simulator experiment on development data used in model selection. Prefixes can bypass earlier mistakes. Outcomes cannot establish held-out performance or Minecraft success. The design draws on [SWE-Trail](https://arxiv.org/html/2611.02074#S3) for branching and [Web-Shepherd](https://arxiv.org/html/2505.15277v1#S4.SS2) for identifying valid alternative actions.

From the neural-accelerator directory with the V6 training cache and frozen checkpoint, reproduce with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TACT_THREADS=1 deps/harbor/bin/python -B -m turtlebench.v6.forks --check`.
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    report = run()
    for filename, body in (("forks.json", json.dumps(report, indent=2, sort_keys=True) + "\n"),
                           ("forks.md", note(report))):
        path = HERE / filename
        if args.check:
            assert path.read_text() == body
        else:
            path.write_text(body)
    print(report["requests"], "validation forks,", report["top1"], "greedy,", report["oracle_top3"], "oracle")
