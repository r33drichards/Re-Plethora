"""Synthetic learning and deployment invariants. No checkpoints or benchmark input."""
from io import BytesIO
import unittest

import numpy as np
import torch

from .. import adapter, unified
from ..world import ACTIONS, World
from . import demos, policy, train


def fixture(**kwargs):
    return dict({"facing": "north", "blocks": [], "items": [], "fuel": 2, "drops": []}, **kwargs)


class TeacherTests(unittest.TestCase):
    def test_siblings_share_input_but_have_different_labels(self):
        f = fixture(blocks=[[0, 0, -1, "stone"]], items=[[1, "bricks", 1]])
        w = World(f)
        fix = demos.target(f, "repair", ["dig", "place", "stop"])
        idle = demos.target(f, "guard", ["stop"])
        rivals = {"dig", "turnLeft", "digUp", "stop"}
        dig = demos.supervision(w, "dig", fix, rivals)
        stop = demos.supervision(w, "stop", idle, rivals)
        self.assertEqual(dig[0], stop[0])
        self.assertEqual(dig[2], stop[2])  # physical feasibility only
        self.assertFalse(dig[3])
        self.assertTrue(stop[3])
        self.assertFalse(any(stop[6]))
        self.assertTrue(dig[6][0])
        # A future placement is part of the contract even while blocked.
        self.assertEqual(dig[4], [True, False, False, True, False, False])
        self.assertFalse(dig[2][ACTIONS.index("place")])
        self.assertEqual({a for a, bad in zip(ACTIONS, dig[5]) if bad}, {"stop", "digUp"})
        self.assertEqual({a for a, bad in zip(ACTIONS, stop[5]) if bad}, rivals - {"stop"})
        self.assertTrue(w.step("dig"))
        place = demos.supervision(w, "place", fix, rivals)
        self.assertEqual(place[4], [False, False, False, True, False, False])
        self.assertTrue(place[2][ACTIONS.index("place")])
        self.assertTrue(w.step("place"))
        finished = demos.supervision(w, "stop", fix, rivals)
        self.assertTrue(finished[3])
        self.assertFalse(any(finished[4] + finished[6]))

    def test_recovery_is_reversible_or_ends_at_target(self):
        f = fixture()
        w = World(f)
        plan = ["forward", "stop"]
        teacher = demos.target(f, "travel", plan)
        before = w.observe()
        for bad, inverse in (("turnLeft", "turnRight"), ("select2", "select1")):
            entry, log = demos.recovery(w, bad, "Go", "synthetic", plan, 0, teacher)
            self.assertEqual(log["observation"]["previous"], bad)
            self.assertEqual(log["continuation"], plan)
            self.assertEqual(ACTIONS[entry[1]], inverse)
            self.assertEqual(w.observe(), before)
        self.assertIsNone(demos.recovery(w, "dig", "Go", "synthetic", plan, 0, teacher))
        alternate = ["turnRight"] * 3 + ["stop"]
        teacher = demos.target(f, "turn", alternate)
        entry, log = demos.recovery(w, "turnLeft", "Turn", "synthetic", alternate, 0, teacher)
        self.assertEqual(ACTIONS[entry[1]], "stop")
        self.assertTrue(entry[3])
        self.assertEqual(log["continuation"], [])

    def test_mineral_placement_logged_once(self):
        f = fixture(items=[[1, "emerald_block", 1]])
        teacher = demos.target(f, "partial-platform", ["up", "placeDown", "stop"])
        self.assertEqual(teacher.edits, [("place", (0, 0, 0))])
        w = demos.simulator(f, "partial-platform")
        self.assertTrue(w.step("up"))
        sample = demos.supervision(w, "placeDown", teacher, set())
        self.assertEqual(sample[4], [False] * 5 + [True])


