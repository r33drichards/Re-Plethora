"""Offline review fixtures. No Minecraft results or sealed task files needed."""
import base64
from copy import deepcopy
import gzip
import json
import unittest
from unittest.mock import patch

from ..world import World
from . import review
from .spatial import STATE, WIDTH, features


def trial():
    fixture = dict(facing="east", fuel=4, budget=2, drops=[], goal="Test",
                   blocks=[[2, 0, 0, "stone"]], items=[[1, "glass", 4]])
    world = World(fixture)
    events = []
    for i, action in enumerate(("forward", "stop")):
        obs = world.observe()
        route = dict(route="conditional", alternatives=["move front", "move right"],
                     job="move front", branch=0, progress=i, operands=["first", "3"],
                     relation="greater", attention=[.2, .7, .1], probability=.85)
        events.append(dict(obs=obs, features=features(obs), routing=route, action=action,
                           ok=world.step(action), inference_ms=.125))
    return dict(id="example", fixture=fixture, trace=events, family="test", group="demo",
                success=True, calls=1, archive="world-4", elapsed_ms=50)


class ReviewTests(unittest.TestCase):
    def test_raw_features_and_derived_tokens(self):
        row = trial()
        review.check_inputs("v8", row, None)
        tokens = row["derived_opening"]
        self.assertEqual([len(obj) for obj in tokens["objects"]], [WIDTH]*3)
        self.assertEqual(tokens["quantities"]["first"], 4)
        self.assertEqual(tokens["quantities"]["stone.total"], 1)
        for e in row["trace"]:
            self.assertEqual(json.loads(bytes(e["features"])), e["obs"])
            self.assertEqual(len(e["derived_controller"]), STATE)
        sample = review.summarize("original", {m: row for m in review.MODELS}, {})
        self.assertEqual(json.loads(gzip.decompress(base64.b64decode(sample["data"])))["v8"], row)

    def test_reject_modified_records(self):
        for defect in ("record", "attention", "commitment", "progress"):
            with self.subTest(defect=defect):
                row = trial()
                if defect == "record":
                    row["trace"][0]["obs"]["fuel"] += 1
                if defect == "attention":
                    for frame in row["trace"]:
                        frame["routing"]["attention"][0] = .5
                if defect == "commitment":
                    row["trace"][1]["routing"].update(job="move right", branch=1)
                if defect == "progress":
                    row["trace"][0]["routing"]["progress"] = 1
                with self.assertRaises(ValueError):
                    review.check_inputs("v8", row, None)

    def test_changed_cells_and_counts(self):
        a = dict(items=[[1, "glass", 4]], blocks=[[1, 0, 0, "bedrock"], [2, 0, 0, "stone"]])
        b = dict(items=[[1, "glass", 3]], blocks=[[2, 0, 0, "gold_block"], [1, 0, 0, "bedrock"]])
        self.assertEqual(review.sensor_changes(a, b), [
            dict(field="blocks", key=[2, 0, 0], before=["stone"], after=["gold_block"]),
            dict(field="items", key=[1], before=["glass", 4], after=["glass", 3]),
        ])
        b["blocks"].pop()
        self.assertIsNone(review.sensor_changes(a, b)[0]["after"])

    def test_match_records_require_identical_prompt_and_opposite_jobs(self):
        # Two synthetic grading endpoints in the same initial compass frame.
        a = dict(trial(), pair=1, slot=1)
        b = dict(deepcopy(a), id="other")
        b["trace"][0]["obs"]["items"][0][2] = 3
        pairs = {m: {row["id"]: deepcopy(row) for row in (a, b)} for m in review.MODELS}
        for name, rows in pairs.items():
            for row in rows.values():
                opening = row["trace"][0]
                if name == "v8":
                    opening["features"] = features(opening["obs"])
                else:
                    opening["features"] = [0]*review.WIDTH[name]
        benchmark = dict(cases=[
            dict(id="example", target=dict(allowed=[], state=dict(pos=[1, 0, 0]))),
            dict(id="other", target=dict(allowed=[], state=dict(pos=[0, 0, 2]))),
        ])
        with patch.object(review, "read", return_value=benchmark), patch.dict(review.SIZES, transfer=2):
            matches = review.match_rules("transfer", pairs)
            self.assertEqual(matches["other"]["expected"], "move right")
            self.assertEqual(matches["other"]["distance"], 2)
            self.assertTrue(matches["example"]["job_check"]["correct_job"])
            self.assertFalse(matches["other"]["job_check"]["correct_job"])
            self.assertFalse(matches["other"]["same_bytes"])
            self.assertEqual(matches["other"]["changed_bits"], dict(v6=0, v7=0))
            pairs["v6"]["other"]["fixture"]["goal"] = "Different"
            with self.assertRaisesRegex(ValueError, "wording"):
                review.match_rules("transfer", pairs)

    def test_render_escapes_embedded_html(self):
        page = review.render({"prompt": "</script><b>sample</b>"})
        self.assertNotIn("</script><b>sample", page)
        self.assertIn(r"\u003c/script>", page)


if __name__ == "__main__":
    unittest.main()
