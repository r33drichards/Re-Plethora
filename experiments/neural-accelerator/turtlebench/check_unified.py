"""Audit the training corpus and probe instruction use on the same unseen starting scene."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .beacon.case import case
from .beacon.train import Practice
from .train_unified import DATA, PARENT, corpus
from .unified import Policy, WEIGHTS, features
from .world import ACTIONS

HERE = Path(__file__).parent
TURN = "Only rotate to the left once and stop. Leave the inventory and the ground untouched."


def rollout(policy, fixture, goal):
    """Probe the checkpoint offline. Minecraft separately judges actual activation."""
    w = Practice(fixture)
    events = []
    for _ in range(fixture["budget"]):
        obs = w.observe()
        logits = policy.logits([(goal, obs)])[0]
        label = ACTIONS[int(logits.argmax())]
        events.append(dict(obs=obs, features=features(obs), action=label, logits=logits.tolist()))
        if not w.step(label) or w.stopped:
            break
    return dict(goal=goal, actions=[e["action"] for e in events], final=w.state(), events=events)


def check():
    report = json.loads(WEIGHTS.with_suffix(".json").read_text())
    path = DATA / "v4.jsonl"
    for p in (WEIGHTS, PARENT, path):
        if sha256(p.read_bytes()).hexdigest() != report["sha256"][p.name]:
            raise ValueError(f"Hash mismatch for {p}")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if rows != list(corpus()) or len(rows) != 1238 or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Training rows differ from the recorded generators")
    spec = case()
    scene = spec["fixture"]
    instructions = {g for r in rows for g in r["goals"]}
    if scene["goal"] in instructions or TURN in instructions:
        raise ValueError("Duplicated evaluation prompt")
    by_family = Counter(r["family"] for r in rows)
    builds = [r for r in rows if r["family"] == "beacon-build"]
    turns = [r for r in rows if r["family"] == "turn-only"]
    if len(builds) != 111 or [r["fixture"] for r in builds] != [r["fixture"] for r in turns]:
        raise ValueError("Unpaired construction training records")
    if any(r["fixture"]["facing"] == "north" or r["fixture"]["items"][0][1] == "iron_block"
           for r in builds):
        raise ValueError("North or iron leaked into construction training")
    policy = Policy()
    build, turn = (rollout(policy, scene, goal) for goal in (scene["goal"], TURN))
    if build["events"][0]["features"] != turn["events"][0]["features"]:
        raise ValueError("Mismatched control inputs")
    # Stronger than a first-move comparison. Check both complete offline rollouts.
    target = spec["target"]
    end = build["final"]
    valid_build = (build["actions"][-1] == "stop" and end["pos"] == target["pos"]
                   and end["facing"] == target["facing"] and not end["items"]
                   and sorted(end["blocks"]) == sorted(target["blocks"]))
    valid_turn = turn["actions"] == ["turnLeft", "stop"]
    result = dict(kind="offline instruction control", checkpoint=report["sha256"][WEIGHTS.name],
                  family_counts=by_family, complete_structure=valid_build, turn_only=valid_turn,
                  build=build, turn=turn)
    print("Offline probe", build["actions"], turn["actions"], valid_build, valid_turn)
    return result


if __name__ == "__main__":
    output = check()
    if not output["complete_structure"] or not output["turn_only"]:
        raise SystemExit("Incomplete offline control")
