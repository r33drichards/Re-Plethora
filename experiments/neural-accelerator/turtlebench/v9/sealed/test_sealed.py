"""Read-only integrity tests. No policy construction, training or live results."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from ...mc_harbor.collect import verify_case  # Set up standalone grader imports.
from ...mc_harbor.grade import initial_errors, final_errors
from ...v5.data import identifiers, norm, read
from ...v6.sealed.test_sealed import snapshot
from ...v8.corpus import teacher
from ...v8.spatial import JOBS, KEYS, scene
from ...v8.test_curriculum import endpoint, measured
from ...world import World, compact, verify
from .audit import audit, PINNED
from .design import DATA, MANIFEST, digest, render, seal
from .verifier import predicate, satisfies


def decode_clause(text):
    """Recover the branch and action from one sentence without the author templates."""
    label,action = re.split(r", | means ",text.lower())
    if label in ("if true","for yes","if it holds","for a positive result",
                 "if so","a yes","when the claim is true","if the answer is yes"):
        positive = True
    elif label in ("if false","for no","if it fails","for a negative result",
                   "if not","a no","when the claim is false","if the answer is no"):
        positive = False
    else:
        raise ValueError(label)
    verb = action.split()[0]
    if verb in ("move","travel"):
        op = "move"
    elif verb in ("mine","dig","extract"):
        op = "dig"
    elif verb in ("place","install","put"):
        op = {"brick":"bricks", "glass":"glass"}[action.split()[2]]
    else:
        raise ValueError(verb)
    directions = dict(front="ahead front forward", right="right", left="left",
                      back="back backward behind rear", above="above overhead",
                      below="below underfoot")
    side, = [d for d,terms in directions.items() if set(terms.split()) & set(action.split())]
    return positive,JOBS.index(op+" "+side)


def clauses(row):
    return re.split(r"[.?] ",row["fixture"]["goal"])


class OrderContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read(DATA)["cases"]
        cls.sites = defaultdict(list)
        cls.twins = defaultdict(list)
        cls.assignments = defaultdict(list)
        for row in cls.rows:
            cls.sites[row["site"]].append(row)
            cls.twins[row["pair"],row["slot"]].append(row)
            cls.assignments[row["pair"],row["assignment"]].append(row)

    def test_integrity(self):
        data,manifest = render()
        self.assertEqual(data,DATA.read_bytes())
        self.assertEqual(manifest,MANIFEST.read_bytes())
        self.assertEqual(digest(manifest),PINNED["sealed/manifest.json"])
        meta = json.loads(manifest)
        self.assertEqual(meta["sha256"],digest(data))
        keys = Counter(norm(r["fixture"]["goal"]) for r in self.rows)
        self.assertEqual(len(keys),128)
        self.assertEqual(set(keys.values()),{2})
        self.assertEqual(meta["prompt_hashes"],sorted(digest(t.encode()) for t in keys))
        ids = [identifiers(r["fixture"]) for r in self.rows]
        self.assertEqual(meta["geometry_hashes"],sorted({digest(compact(g).encode()) for g,v in ids}))
        self.assertEqual(meta["vector_hashes"],sorted({digest(v) for g,v in ids}))
        self.assertEqual(len(meta["geometry_hashes"]),32)
        self.assertEqual(len(meta["vector_hashes"]),34)
        self.assertTrue(all(x["overlaps"]==0 for x in audit().values()))

    def test_write_once(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            seal(b"data",b"digest",folder)
            with self.assertRaises(FileExistsError):
                seal(b"changed",b"new",folder)
            (folder/MANIFEST.name).unlink()
            with self.assertRaises(FileExistsError):
                seal(b"partial",b"new",folder)
            self.assertEqual((folder/DATA.name).read_bytes(),b"data")
            self.assertFalse((folder/MANIFEST.name).exists())

    def test_coverage(self):
        self.assertEqual(len(self.rows),256)
        self.assertEqual(len({r["id"] for r in self.rows}),256)
        self.assertEqual(len({r["rule"] for r in self.rows}),32)
        self.assertEqual(len({r["pair"] for r in self.rows}),32)
        self.assertEqual(len(self.twins),128)
        self.assertEqual(len(self.assignments),64)
        self.assertEqual(len(self.sites),64)
        self.assertEqual(Counter(r["group"] for r in self.rows),
                         dict(inventory=64,spatial=64,arithmetic=64,mixed=64))
        self.assertEqual(Counter(r["family"] for r in self.rows),
                         dict(sample=88,dispatch=88,panel=80))
        balance = Counter((r["group"],r["binding"],r["truth"],r["order"]) for r in self.rows)
        self.assertEqual(set(balance.values()),{8})
        for group in {r["group"] for r in self.rows}:
            self.assertEqual(sum(r["truth"] for r in self.rows
                                 if r["group"]==group and r["site"].endswith("-a")),16)
        for rows in self.assignments.values():
            self.assertEqual(len(rows),4)
            self.assertEqual(len({r["fixture"]["goal"] for r in rows}),2)
            self.assertEqual(len({r["site"] for r in rows}),2)
            self.assertEqual(len({(r["order"],r["truth"]) for r in rows}),4)
            self.assertEqual(len({tuple(r["alternatives"]) for r in rows}),1)
            self.assertEqual(len({r["job"] for r in rows}),2)

    def test_opposing_assignments_and_verbatim_swaps(self):
        seen = set()
        for site,rows in self.sites.items():
            self.assertEqual(len(rows),4)
            self.assertEqual({r["slot"] for r in rows},{1,2,3,4})
            self.assertEqual(len({r["job"] for r in rows}),2)
            self.assertEqual({r["assignment"] for r in rows},{1,2})
            self.assertEqual(len({(r["binding"],r["rule"],r["truth"]) for r in rows}),1)
            states = {compact(World(r["fixture"]).observe()) for r in rows}
            self.assertEqual(len(states),1)
            seen.update(states)
            for row in rows:
                self.assertEqual(set(row["fixture"]),{"goal","facing","fuel","items","blocks","drops","budget"})
                self.assertEqual(row["alternatives"][int(not row["truth"])],row["job"])
                self.assertEqual(row["alternatives"][int(row["truth"])],row["other"])
                a,b = map(decode_clause,clauses(row)[-3:-1])
                self.assertNotEqual(a[0],b[0])
                self.assertEqual(a[0],row["order"]=="positive-first")
                self.assertEqual([dict([a,b])[t] for t in (True,False)],row["alternatives"])
            for n in (1,2):
                a,b = [r for r in rows if r["assignment"]==n]
                self.assertEqual({a["order"],b["order"]},{"positive-first","negative-first"})
                xs = clauses(a)
                xs[-3],xs[-2] = xs[-2],xs[-3]
                self.assertEqual(xs,clauses(b))
                for k in ("target","plan","alternatives","job","other"):
                    self.assertEqual(a[k],b[k])
            a,b = [r for r in rows if r["order"]=="positive-first"]
            if a["binding"]=="inverse":
                self.assertEqual(a["alternatives"],b["alternatives"][::-1])
                self.assertEqual(Counter(a["fixture"]["goal"].split()),Counter(b["fixture"]["goal"].split()))
            else:
                self.assertEqual(a["binding"],"disjoint")
                self.assertFalse(set(a["alternatives"]) & set(b["alternatives"]))
        self.assertEqual(len(seen),64)

    def test_one_change_and_opposite_actions(self):
        for a,b in self.twins.values():
            self.assertNotEqual(a["truth"],b["truth"])
            self.assertNotEqual(a["site"],b["site"])
            self.assertNotEqual(a["plan"][0],b["plan"][0])
            self.assertEqual(a["fixture"]["goal"],b["fixture"]["goal"])
            for key in ("group","family","rule","assignment","order","binding","alternatives"):
                self.assertEqual(a[key],b[key])
            x,y = [World(row["fixture"]).observe() for row in (a,b)]
            changing, = [k for k in x if x[k]!=y[k]]
            self.assertIn(changing,("blocks","items"))
            diff, = [(u,v) for u,v in zip(x[changing],y[changing],strict=True) if u!=v]
            self.assertEqual(diff[0][:-1],diff[1][:-1])
            if changing=="blocks":
                self.assertEqual({r[3] for r in x["blocks"]},{r[3] for r in y["blocks"]})
            else:
                self.assertEqual(abs(diff[0][-1]-diff[1][-1]),1)
            self.assertTrue((scene(x)[1]!=scene(y)[1]).any())
            for row,twin in ((a,b),(b,a)):
                f = row["fixture"]
                self.assertEqual(row["job"],twin["other"])
                self.assertEqual(row["other"],twin["job"])
                wrong = verify(f,row["target"],twin["plan"])
                self.assertTrue(wrong["legal"] and wrong["stopped"] and not wrong["errors"])
                self.assertFalse(wrong["success"])
                obs = World(f).observe()
                self.assertFalse(satisfies(row["rule"],row["group"],row["alternatives"],obs,wrong["end"]))
                counts = scene(obs)[1]
                for key,value in zip(KEYS,counts,strict=True):
                    if key not in ("inventory","loose","fuel"):
                        self.assertEqual(measured(f,key),value)

    def test_all_endpoints_and_other_goals(self):
        for c in self.rows:
            with self.subTest(case=c["id"]):
                f,target,plan = c["fixture"],c["target"],c["plan"]
                self.assertEqual(plan,teacher(f,c["job"]))
                self.assertEqual(target,endpoint(f,c["job"]))
                self.assertTrue(verify(f,target,plan)["success"])
                self.assertFalse(verify(f,target,plan[:-1])["success"])
                w = World(f)
                self.assertFalse(initial_errors(c,snapshot(w.state())))
                obs = w.observe()
                self.assertIs(predicate(c["rule"],obs),c["truth"])
                for action in plan:
                    self.assertTrue(w.step(action))
                trace = [dict(action=a) for a in plan]
                for other in self.sites[c["site"]]:
                    compatible = other["assignment"]==c["assignment"]
                    self.assertEqual(satisfies(other["rule"],other["group"],other["alternatives"],
                                               obs,w.state()),compatible)
                    errors = final_errors(other,snapshot(w.state()),trace)
                    if compatible:
                        self.assertFalse(errors)
                    else:
                        self.assertTrue(set(errors)-{"fuel"})


if __name__=="__main__":
    unittest.main()
