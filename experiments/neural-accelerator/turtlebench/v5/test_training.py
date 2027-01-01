"""Safety, grouping and leakage tests for the training-only code."""

import unittest

import torch

from ..world import World, ACTIONS
from .data import endpoint, exclusions, identifiers, norm, reader, read
from .prepare import DATA, permitted
from .train import invalid_cost


def valid(fuel=10, items=(), blocks=(), drops=()):
    w = World(dict(fuel=fuel, items=items, blocks=blocks, facing="north", drops=drops))
    return {a for a, ok in zip(ACTIONS, permitted(w), strict=True) if ok}


class TrainTest(unittest.TestCase):
    def test_preconditions(self):
        blocked = valid(0, [(1, "gold_block", 8)], [(0, 0, -1, "bedrock")])
        self.assertFalse({"forward","back","up","down","dig","refuel","place","suck"} & blocked)
        self.assertTrue({"select2","stop","turnRight","placeUp"} <= blocked)
        self.assertIn("refuel", valid(0, [(1, "coal", 2)]))
        self.assertNotIn("refuel", valid(1, [(2, "coal", 1)]))
        self.assertIn("suck", valid(drops=[(0, 0, -1, "apple", 1)]))
        self.assertIn("dropDown", valid(items=[(1, "apple", 1)], blocks=[(0,-1,0,"chest")]))
        self.assertNotIn("place", valid(items=[(1, "wheat_seeds", 1)]))
        self.assertIn("place", valid(items=[(1, "wheat_seeds", 1)], blocks=[(0,-1,-1,"farmland")]))

    def test_probability_penalty(self):
        s = torch.tensor([[1.,2.,3.]], requires_grad=True)
        allowed = torch.tensor([[True,True,False]])
        loss = invalid_cost(s, allowed)
        self.assertTrue(torch.allclose(loss, -s.softmax(1)[0,:2].sum().log().reshape(1)))
        loss.sum().backward()
        self.assertGreater(s.grad[0,2].item(), 0.)
        self.assertTrue((s.grad[0,:2]<0).all())
        self.assertEqual(invalid_cost(s, torch.ones_like(allowed)).item(), 0.)

    def test_holdout(self):
        (reserved_geo,reserved_bits), reserved_words, legacy = exclusions()
        train_words = set()
        manifest = read(DATA/"manifest.json")["splits"]
        for split in ("train", "validation"):
            geos, bits, ids = set(), set(), set()
            fresh_text = 0
            for group in reader(DATA/(split+".jsonl")):
                f = group["fixture"]
                geom, vec = identifiers(f)
                geos.add(geom)
                bits.add(vec)
                self.assertNotIn(group["site"], ids)
                ids.add(group["site"])
                rows = group["choices"]
                self.assertGreaterEqual(len(rows), 4)
                self.assertGreaterEqual(len({c["plan"][0] for c in rows}), 2)
                self.assertEqual(len({endpoint(f,c["family"],c["plan"]) for c in rows}),len(rows))
                for c in rows:
                    text = norm(c["goal"])
                    self.assertNotIn(text, reserved_words)
                    if split == "train":
                        train_words.add(text)
                    elif text not in train_words:
                        fresh_text += 1
            self.assertTrue(geos.isdisjoint(reserved_geo))
            self.assertTrue(bits.isdisjoint(reserved_bits))
            self.assertEqual(len(ids),manifest[split]["sites"])
            if split == "train":
                reserved_geo.update(geos | legacy[0])
                reserved_bits.update(bits | legacy[1])
            else:
                self.assertEqual(fresh_text, manifest[split]["unseen_text"])
                self.assertGreater(fresh_text,0)


if __name__ == "__main__":
    unittest.main()
