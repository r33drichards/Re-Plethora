"""Training and development checks only. No benchmarks or trained checkpoints."""
from collections import Counter
from itertools import islice
import json
import operator
import re
import unittest

import numpy as np
import torch

from ..world import DIRECTIONS, HEADINGS, World, verify
from . import corpus, net, spatial
from .train import WIDTHS, sample


def endpoint(fixture, job):
    """Compute the required state without running the teacher's action sequence."""
    state = World(fixture).state()
    operation, direction = spatial.JOBS[job].split()
    heading = HEADINGS.index(fixture["facing"])
    sides = [DIRECTIONS[(heading+i) % 4] for i in range(4)] + [(0, 1, 0), (0, -1, 0)]
    pos = sides[("front", "right", "back", "left", "above", "below").index(direction)]
    blocks = {tuple(r[:3]): r[3] for r in state["blocks"]}
    allowed = []
    if operation == "move":
        state["pos"] = list(pos)
        state["fuel"] -= 1
    elif operation == "dig":
        allowed.append(["dig", list(pos)])
        drops = {"coal_ore": "coal", "iron_ore": "raw_iron", "gold_ore": "raw_gold",
                 "copper_ore": "raw_copper", "wheat[age=7]": "wheat"}
        state["items"].append([3, drops[blocks.pop(pos)], 1])
        if pos[1] == -1:
            blocks[pos] = "air"
    else:
        allowed.append(["place", list(pos)])
        blocks[pos] = operation
        stack = next(r for r in state["items"] if r[1] == operation)
        stack[2] -= 1
        if not stack[2]:
            state["items"].remove(stack)
    state["blocks"] = [[*p, name] for p, name in sorted(blocks.items())]
    return dict(state=state, allowed=allowed)


def measured(f, field):
    """Read the operands directly from the generated fixture, independent of scene()."""
    if field.isdigit():
        return int(field)
    if field in ("first", "second"):
        amounts = {s: n for s, _, n in f["items"]}
        return amounts[1 if field == "first" else 2]
    name, facet = field.split(".")
    heading = HEADINGS.index(f["facing"])
    forward = DIRECTIONS[heading]
    right = DIRECTIONS[(heading+1) % 4]
    cells = {tuple(r[:3]): r[3] for r in f["blocks"]}
    total = 0
    for depth in (3, 4, 5):
        for offset in range(-2, 3):
            if facet == "near" and depth != 3 or facet == "far" and depth != 5:
                continue
            columns = {"left": (-2, -1), "right": (1, 2), "west_edge": (-2,),
                       "east_edge": (2,), "center": (0,)}
            if facet in columns and offset not in columns[facet]:
                continue
            pos = tuple(a*depth + b*offset for a, b in zip(forward, right, strict=True))
            total += cells.get(pos) == name
    return total


def names(field):
    if field.isdigit():
        words = "zero one two three four five six seven eight nine ten eleven twelve".split()
        return [field, words[int(field)]]
    if field in ("first", "second"):
        num = "one" if field == "first" else "two"
        return [f"the {field} stack size", f"the number of items in {field} slot",
                f"the number of items in slot {num}"]
    name, side = field.split(".")
    suffix = {"total": "", "left": " on the left", "right": " on the right",
              "center": " in the middle column", "near": " in the closest row",
              "far": " in the furthest row", "west_edge": " in the leftmost column",
              "east_edge": " in the rightmost column"}
    return ["the count of " + name.removesuffix("_block") + " blocks" + suffix[side]]


