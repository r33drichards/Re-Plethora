"""Keep physical goal achievement independent of the task grade."""
import unittest

from .effects import inspect, summarize
from .frame import Goal


def sample(verb, direction, material=""):
    goal=Goal(verb,direction,material,1,3).describe()
    route=dict(method="framed",objective=goal,job="test",truth=True,program=dict(goals=[goal,None]))
    obs=dict(pos=[1,4,3],facing="west",blocks=[])
    return dict(id="unit",success=False,trace=[dict(obs=obs,routing=route)],
                after=dict(pos=[1,4,3],blocks=[]))


class Effects(unittest.TestCase):
    def test_job_versus_instruction(self):
        row=sample("dig","right")
        row["trace"][0]["obs"]["blocks"]=[[0,0,-1,"iron_ore"]]
        self.assertEqual(inspect(row)["target"],[1,4,2])
        score=summarize([row])
        self.assertEqual(score["realized_but_failed"],1)
        row["after"]["pos"]=[1,4,2]
        self.assertFalse(inspect(row)["realized"])

    def test_material(self):
        row=sample("place","below","bricks")
        slot=dict(x=1,y=3,z=3,name="minecraft:glass")
        row["after"]["blocks"].append(slot)
        self.assertFalse(inspect(row)["realized"])
        slot["name"]="minecraft:bricks"
        self.assertTrue(inspect(row)["realized"])

    def test_occupy(self):
        row=sample("move","left")
        self.assertFalse(inspect(row)["realized"])
        row["after"]["pos"]=[1,4,4]
        self.assertTrue(inspect(row)["realized"])

    def test_no_credit_for_clearing_air(self):
        row=sample("dig","above")
        self.assertFalse(inspect(row)["realized"])
