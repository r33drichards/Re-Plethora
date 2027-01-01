"""Independent contract checks on the sealed arithmetic test. No policy calls."""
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
from ...v8.test_curriculum import endpoint
from ...v17.sealed.test_sealed import decode_clause
from ...world import World, compact, verify
from .sites import RULES, SAFETY, evaluate, plan, value
from .design import DATA, MANIFEST, digest, patch_hash, render, seal
from .verifier import predicate, reference, satisfies


def panel(obs):
    """Reconstruct the generator's local grid without its heading helper."""
    transform = {
        "north": lambda x,z:(-z,x),
        "east":  lambda x,z:(x,z),
        "south": lambda x,z:(z,-x),
        "west":  lambda x,z:(-x,-z),
    }[obs["facing"]]
    grid = {transform(x,z):block[0].upper()
            for x,y,z,block in obs["blocks"]
            if not y and block in ("gold_block","iron_block","emerald_block","diamond_block")}
    return dict(a=obs["items"][0][2],b=obs["items"][1][2],grid=grid)


class MathContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read(DATA)["cases"]
        cls.sites = defaultdict(list)
        cls.twins = defaultdict(list)
        cls.assignments = defaultdict(list)
        cls.rules = {rule: (wording,formula,target) for group in RULES.values()
                     for rule,wording,formula,target in group}
        for row in cls.rows:
            cls.sites[row["site"]].append(row)
            cls.twins[row["pair"],row["slot"]].append(row)
            cls.assignments[row["pair"],row["assignment"]].append(row)

    def test_integrity(self):
        data,manifest = render()
        self.assertEqual(data,DATA.read_bytes())
        self.assertEqual(manifest,MANIFEST.read_bytes())
        self.assertEqual(digest(manifest),"05500f4ba9bba8b66e2ae30f2238dde3942b3f12d2f9cfb1397d2494f51c75fe")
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
        self.assertEqual(len(meta["vector_hashes"]),40)
        self.assertEqual(meta["panel_hashes"],sorted({patch_hash(g) for g,v in ids}))
        self.assertEqual(len(meta["panel_hashes"]),32)

    def test_seal_is_immutable(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            seal(b"data",b"digest",folder)
            with self.assertRaises(FileExistsError):
                seal(b"modified",b"changed",folder)
            (folder/MANIFEST.name).unlink()
            with self.assertRaises(FileExistsError):
                seal(b"partial",b"changed",folder)
            self.assertEqual((folder/DATA.name).read_bytes(),b"data")

    def test_balance(self):
        self.assertEqual(len(self.rows),256)
        self.assertEqual(len({r["id"] for r in self.rows}),256)
        self.assertEqual(len({r["rule"] for r in self.rows}),32)
        self.assertEqual(len({r["pair"] for r in self.rows}),32)
        self.assertEqual(len(self.twins),128)
        self.assertEqual(len(self.assignments),64)
        self.assertEqual(len(self.sites),64)
        self.assertEqual(Counter(r["group"] for r in self.rows),
                         dict(product=64,gap=64,distance=64,unsupported=64))
        self.assertEqual(Counter(r["family"] for r in self.rows),
                         dict(sample=88,dispatch=88,panel=80))
        for group in RULES:
            rows = [r for r in self.rows if r["group"]==group]
            self.assertEqual(Counter(r["fixture"]["facing"] for r in rows),
                             dict(north=16,east=16,south=16,west=16))
            for key in ("order","binding"):
                self.assertEqual(sorted(Counter(r[key] for r in rows).values()),[32,32])
            if group!="unsupported":
                self.assertEqual(Counter((r["site"][-1],r["truth"]) for r in rows),
                                 {(s,t):16 for s in "ab" for t in (True,False)})
        for rows in self.assignments.values():
            self.assertEqual(len(rows),4)
            self.assertEqual(len({r["fixture"]["goal"] for r in rows}),2)
            self.assertEqual(len({(r["order"],r["site"]) for r in rows}),4)
            self.assertEqual(len({tuple(r["alternatives"]) for r in rows}),1)
            self.assertEqual(len({r["job"] for r in rows}),1 if rows[0]["truth"] is None else 2)

    def test_commands_and_wording(self):
        cues = Counter()
        for rows in self.sites.values():
            self.assertEqual(len(rows),4)
            self.assertEqual({r["slot"] for r in rows},{1,2,3,4})
            self.assertEqual({r["assignment"] for r in rows},{1,2})
            self.assertEqual(len({(r["binding"],r["rule"],r["truth"]) for r in rows}),1)
            self.assertEqual(len({compact(World(r["fixture"]).observe()) for r in rows}),1)
            for row in rows:
                self.assertEqual(set(row["fixture"]),{"goal","facing","fuel","items","blocks","drops","budget"})
                goal = row["fixture"]["goal"]
                self.assertTrue(goal.startswith(SAFETY))
                self.assertIn(self.rules[row["rule"]][0],goal.lower())
                commands = re.split(r"[.?] ",goal)[-3:-1]
                a,b = map(decode_clause,commands)
                self.assertNotEqual(a[0],b[0])
                self.assertEqual(a[0],row["order"]=="positive-first")
                self.assertEqual([dict([a,b])[t] for t in (True,False)],row["alternatives"])
                for phrase in commands:
                    phrase = phrase.lower()
                    verb = re.search(r"\b(?:move|travel|mine|dig|extract|place|install|put)\b",phrase)
                    if verb.start():
                        frame = phrase[:verb.start()]
                    else:
                        frame = phrase[re.search(r" (?:if |for |when )",phrase).start():]
                    cues[digest(norm(frame).encode())] += 1
            for n in (1,2):
                a,b = [r for r in rows if r["assignment"]==n]
                self.assertEqual({a["order"],b["order"]},{"positive-first","negative-first"})
                first,second = [re.split(r"[.?] ",r["fixture"]["goal"]) for r in (a,b)]
                first[-3],first[-2] = first[-2],first[-3]
                self.assertEqual(first,second)
                for k in ("target","plan","alternatives","job","other"):
                    self.assertEqual(a[k],b[k])
            a,b = [r for r in rows if r["order"]=="positive-first"]
            if a["binding"]=="inverse":
                self.assertEqual(a["alternatives"],b["alternatives"][::-1])
                self.assertEqual(Counter(a["fixture"]["goal"].split()),Counter(b["fixture"]["goal"].split()))
            else:
                self.assertFalse(set(a["alternatives"]) & set(b["alternatives"]))
        self.assertEqual(sorted(cues),read(MANIFEST)["cue_hashes"])
        self.assertEqual(len(cues),16)
        self.assertEqual(set(cues.values()),{32})

    def test_every_rule_on_every_panel(self):
        for rows in self.sites.values():
            obs = World(rows[0]["fixture"]).observe()
            example = panel(obs)
            for rule,(_,formula,_) in self.rules.items():
                self.assertIs(evaluate(formula,example),predicate(rule,obs),rule)
                if formula:
                    a,op,b = formula.split()
                    self.assertEqual((value(a,example),op,value(b,example)),reference(rule,obs),rule)
                else:
                    self.assertIsNone(reference(rule,obs))

    def test_unavailable_is_genuinely_underdetermined(self):
        # Exhibit two values of each unavailable quantity giving opposite answers.
        for rows in self.sites.values():
            r = rows[0]
            if r["truth"] is not None:
                continue
            self.assertEqual(r["group"],"unsupported")
            obs = World(r["fixture"]).observe()
            example = panel(obs)
            q = lambda k:value(k,example)
            checks = {
                "old-iron": lambda n: 2*n>q("Dr"),
                "old-gold": lambda n: abs(n-q("Gl"))<3,
                "future-diamond": lambda n: n==q("@Dl"),
                "future-emerald": lambda n: n*2>q("b"),
                "remote-iron": lambda n: n*q("Gr")>q("Dl"),
                "remote-diamond": lambda n: n==q("Ir"),
            }
            if r["rule"] in checks:
                limit = 9 if r["rule"]=="future-diamond" else 6
                self.assertEqual({checks[r["rule"]](n) for n in range(limit+1)},{True,False},r["rule"])
            else:
                self.assertIn(r["rule"],{"undefined-gold","undefined-emerald"})
                self.assertIn("zero",r["fixture"]["goal"])

    def test_exchange(self):
        for a,b in self.twins.values():
            self.assertNotEqual(a["site"],b["site"])
            self.assertEqual(a["fixture"]["goal"],b["fixture"]["goal"])
            for key in ("group","family","rule","assignment","order","binding","alternatives"):
                self.assertEqual(a[key],b[key])
            x,y = [World(row["fixture"]).observe() for row in (a,b)]
            self.assertEqual([k for k in x if x[k]!=y[k]],["blocks"])
            differences = [(u,v) for u,v in zip(x["blocks"],y["blocks"],strict=True) if u!=v]
            self.assertEqual(len(differences),2)
            (u,v),(p,q) = differences
            self.assertEqual((u[:3],p[:3]),(v[:3],q[:3]))
            self.assertEqual((u[3],p[3]),(q[3],v[3]))
            self.assertEqual(Counter(r[3] for r in x["blocks"]),Counter(r[3] for r in y["blocks"]))
            if a["group"]=="distance":
                for mat in "GDIE":
                    for side in "lr":
                        self.assertEqual(value(mat+side,panel(x)),value(mat+side,panel(y)))
            if a["group"]=="unsupported":
                self.assertEqual([a["truth"],b["truth"]],[None,None])
                self.assertEqual(a["plan"],b["plan"])
            else:
                self.assertIsNot(a["truth"],b["truth"])
                self.assertNotEqual(a["plan"][0],b["plan"][0])
                self.assertEqual(a["job"],b["other"])
                self.assertEqual(a["other"],b["job"])

    def test_endpoints(self):
        for c in self.rows:
            with self.subTest(case=c["id"]):
                f,target,actions = c["fixture"],c["target"],c["plan"]
                w = World(f)
                self.assertFalse(initial_errors(c,snapshot(w.state())))
                obs = w.observe()
                self.assertIs(predicate(c["rule"],obs),c["truth"])
                if c["truth"] is None:
                    self.assertEqual((c["job"],c["other"],actions),(-1,-1,["stop"]))
                    self.assertEqual(target,dict(state=w.state(),allowed=[]))
                else:
                    self.assertEqual(c["job"],c["alternatives"][int(not c["truth"])])
                    self.assertEqual(actions,teacher(f,c["job"]))
                    self.assertEqual(target,endpoint(f,c["job"]))
                for job in [*c["alternatives"],-1]:
                    candidate = plan(job) if job!=-1 else ["stop"]
                    result = verify(f,target,candidate)
                    self.assertTrue(result["legal"] and result["stopped"] and not result["errors"])
                    expected = job==c["job"]
                    self.assertEqual(result["success"],expected)
                    self.assertEqual(satisfies(c["rule"],c["group"],c["alternatives"],
                                               obs,result["end"]),expected)
                    errors = final_errors(c,snapshot(result["end"]),[dict(action=a) for a in candidate])
                    self.assertEqual(not errors,expected)
                self.assertFalse(verify(f,target,actions[:-1])["success"])


if __name__=="__main__":
    unittest.main()