class Curriculum(unittest.TestCase):
    def test_command_tags_and_condition_language(self):
        relations = (("is greater than", "exceeds", "is more than", "is above"),
                     ("is below", "is smaller than", "is less than", "is under"),
                     ("is exactly", "equals", "is equal to", "matches"))
        directions = ({"ahead", "front", "forward"}, {"right", "rightward"},
                      {"behind", "back", "rear", "backward"}, {"left", "leftward"},
                      {"above", "overhead", "up", "upward"},
                      {"underfoot", "below", "down", "under", "downward"})
        flags = set()
        for split in ("train", "dev"):
            for group in corpus.rows(split):
                stage = group["stage"]
                first, second, rel = group["query"]
                a, b = spatial.KEYS[first], spatial.KEYS[second]
                for c in group["choices"]:
                    goal = c["goal"].lower()
                    positions, options = c["positions"], c["options"]
                    self.assertNotIn("@", goal)
                    self.assertEqual(len(positions), 1 + int(stage > 0))
                    self.assertEqual(positions, sorted(set(positions)))
                    tokens = list(re.finditer("[a-z0-9]+", goal))
                    self.assertEqual(len(tokens), len(net.tokenize(goal)))
                    for index, job in zip(positions, options, strict=True):
                        op, d = divmod(job, 6)
                        first_token = tokens[index]
                        self.assertEqual(net.tokenize(goal)[index],
                                         net.VOCAB[("dig", "move", "place")[min(2, op)]], goal)
                        span = re.split(r"[,.?]|\b(?:if|when|unless)\b", goal[first_token.end():])[0]
                        words = set(span.split())
                        self.assertTrue(directions[d] & words, goal)
                        if op >= 2:
                            self.assertIn(spatial.BUILD[op-2], {"bricks" if w == "brick" else w
                                                               for w in words}, goal)
                    prefix = goal[:tokens[positions[0]].start()]
                    inverted = "unless" in goal or "if false," in prefix or "if not," in prefix
                    self.assertEqual(c["inverted"], int(inverted), goal)
                    flags.add((stage, c["inverted"]))
                    if stage:
                        self.assertTrue(any(f"{x} {word} {y}" in goal
                                            for x in names(a) for word in relations[rel]
                                            for y in names(b)), goal)
        self.assertEqual(flags, {(0, 0), (1, 0), (2, 0), (2, 1)})

    def test_all_teachers_and_counterfactual_worlds(self):
        for split in ("train", "dev"):
            counts = Counter()
            for group in corpus.rows(split):
                stage, worlds = group["stage"], group["worlds"]
                counts[stage] += 1
                self.assertEqual(len(worlds), 1 + int(stage > 0))
                self.assertEqual(len(group["choices"]), 4)
                if stage:
                    x, y = worlds
                    keys = [k for k in x if x[k] != y[k]]
                    self.assertIn(keys, (["items"], ["blocks"]))
                    changed = [(p, q) for p, q in zip(x[keys[0]], y[keys[0]], strict=True) if p != q]
                    self.assertEqual(len(changed), 1)
                    self.assertEqual(changed[0][0][:-1], changed[0][1][:-1])
                for i, f in enumerate(worlds):
                    positive = True
                    if stage:
                        left, right, relation = group["query"]
                        numbers = [measured(f, spatial.KEYS[j]) for j in (left, right)]
                        _, facts = spatial.scene(World(f).observe())
                        self.assertEqual(facts[[left, right]].tolist(), numbers)
                        positive = (operator.gt, operator.lt, operator.eq)[relation](*numbers)
                        self.assertEqual(positive, i == 0)
                    jobs = set()
                    for c in group["choices"]:
                        branch = int(positive == bool(c["inverted"]))
                        job = c["options"][branch]
                        jobs.add(job)
                        plan = c["plans"][i]
                        self.assertEqual(plan, corpus.teacher(f, job))
                        target = endpoint(f, job)
                        self.assertTrue(verify(f, target, plan)["success"], (group["site"], job))
                        if stage:
                            wrong = verify(f, target, c["plans"][1-i])
                            self.assertTrue(wrong["legal"] and wrong["stopped"] and not wrong["errors"])
                            self.assertFalse(wrong["success"])
                    # Mixed prompts invert separately. On a four-job cycle,
                    # adjacent requests can then select the same endpoint.
                    # Each job still occurs twice across both sides together.
                    self.assertGreaterEqual(len(jobs), 2 if stage == 2 else 4)
                coverage = Counter(j for c in group["choices"] for j in c["options"])
                self.assertEqual(len(coverage), 4)
                self.assertEqual(set(coverage.values()), {len(worlds)})
            self.assertEqual([counts[i] for i in range(3)], list(corpus.COUNT[split]))

    def test_unauthorized_edits_that_leave_no_trace_in_final_state(self):
        # A spare block can be placed and mined again in the synthetic build world.
        row = next(r for r in corpus.rows("train") if r["stage"] == 0 and r["domain"] == "build"
                   and r["worlds"][0]["items"][0][1] == "bricks")
        f = row["worlds"][0]
        c = next(q for q in row["choices"] if q["options"][0] % 6 != 0)
        plan = c["plans"][0]
        target = endpoint(f, c["options"][0])
        self.assertFalse(verify(f, target, plan[:-1])["success"])
        self.assertTrue(verify(f, target, ["turnRight", "turnLeft"] + plan)["success"])
        result = verify(f, target, ["place", "dig"] + plan)
        self.assertEqual(result["diff"], [])
        self.assertTrue(result["legal"] and result["stopped"] and result["unauthorized_edit"])
        self.assertFalse(result["success"])


