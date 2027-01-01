"""Offline blind-suite integrity tests. No policy inference or trial results."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ...mc_harbor.collect import verify_case  # Set up the standalone grader imports.
from ...mc_harbor.grade import final_errors, initial_errors
from ...v5.data import identifiers, norm, read
from ...v6.sealed.test_sealed import snapshot
from ...v8.corpus import teacher
from ...v8.spatial import JOBS, scene
from ...world import World, compact, verify
from .design import DATA, MANIFEST, digest, render, seal
from .verifier import predicate, satisfies


class BlindContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = read(DATA)["cases"]
        cls.sites = defaultdict(list)
        cls.twins = defaultdict(list)
        for c in cls.cases:
            cls.sites[c["site"]].append(c)
            cls.twins[c["pair"],c["slot"]].append(c)

    def test_byte_seal_and_fingerprints(self):
        data, manifest = render()
        self.assertEqual(data, DATA.read_bytes())
        self.assertEqual(manifest, MANIFEST.read_bytes())
        meta = read(MANIFEST)
        self.assertEqual(meta["sha256"], digest(data))
        keys = [norm(c["fixture"]["goal"]) for c in self.cases]
        self.assertEqual(len(set(keys)),48)
        self.assertEqual(set(Counter(keys).values()), {2})
        self.assertEqual(meta["prompt_hashes"],sorted(digest(k.encode()) for k in set(keys)))
        signatures = [identifiers(c["fixture"]) for c in self.cases]
        self.assertEqual(meta["geometry_hashes"],
                         sorted({digest(compact(g).encode()) for g,_ in signatures}))
        self.assertEqual(meta["vector_hashes"],sorted({digest(v) for _,v in signatures}))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            seal(b"original", b"manifest", root)
            with self.assertRaises(FileExistsError):
                seal(b"new", b"new", root)
            (root/MANIFEST.name).unlink()
            with self.assertRaises(FileExistsError):
                seal(b"replacement", b"new", root)
            self.assertEqual((root/DATA.name).read_bytes(), b"original")
            self.assertFalse((root/MANIFEST.name).exists())

    def test_no_overlap_with_new_expression_training(self):
        # This corpus was created independently of the seal. Never run the
        # language generator or feed it the benchmark's text from this test.
        path = DATA.parent.parent/"expressions.jsonl.gz"
        with gzip.open(path) as src:
            hashes = {digest(norm(row["goal"]).encode()) for row in map(json.loads,src)}
        self.assertTrue(hashes)
        self.assertFalse(hashes.intersection(read(MANIFEST)["prompt_hashes"]))

    def test_balanced_coverage_and_job_alignment(self):
        self.assertEqual(len(self.cases),96)
        self.assertEqual(len({c["id"] for c in self.cases}),96)
        self.assertEqual(len(self.sites),24)
        self.assertEqual(len(self.twins),48)
        self.assertEqual(len({c["pair"] for c in self.cases}),12)
        self.assertEqual(len({c["rule"] for c in self.cases}),12)
        self.assertEqual(Counter(c["group"] for c in self.cases),
                         {"simple":32,"spatial":32,"composed":32})
        self.assertEqual(Counter(c["family"] for c in self.cases),
                         {"sample":32,"dispatch":32,"panel":32})
        self.assertEqual(set(Counter((c["rule"],c["novel"],c["truth"]) for c in self.cases).values()),{2})
        seen = set()
        for site,rows in self.sites.items():
            self.assertEqual(len(rows),4)
            self.assertEqual({c["slot"] for c in rows},{1,2,3,4})
            self.assertEqual(len({c["job"] for c in rows}),4)
            self.assertEqual({c["job"] for c in rows},{c["other"] for c in rows})
            initial = {compact(World(c["fixture"]).observe()) for c in rows}
            self.assertEqual(len(initial),1)
            seen.update(initial)
            for c in rows:
                self.assertEqual(set(c["fixture"]),{"blocks","drops","items","facing","fuel","budget","goal"})
                self.assertEqual(c["alternatives"][int(not c["truth"])],c["job"])
                self.assertEqual(c["alternatives"][int(c["truth"])],c["other"])
                self.assertIn(JOBS[c["job"]].split()[0],("move","dig","glass","bricks"))
                self.assertEqual(teacher(c["fixture"],c["job"]),c["plan"])
        self.assertEqual(len(seen),24)
        # Within each pair the same four jobs occur once in each wording class.
        balanced = Counter((c["pair"],c["novel"],c["job"]) for c in self.cases)
        self.assertEqual(set(balanced.values()), {1})

    def test_one_change_and_opposite_answers(self):
        for left,right in self.twins.values():
            self.assertNotEqual(left["truth"],right["truth"])
            self.assertNotEqual(left["site"],right["site"])
            self.assertNotEqual(left["plan"][0],right["plan"][0])
            for k in ("group","family","rule","novel","alternatives"):
                self.assertEqual(left[k],right[k])
            self.assertEqual(left["fixture"]["goal"],right["fixture"]["goal"])
            x,y = [World(c["fixture"]).observe() for c in (left,right)]
            delta = [key for key in x if x[key]!=y[key]]
            self.assertIn(delta, (["items"],["blocks"]))
            a,b = x[delta[0]],y[delta[0]]
            edits = [(u,v) for u,v in zip(a,b,strict=True) if u!=v]
            self.assertEqual(len(edits),1)
            u,v = edits[0]
            self.assertEqual(u[:-1],v[:-1])
            self.assertTrue((scene(x)[1] != scene(y)[1]).any())
            for c,twin in ((left,right),(right,left)):
                self.assertEqual(c["job"],twin["other"])
                self.assertEqual(c["other"],twin["job"])
                wrong = verify(c["fixture"],c["target"],twin["plan"])
                self.assertTrue(wrong["legal"] and wrong["stopped"] and not wrong["errors"])
                self.assertFalse(wrong["success"])
                obs = World(c["fixture"]).observe()
                self.assertFalse(satisfies(c["rule"],c["group"],c["alternatives"],obs,wrong["end"]))

    def test_all_witnesses_and_wrong_siblings(self):
        for c in self.cases:
            with self.subTest(case=c["id"]):
                f, target, plan = c["fixture"],c["target"],c["plan"]
                self.assertTrue(verify(f,target,plan)["success"])
                self.assertFalse(verify(f,target,plan[:-1])["success"])
                w = World(f)
                self.assertFalse(initial_errors(c,snapshot(w.state())))
                obs = w.observe()
                self.assertIs(predicate(c["rule"],obs),c["truth"])
                for action in plan:
                    self.assertTrue(w.step(action))
                end = snapshot(w.state())
                trace = [dict(action=a) for a in plan]
                for other in self.sites[c["site"]]:
                    self.assertEqual(satisfies(other["rule"],other["group"],other["alternatives"],
                                               obs,w.state()),other is c)
                    errors = final_errors(other,end,trace)
                    if other is c:
                        self.assertFalse(errors)
                    else:
                        self.assertTrue(set(errors)-{"fuel"})


if __name__ == "__main__":
    unittest.main()
