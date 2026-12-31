"""Annotation and goal semantics tests. Neither policy outputs nor weights are needed."""
from collections import Counter
from pathlib import Path
import unittest

from ...v8.spatial import JOBS
from ...v9.slots import words
from ...v11.sealed import sites as earlier
from ..diagnosis import gold, goal_record, meaning, read
from . import sites
from .test_sealed import decode_clause


class AnnotationContracts(unittest.TestCase):
    def test_spans(self):
        for suite in (sites,earlier):
            rows = read(Path(suite.__file__).parent/"benchmark.json")["cases"]
            self.assertEqual(len(rows),256)
            forms = Counter()
            conditions = {n:words(t) for group in suite.RULES.values() for n,t,_,_ in group}
            for case in rows:
                labels = gold(case)
                tokens,roles = labels["tokens"],labels["regions"]
                a,b = labels["span"]
                self.assertEqual(tokens[a:b],conditions[case["rule"]])
                self.assertEqual(set(roles[a:b]),{1})
                self.assertFalse(any(roles[:labels["note_tokens"]]))
                forms[labels["template"]] += 1
                for i,job in enumerate(labels["expected_jobs"]):
                    x,y = labels["actions"][i]
                    left,right = labels["cues"][i]
                    self.assertEqual(set(roles[x:y]),{2})
                    self.assertEqual(set(roles[left:right]),{3})
                    cue = tokens[left:right]
                    self.assertTrue(set(cue) & ({"yes","true"} if not i else {"no","false"}))
                    # Use the independently implemented command parser on
                    # only the action slice. Truth polarity is checked above.
                    _,k = decode_clause("if true, "+" ".join(tokens[x:y]))
                    self.assertEqual(job,JOBS[k])
                    self.assertEqual(x<a,case["group"]=="deferred")
                if case["group"]=="retired":
                    self.assertGreater(labels["note_tokens"],0)
            self.assertEqual(forms,dict.fromkeys(range(1,9),32))

    def test_equality_and_complements(self):
        labels = dict(reference="If > Gn",expected_jobs=["move front","move back"])
        base = dict(operands=[[["iron_block.far",1]],[["gold_block.near",1]]],
                    true_job=6,false_job=8,relation="gt")
        result = meaning(base,labels)
        self.assertTrue(result["equivalent"])
        self.assertFalse(meaning(dict(base,relation="ge"),labels)["equivalent"])
        opposite = dict(base,true_job=8,false_job=6,relation="le")
        self.assertTrue(meaning(opposite,labels)["equivalent"])
        self.assertFalse(meaning(None,labels)["compiled"])

    def test_destination_and_material(self):
        self.assertEqual(goal_record("move back")["finish"],[-1,0,0])
        self.assertEqual(goal_record("move right")["offset"],[0,0,1])
        self.assertEqual(goal_record("dig above")["offset"],[0,1,0])
        self.assertEqual(goal_record("dig below")["effect"],"clear")
        self.assertEqual(goal_record("glass left")["effect"],"glass")
        self.assertEqual(goal_record("bricks front")["finish"],[0,0,0])


if __name__=="__main__":
    unittest.main()