class SpatialInputs(unittest.TestCase):
    def test_lossless_wire_and_object_channels(self):
        seen = set()
        for group in islice(corpus.rows("dev"), 40):
            obs = World(group["worlds"][0]).observe()
            self.assertEqual(json.loads(bytes(spatial.features(obs))), obs)
            tokens, facts = spatial.scene(obs)
            labels = dict(zip(spatial.KEYS, facts, strict=True))
            self.assertEqual(labels["fuel"], obs["fuel"])
            self.assertEqual(labels["loose"], sum(obj[-1] for obj in obs["entities"]))
            self.assertEqual(labels["inventory"], sum(obj[-1] for obj in obs["items"]))
            objects = [(0, x, y, z, m, 1, 0) for x, y, z, m in obs["blocks"]]
            objects += [(1, x, y, z, m, n, 0) for x, y, z, m, n in obs["entities"]]
            objects += [(2, 0, 0, 0, m, n, s) for s, m, n in obs["items"]]
            objects.append((3, 0, -1, 0, obs["floor"], 1, 0))
            self.assertEqual(tokens.shape, (len(objects), spatial.WIDTH))
            for token, (kind, x, y, z, m, n, s) in zip(tokens, objects, strict=True):
                seen.add(kind)
                self.assertEqual(token[:4].tolist(), [int(j == kind) for j in range(4)])
                f, r = {"north": (-z, x), "east": (x, z), "south": (z, -x),
                        "west": (-x, -z)}[obs["facing"]]
                age = 1 if m == "wheat[age=7]" else 0
                np.testing.assert_allclose(token[4:13],
                    [x/12, y/6, z/12, f/12, y/6, r/12, n/16, s/16, age])
                self.assertEqual(token[13:-4].tolist(), [int(k == m.split("[")[0]) for k in spatial.MATS])
        self.assertEqual(seen, {0, 1, 2, 3})

    def test_committed_job_uses_initial_heading_through_turns(self):
        row = next(r for r in corpus.rows("dev") if r["domain"] == "walk")
        f = row["worlds"][0]
        c = next(q for q in row["choices"] if q["options"] == [spatial.JOBS.index("move right")])
        w = World(f)
        opening = w.observe()
        for step, action in enumerate(c["plans"][0]):
            v = spatial.commit_state(c["options"][0], opening, w.observe())
            self.assertEqual(v.shape, (spatial.STATE,))
            self.assertEqual(v[:6].tolist(), [0, 1, 0, 0, 0, 0])
            self.assertEqual(v[6:12].tolist(), [0, 1, 0, 0, 0, 0])
            self.assertEqual(v[12:16].argmax(), int(step in (1, 2)))
            start = 18 + len(spatial.MOVES)
            self.assertEqual(v[start:start+4].tolist(), [0, 0, int(step >= 2), int(step >= 2)])
            self.assertTrue(w.step(action))


class Network(unittest.TestCase):
    @torch.no_grad()
    def test_batch_padding_and_scene_order_do_not_change_decisions(self):
        goals = [c["goal"] for row in islice(corpus.rows("train"), 50) for c in row["choices"]]
        short, long = min(goals, key=len), max(goals, key=len)
        ids = net.language([short])
        batch = net.language([short, long])
        n = ids.size(1)
        self.assertLess(n, batch.size(1))
        scenes = [spatial.scene(World(row["worlds"][0]).observe())
                  for row in islice(corpus.rows("dev"), 30)]
        small, large = min(scenes, key=lambda x: len(x[0])), max(scenes, key=lambda x: len(x[0]))
        length = len(small[0])
        self.assertLess(length, len(large[0]))
        packed = net.sensors([small])
        padded = net.sensors([(small[0][::-1], small[1]), large])
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(8122)
            for width in WIDTHS:
                model = net.Decision(width).eval()
                single, together = model.parse(ids), model.parse(batch)
                for key, values in single.items():
                    other = together[key][:1]
                    if key in ("direction", "verb"):
                        other = other[:, :n]
                    torch.testing.assert_close(values, other, atol=1e-6, rtol=1e-5)
                z, tests, weights = model.reason(single, *packed)
                zb, tb, wb = model.reason(together, *padded)
                torch.testing.assert_close(z, zb[:1])
                torch.testing.assert_close(tests, tb[:1])
                torch.testing.assert_close(weights[0], wb[0, :length].flip(0))
                self.assertEqual(wb[0, length:].abs().sum().item(), 0.0)
                torch.testing.assert_close(wb.sum(1), torch.ones(2))

    def test_classify_uses_span_order_and_correct_sign(self):
        row = next(r for r in corpus.rows("dev") if r["stage"] == 2)
        prompt = row["choices"][0]
        ids = net.language([prompt["goal"]]*4)
        shape = (*ids.shape, 7)
        verb = torch.zeros(shape)
        direction = torch.zeros(*ids.shape, 6)
        for i, (position, job) in enumerate(zip(prompt["positions"], prompt["options"], strict=True)):
            op, side = divmod(job, 6)
            verb[:, position, op+1] = i+10
            direction[:, position, side] = 12
        parts = dict(verb=verb, direction=direction,
                     route=torch.tensor([[0., 0., 10.], [0., 0., 10.], [0., 10., 0.], [0., 1., 0.]]))
        route, jobs, alternatives, branch = net.classify(parts, torch.tensor([2., -2., -2., 2.]), ids)
        self.assertEqual(route.tolist(), [2, 2, 1, 0])
        self.assertEqual(branch.tolist(), [0, 1, 0, 0])
        self.assertEqual(alternatives[:2].tolist(), [prompt["options"]]*2)
        self.assertEqual(jobs[:2].tolist(), prompt["options"])
        self.assertEqual(jobs[2].item(), prompt["options"][1])

    def test_curriculum_batches_keep_both_members(self):
        groups = [torch.arange(100*i, 100*i+100) for i in range(4)]
        rng = torch.Generator().manual_seed(132)
        for stage in range(3):
            batch = sample(groups, stage, rng)
            self.assertEqual(set((batch//100).tolist()), set(range(stage+2)))
            counts = Counter(batch.tolist())
            for index, n in counts.items():
                if index >= 200:
                    self.assertEqual(counts[index ^ 1], n)


if __name__ == "__main__":
    unittest.main()
