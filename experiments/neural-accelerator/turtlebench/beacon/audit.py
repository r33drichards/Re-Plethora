"""Measure training-state overlap and check the frozen builder on the held-out site.

This command does not train a model, launch a server or count as a live pass.
"""
from .case import case
from .policy import ACTIONS, Policy, features
from .train import Practice, data


def main():
    _, seen, labels = data()
    training = {tuple(v): ACTIONS[j] for v, j in zip(seen, labels)}
    model = Policy()
    example = case()
    fixture = example["fixture"]
    world = Practice(fixture)
    unseen = []
    steps = []
    for index in range(fixture["budget"]):
        obs = world.observe()
        vector = tuple(features(obs))
        if vector not in training:
            unseen.append(index + 1)
        action, _ = model.decide([(fixture["goal"], obs)])[0]
        steps.append(action)
        assert world.step(action), (index, action, world.errors)
        if world.stopped:
            break
    print(f"Exact training feature matches: {len(steps)-len(unseen)} of {len(steps)} decisions")
    print(f"Decisions with unseen local features: {unseen}")
    assert steps == example["plan"]
    assert world.stopped and not world.items
    assert [*world.pos] == example["target"]["pos"]
    assert world.blocks == {(x, y, z): b for x, y, z, b in example["target"]["blocks"]}
    print("Matched the reference in the placement simulator. Actual activation requires Minecraft.")


if __name__ == "__main__":
    main()
