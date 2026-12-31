"""Test the secondary endpoint diagnostic against every sealed world."""
from collections import Counter,defaultdict
import unittest

from ..v6.sealed.test_sealed import snapshot
from ..world import World
from .endpoints import classify
from .jobs import RULES, read


class FinalStateTests(unittest.TestCase):
    def test_each_option_and_ambient_experience(self):
        sites=defaultdict(list)
        for spec in read(RULES)["cases"]:
            sites[spec["site"]].append(spec)
        for rows in sites.values():
            for spec in rows:
                counts=Counter()
                for other in rows:
                    after=snapshot(other["target"]["state"])
                    after["entities"].append({"name":"minecraft:experience_orb"})
                    row=dict(id=spec["id"],fixture=spec["fixture"],success=other is spec,
                             trace=[dict(obs=World(spec["fixture"]).observe())],after=after)
                    counts[classify(spec,row)]+=1
                    if row["success"]:
                        row["success"]=False
                        self.assertEqual(classify(spec,row),"requested_endpoint_but_failed_grader")
                        after["entities"].append({"name":"minecraft:item","item":"minecraft:wheat"})
                        self.assertEqual(classify(spec,row),"no_complete_option")
                self.assertEqual(counts,Counter({"pass":1,"opposite_endpoint":1,
                                                 "unmentioned_endpoint":2}))
