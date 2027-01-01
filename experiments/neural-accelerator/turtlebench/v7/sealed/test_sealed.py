"""Checks of the sealed input contracts. Actual performance requires Minecraft."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ...mc_harbor.collect import verify_case  # Establish the standalone verifier's imports.
from ...mc_harbor.grade import final_errors, initial_errors
from ...v5.data import identifiers, norm
from ...v6.sealed.test_sealed import snapshot
from ...world import World, compact, verify
from .design import DATA, MANIFEST, digest, render, seal
from .verifier import predicate, satisfies


class SealedRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(DATA.read_bytes())["cases"]
        cls.sites = defaultdict(list)
        cls.pairs = defaultdict(list)
        for row in cls.rows:
            cls.sites[row["site"]].append(row)
            cls.pairs[(row["pair"], row["slot"])].append(row)

    def test_exclusive_file_creation(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            seal(b"a", b"b", root)
            with self.assertRaises(FileExistsError):
                seal(b"replacement", b"b", root)
            (root / MANIFEST.name).unlink()
            with self.assertRaises(FileExistsError):
                seal(b"replacement", b"b", root)
            self.assertEqual((root / DATA.name).read_bytes(), b"a")
            self.assertFalse((root / MANIFEST.name).exists())

    def test_seal(self):
        data, manifest = render()
        self.assertEqual(data, DATA.read_bytes())
        self.assertEqual(manifest, MANIFEST.read_bytes())
        record = json.loads(manifest)
        self.assertEqual(digest(data), record["sha256"])
        keys = {norm(r["fixture"]["goal"]) for r in self.rows}
        self.assertEqual(len(keys), 160)
        self.assertEqual(record["prompt_hashes"], sorted(digest(k.encode()) for k in keys))
        signatures = [identifiers(r["fixture"]) for r in self.rows]
        self.assertEqual(record["geometry_hashes"],
                         sorted({digest(compact(g).encode()) for g, _ in signatures}))
        self.assertEqual(record["vector_hashes"], sorted({digest(v) for _, v in signatures}))

    def test_coverage(self):
        self.assertEqual(len(self.sites), 40)
        self.assertEqual(len({r["id"] for r in self.rows}), 160)
        self.assertEqual(len({r["rule"] for r in self.rows}), 10)
        self.assertEqual(len({r["group"] for r in self.rows}), 4)
        self.assertEqual(set(Counter((r["rule"], r["truth"]) for r in self.rows).values()), {8})
        self.assertEqual(set(Counter(r["group"] for r in self.rows).values()), {40})
        unique = set()
        for rows in self.sites.values():
            self.assertEqual(len(rows), 4)
            self.assertGreaterEqual(len({r["plan"][0] for r in rows}), 2)
            self.assertEqual(len({r["rule"] for r in rows}), 1)
            observations = {compact(World(r["fixture"]).observe()) for r in rows}
            self.assertEqual(len(observations), 1)
            unique.update(observations)
        self.assertEqual(len(unique), 40)

    def test_every_branch_changes_the_answer(self):
        self.assertEqual(len(self.pairs), 80)
        for matched in self.pairs.values():
            self.assertEqual(len(matched), 2)
            for row, twin in (matched, reversed(matched)):
                with self.subTest(case=row["id"]):
                    for k in ("family","rule","group","alternatives"):
                        self.assertEqual(row[k], twin[k])
                    self.assertNotEqual(row["truth"], twin["truth"])
                    self.assertNotEqual(row["plan"], twin["plan"])
                    f = row["fixture"]
                    # Use this request, this state and the other state's witness.
                    # It must remain executable yet violate the current contract.
                    result = verify(f, row["target"], twin["plan"])
                    self.assertTrue(result["legal"] and result["stopped"] and not result["errors"])
                    self.assertFalse(result["success"])
                    self.assertFalse(satisfies(row["rule"], row["group"], row["alternatives"],
                                               World(f).observe(), result["end"]))

    def test_final_grader_and_all_crossed_requests(self):
        for row in self.rows:
            with self.subTest(case=row["id"]):
                f, plan = row["fixture"], row["plan"]
                self.assertTrue(verify(f, row["target"], plan)["success"])
                w = World(f)
                obs = w.observe()
                self.assertFalse(initial_errors(row, snapshot(w.state())))
                self.assertEqual(predicate(row["rule"], obs), row["truth"])
                for a in plan:
                    self.assertTrue(w.step(a))
                end = snapshot(w.state())
                trace = [dict(action=a) for a in plan]
                for other in self.sites[row["site"]]:
                    same = row is other
                    self.assertEqual(satisfies(other["rule"], other["group"], other["alternatives"],
                                               obs, w.state()), same)
                    errors = final_errors(other, end, trace)
                    if same:
                        self.assertFalse(errors)
                    else:
                        self.assertTrue(set(errors)-{"fuel"})


if __name__ == "__main__":
    unittest.main()