class LearningTests(unittest.TestCase):
    def test_observation_and_order_features(self):
        f = fixture(blocks=[[1, 0, 0, "carrots[age=7]"]], items=[[2, "coal", 3]])
        obs = World(f).observe()
        before = policy.features(obs)
        self.assertEqual(before[:197], unified.features(obs))
        self.assertEqual(len(before), policy.NSENS)
        self.assertLessEqual(set(before), {0, 1})
        # Right of a north-facing turtle is east. Immaturity must be observable there.
        self.assertEqual(before[197:201], [0, 1, 0, 0])
        obs["blocks"][0][3] = "carrots[age=6]"
        after = policy.features(obs)
        self.assertEqual(before[:197], after[:197])
        self.assertEqual(sum(x != y for x, y in zip(before, after)), 1)
        a, b = policy.words("Dig then place"), policy.words("Place then dig")
        self.assertFalse(np.array_equal(a, b))
        np.testing.assert_array_equal(a, policy.words("DIG, then place."))
        self.assertAlmostEqual(float(np.linalg.norm(a)), 3.5, places=5)

    def test_pairs_are_local_and_distinct_when_available(self):
        n = 3
        data = dict(
            x=torch.zeros(n, policy.NSENS), episode=torch.arange(n),
            allowed=torch.ones(n, len(ACTIONS), dtype=torch.bool),
            wrong=torch.zeros(n, len(ACTIONS), dtype=torch.bool),
            y=torch.zeros(n, dtype=torch.long), importance=torch.ones(n),
            done=torch.zeros(n), edits=torch.zeros(n, 6), todo=torch.zeros(n, 8),
        )
        # Singles must never use -1 padding. Pairs can select any two distinct views.
        phrases = torch.tensor([[0, 1, -1], [2, -1, -1], [3, 4, 5]])
        text = torch.zeros(6, policy.WIDTH)
        text[:, 0] = torch.arange(6)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(117)
            net = policy.Controller()
            seen = []
            net.register_forward_pre_hook(lambda _net, args: seen.extend(args[0][:, 0].tolist()))
            idx = torch.arange(n).repeat_interleave(2)
            loss = train.batch_loss(net, data, idx, text, phrases, True, True)
            loss.backward()
            self.assertEqual(set(seen[:2]), {0, 1})
            self.assertEqual(seen[2:4], [2, 2])
            self.assertEqual(len(set(seen[4:])), 2)
            self.assertLessEqual(set(seen[4:]), {3, 4, 5})
            self.assertTrue(torch.isfinite(loss))
            for param in net.parameters():
                self.assertIsNotNone(param.grad)
                self.assertTrue(torch.isfinite(param.grad).all())

    def test_packed_policy_matches_independent_score_calculation(self):
        class FakeEncoder:
            def goals(self, goals):
                return np.ones((len(goals), policy.WIDTH), dtype=np.float32)

        observations = [World(fixture(fuel=k)).observe() for k in (0, 2)]
        inputs = [("Wait", observations[0]), ("Advance", observations[1])]
        sensors = torch.tensor([policy.features(o) for o in observations], dtype=torch.float32)
        support = sensors[0:1, :197]
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(55)
            prior, net = adapter.network(709), policy.Controller()
        arrays = dict(actions=ACTIONS, center=1.5, mean=np.zeros(512, np.float32),
                      support=np.packbits(support.numpy().astype(np.uint8), axis=1))
        for prefix, model in (("prior.", prior), ("net.", net)):
            arrays.update({prefix+k: v.numpy() for k, v in model.state_dict().items()})
        archive = BytesIO()
        np.savez(archive, **arrays)
        archive.seek(0)
        with torch.random.fork_rng(devices=[]):
            deployed = policy.Policy(weights=archive, engine=FakeEncoder())
        self.assertTrue(torch.equal(support, deployed.support))
        with torch.inference_mode():
            g = torch.full((2, 512), 3.5 / np.sqrt(512), dtype=torch.float32)
            base = prior(torch.cat([g, sensors[:, :197]], 1))
            lexical = torch.from_numpy(np.stack([policy.words(goal) for goal, _ in inputs]))
            learned = net(torch.cat([lexical, sensors], 1))[0]
            delta = (sensors[:, :197] != support).sum(1)
            self.assertEqual(int(delta[0]), 0)
            self.assertGreater(int(delta[1]), 0)
            blend = torch.sigmoid((delta - 1.5) * 1.8).unsqueeze(1)
            expected = (1 - blend) * base + blend * learned
            torch.testing.assert_close(deployed.logits(inputs), expected)
            self.assertEqual([a for a, _ in deployed.decide(inputs)],
                             [ACTIONS[i] for i in expected.argmax(1)])


class CollisionTests(unittest.TestCase):
    def test_conflicting_intent_is_not_a_feature_collision(self):
        from .collisions import audit

        # Same wording, same old bits, different age to the right. A third,
        # conflicting request on the first layout has a separate exact key.
        ripe = fixture(blocks=[[1, 0, 0, "carrots[age=7]"]])
        green = fixture(blocks=[[1, 0, 0, "carrots[age=6]"]])
        goal = "Face right only if the carrots there are ripe."
        stats = audit([
            ("a", ripe, "turn", [goal], ["turnRight", "stop"], {}),
            ("b", green, "turn", [goal], ["stop"], {}),
            ("a", ripe, "guard", ["Stay still."], ["stop"], {}),
        ])
        self.assertEqual(stats["steps"], 4)
        self.assertEqual(stats["sensors"][197], dict(
            distinct_keys=3, ambiguous_keys=1, ambiguous_rows=2, minimum_disagreements=1))
        self.assertEqual(stats["sensors"][policy.NSENS], dict(
            distinct_keys=4, ambiguous_keys=0, ambiguous_rows=0, minimum_disagreements=0))
