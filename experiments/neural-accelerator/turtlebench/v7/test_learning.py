"""Regression tests on synthetic prompts, in-memory caches and the frozen parent weights."""
from io import BytesIO
import unittest
from unittest.mock import patch

import numpy as np
import torch

from .. import adapter
from ..v6 import policy as parent
from ..world import ACTIONS, World
from . import common, grpo, jobs, policy, prepare, train


def fixture():
    return dict(facing="east", fuel=4, budget=2, drops=[],
                blocks=[[1, 0, 0, "iron_ore"], [3, 0, 0, "wheat[age=7]"],
                        [2, 1, 0, "glass"], [0, -1, 0, "chest"]],
                items=[[2, "charcoal", 3]])


class Encoder:
    """Supply a deterministic 512-vector per goal without a model download."""
    def goals(self, goals):
        return np.stack([np.roll(np.linspace(-1, 1, parent.WIDTH, dtype=np.float32),
                                 sum(g.encode()) % parent.WIDTH) for g in goals])


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(torch.random.fork_rng(devices=[]))
        torch.manual_seed(7017)

    def test_inputs_preserve_v6_and_distinguish_new_facts(self):
        obs = World(fixture()).observe()
        bits = policy.features(obs)
        self.assertEqual(bits[:parent.NSENS], parent.features(obs))
        self.assertEqual(len(bits), 530)
        self.assertLessEqual(set(bits), {0, 1})
        # Third cell forward changes crop maturity. Only the new ray sees it.
        crop = next(block for block in obs["blocks"] if block[:3] == [3, 0, 0])
        crop[-1] = "wheat[age=3]"
        after = policy.features(obs)
        self.assertEqual(bits[:parent.NSENS], after[:parent.NSENS])
        self.assertEqual(sum(a != b for a, b in zip(bits, after)), 1)
        # Relative rays rotate with the turtle.
        obs["facing"] = "north"
        side = policy.features(obs)
        crop[-1] = "wheat[age=7]"
        self.assertEqual(side, policy.features(obs))
        goal = "Dig two blocks"
        lex = policy.text(goal)
        self.assertEqual(lex.shape, (policy.NTEXT,))
        np.testing.assert_array_equal(lex[:parent.WIDTH], parent.words(goal))
        np.testing.assert_array_equal(lex[parent.WIDTH:],
                                      policy.text("Mine 2 blocks.")[parent.WIDTH:])
        self.assertFalse(np.array_equal(lex, policy.text("Dig three blocks")))

    def test_zero_extension_equals_v6_and_freezes_the_prior(self):
        with patch.object(adapter, "TactEngine", return_value=Encoder()):
            agent = common.Agent()
        obs = World(fixture()).observe()
        goals = ["Mine the block", "Wait here"]
        tact = torch.from_numpy(agent.model.encode(goals))
        lex = torch.from_numpy(np.stack([policy.text(g) for g in goals]))
        state = torch.tensor([policy.features(obs)]*2, dtype=torch.float32)
        self.assertTrue(agent.extension(lex, state).eq(0).all())
        old = agent.model.logits([(g, obs) for g in goals])
        new = agent.forward(tact, lex, state)[0]
        torch.testing.assert_close(new, old, rtol=0, atol=0)
        new[:, 0].sum().backward()
        optimized = {id(p) for p in agent.parameters}
        for module in (agent.model.head, agent.model.net.pending):
            for p in module.parameters():
                self.assertFalse(p.requires_grad)
                self.assertIsNone(p.grad)
                self.assertNotIn(id(p), optimized)
        self.assertIn(id(agent.extension.readout.weight), optimized)
        self.assertGreater(agent.extension.readout.weight.grad.abs().sum().item(), 0)

    def test_sft_cache_and_saved_agent_match_live_prediction(self):
        # Capture the actual SFT rows without touching a training cache.
        f = fixture()
        goal = "Mine the front block"
        choice = dict(rule="sample", family="extraction", goal=goal,
                      rewrites=["Take the ore"], plan=["dig", "stop"])
        with patch.object(prepare.np, "savez") as save, patch("pathlib.Path.write_text"):
            prepare.sft("rules", [("mine", f, choice, "train")])
        data = save.call_args.kwargs
        world = World(f)
        first = world.observe()
        self.assertTrue(world.step("dig"))
        last = world.observe()
        self.assertEqual(data["y"], [ACTIONS.index(a) for a in choice["plan"]])
        np.testing.assert_array_equal(data["x"], [policy.features(first), policy.features(last)])

        with patch.object(adapter, "TactEngine", return_value=Encoder()):
            agent = common.Agent()
        # Ensure runtime would disagree with the trainer if it ignored either branch.
        with torch.no_grad():
            agent.extension.readout.weight.normal_(std=.05)
            agent.model.net.choice.bias.add_(.3)
        goals = [goal, choice["rewrites"][0]]
        vectors = agent.model.encode(goals)
        with patch.object(common.np, "load") as load:
            load.return_value.__enter__.return_value = dict(names=np.asarray(goals), tact=vectors)
            vocab = common.Vocabulary()
        scores = vocab.run(agent, vocab.encode(goals), torch.from_numpy(data["x"]).float())[0]
        blob = BytesIO()
        agent.save(blob)
        # Both the V6 and V7 constructors open the same archive by filename.
        load_archive = np.load
        with patch.object(policy.np, "load", side_effect=lambda *a, **kw:
                          load_archive(BytesIO(blob.getvalue()), **kw)):
            runtime = policy.Policy(engine=Encoder())
        torch.testing.assert_close(runtime.logits(list(zip(goals, [first, last]))), scores,
                                   rtol=0, atol=0)
        for goal, obs, expected, row in zip(goals, [first, last], scores, data["x"], strict=True):
            action, confidence, extra = jobs.predict("v7", runtime, goal, obs)
            self.assertEqual(action, ACTIONS[expected.argmax().item()])
            self.assertAlmostEqual(confidence, expected.softmax(0).max().item(), places=5)
            np.testing.assert_array_equal(extra["features"], row)
            torch.testing.assert_close(torch.tensor(extra["scores"]), expected, rtol=2e-5, atol=2e-5)

    def test_replay_strata(self):
        table = train.Table.__new__(train.Table)
        table.weights = list(torch.eye(3))
        sampled = table.sample(640)
        self.assertEqual(torch.bincount(sampled).tolist(), [352, 192, 96])


