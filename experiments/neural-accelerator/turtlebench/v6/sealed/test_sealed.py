"""Fixture unit tests only. Live scores require fresh Minecraft sessions."""
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

# Import via collect first, which establishes the standalone Docker verifier imports.
from ...mc_harbor.collect import verify_case
from ...mc_harbor.grade import final_errors, initial_errors
from ...v5.data import identifiers, norm
from ...world import ACTIONS, World, block_id, compact, verify
from .design import DATA, MANIFEST, render, seal


def snapshot(state):
    """Adapt an in-memory witness endpoint to the verifier's snapshot schema."""
    def inventory(rows):
        return [dict(slot=s, name="minecraft:" + name, count=count) for s, name, count in rows]

    stock = {(x, y, z): items for x, y, z, items in state["chests"]}
    blocks = []
    for x, y, z, name in state["blocks"]:
        items = stock.get((x, y, z), {})
        stacks = [(i, k, items[k]) for i, k in enumerate(sorted(items), 1)]
        blocks.append(dict(x=x, y=y, z=z, name="minecraft:" + block_id(name), state=name,
                           inventory=inventory(stacks)))
    entities = [dict(x=x, y=y, z=z, item="minecraft:" + name, count=count)
                for x, y, z, name, count in state["entities"]]
    return dict(pos=state["pos"], facing=state["facing"], fuel=state["fuel"], slot=state["slot"],
                inventory=inventory(state["items"]), blocks=blocks, entities=entities)


class SealedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(DATA.read_bytes())["cases"]
        cls.sites = defaultdict(list)
        for row in cls.rows:
            cls.sites[row["site"]].append(row)

    def test_regeneration_and_seal(self):
        data, manifest = render()
        self.assertEqual(data, DATA.read_bytes())
        self.assertEqual(manifest, MANIFEST.read_bytes())
        parsed = json.loads(manifest)
        self.assertEqual(sha256(data).hexdigest(), parsed["sha256"])
        keys = {norm(r["fixture"]["goal"]) for r in self.rows}
        self.assertEqual(len(keys), 120)
        self.assertEqual(parsed["prompt_hashes"], sorted(sha256(k.encode()).hexdigest() for k in keys))

    def test_cannot_replace(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data, manifest = root / DATA.name, root / MANIFEST.name
            seal(b"original", b"seal", root)
            with self.assertRaises(FileExistsError):
                seal(b"changed", b"new seal", root)
            self.assertEqual(data.read_bytes(), b"original")
            self.assertEqual(manifest.read_bytes(), b"seal")
            data.unlink()
            with self.assertRaises(FileExistsError):
                seal(b"partial", b"new seal", root)
            self.assertFalse(data.exists())

    def test_coverage_and_identical_starts(self):
        self.assertEqual(len(self.sites), 30)
        self.assertEqual(len({r["id"] for r in self.rows}), 120)
        self.assertEqual({a for r in self.rows for a in r["plan"]}, set(ACTIONS))
        self.assertNotIn("beacon-build", {r["family"] for r in self.rows})
        geometries, vectors = set(), set()
        for rows in self.sites.values():
            self.assertEqual(len(rows), 4)
            self.assertGreaterEqual(len({r["plan"][0] for r in rows}), 2)
            starts = [{k: v for k, v in r["fixture"].items() if k != "goal"} for r in rows]
            self.assertEqual(len({compact(f) for f in starts}), 1)
            g, v = identifiers(starts[0])
            self.assertEqual(len(v), 197)
            geometries.add(g)
            vectors.add(v)
        self.assertEqual(len(geometries), 30)
        self.assertEqual(len(vectors), 30)

    def test_verifier_separates_all_siblings(self):
        for row in self.rows:
            with self.subTest(case=row["id"]):
                f, plan = row["fixture"], row["plan"]
                self.assertTrue(verify(f, row["target"], plan)["success"])
                world = World(f)
                self.assertFalse(initial_errors(row, snapshot(world.state())))
                for a in plan:
                    self.assertTrue(world.step(a))
                end = snapshot(world.state())
                trace = [dict(action=a) for a in plan]
                self.assertFalse(final_errors(row, end, trace))
                self.assertIn("fuel", final_errors(row, dict(end, fuel=end["fuel"] + 1), trace))
                for other in self.sites[row["site"]]:
                    if row is not other:
                        issues = final_errors(other, end, trace)
                        self.assertTrue(set(issues) - {"fuel"}, (other["id"], issues))


if __name__ == "__main__":
    unittest.main()