class OutcomeLearningTests(unittest.TestCase):
    def test_advantages_are_local_and_uniform_groups_zero(self):
        k = grpo.DRAWS
        rewards = torch.zeros(4, k)
        rewards[1] = 1
        rewards[2, 0] = 1
        rewards[3, ::2] = 1
        out = grpo.advantages(rewards.flatten()).reshape_as(rewards)
        self.assertTrue(torch.isfinite(out).all())
        self.assertTrue(out[:2].eq(0).all())
        torch.testing.assert_close(out[2:].mean(1), torch.zeros(2))
        torch.testing.assert_close(out[2:].square().mean(1), torch.ones(2))
        self.assertAlmostEqual(out[2, 0].item(), (k-1)**.5, places=5)
        torch.testing.assert_close(out[3], 2*rewards[3]-1)

    def test_temperature_ratio_and_directional_clipping(self):
        actions = torch.tensor([0, 1, 0, 1])
        scores = torch.tensor([[0., 1.]]*4, dtype=torch.float64, requires_grad=True)
        normalized = (scores.detach()/grpo.TEMPERATURE).softmax(1)
        logp = normalized[torch.arange(4), actions].log()
        torch.testing.assert_close(grpo.categorical(scores, actions), logp)
        ratio = torch.tensor([1.4, .6, .6, 1.6], dtype=scores.dtype)
        batch = dict(action=actions, log_old=logp-ratio.log(),
                     advantage=torch.tensor([1., -1., 1., -1.]),
                     weight=torch.tensor([1., 1., .5, .5]), sequences=3)
        loss = grpo.objective(scores, batch)
        self.assertAlmostEqual(loss.item(), -((1+grpo.CLIP)-(1-grpo.CLIP)+.3-.8)/3)
        loss.backward()
        # Only overly large *improvements* on each side should be clipped.
        self.assertTrue(scores.grad[:2].eq(0).all())
        self.assertLess(scores.grad[2, 0].item(), 0)
        self.assertGreater(scores.grad[3, 1].item(), 0)

    def test_rollout_grouping_terminal_rewards_and_sequence_weights(self):
        # Two goals on identical worlds. The first needs a dig then stop,
        # the second needs no action. Include invalid, failed and timed-out attempts.
        class Constant:
            def encode(self, prompts):
                return torch.arange(len(prompts))

            def run(self, agent, ids, bits):
                return (torch.zeros(len(ids), len(ACTIONS)),)

        f = fixture()
        def prompt(required):
            c = dict(rule="sample", args=dict(above=False, required=required))
            return "site", f, c, "Collect "+required
        n = grpo.DRAWS
        self.assertEqual(n % 4, 0)
        def picks(names):
            return torch.tensor([ACTIONS.index(a) for a in names])[:, None]
        first = picks(["dig", "stop", "digDown", "turnRight"]*(n//4)+["stop"]*n)
        second = picks(["stop", "turnRight"]*(n//4))
        with patch.object(torch, "multinomial", side_effect=[first, second]):
            batch, logs, stats = grpo.collect(None, Constant(), [prompt("iron_ore"), prompt("stone")])
        self.assertEqual(logs[0]["outcomes"], ["pass", "wrong_stop", "invalid", "limit"]*(n//4))
        self.assertEqual(logs[1]["outcomes"], ["pass"]*n)
        self.assertEqual(stats["mixed"], 1)
        self.assertEqual(stats["reward"], .625)
        self.assertEqual(batch["sequences"], 2*n)
        self.assertEqual(batch["ids"].tolist(), [0]*n+[1]*n+[0]*(n//2))
        self.assertEqual(batch["weight"].tolist(), [.5, 1, 1, .5]*(n//4)+[1]*n+[.5]*(n//2))
        self.assertEqual(batch["weight"].sum().item(), 2*n)
        self.assertTrue(batch["advantage"][n:2*n].eq(0).all())
        torch.testing.assert_close(batch["advantage"][2*n:], batch["advantage"][:n].view(-1,4)[:,[0,3]].flatten())
        self.assertGreater(batch["advantage"][0].item(), 0)
        self.assertLess(batch["advantage"][3].item(), 0)
        self.assertEqual(len(batch["bits"]), stats["sampled_commands_including_stop"])
        self.assertTrue(batch["bits"][:2*n].eq(batch["bits"][0]).all())


if __name__ == "__main__":
    unittest.main()
