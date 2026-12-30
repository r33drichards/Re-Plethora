"""Small synthetic checks for paired case and site diagnostics."""

import unittest

from . import analyze as a


class PairedCases(unittest.TestCase):
    def test_loose_item_order_is_not_a_sensor_mismatch(self):
        x = [[1, 0, 0, "coal", 1], [0, 1, 0, "iron_ingot", 2]]
        before = dict(obs=dict(entities=x, slot=1), features=[1, 0])
        after = dict(obs=dict(entities=x[::-1], slot=1), features=[1, 0])
        self.assertEqual(a.check_frames([before, after]), ([], True))
        after["features"][0] = 0
        after["obs"]["slot"] = 2
        self.assertEqual(a.check_frames([before, after]), (["slot", "features"], False))

    def test_gain_loss_and_changed_calls(self):
        spec = dict(id="mine", group="industry", family="ore", fixture=dict(goal="Dig"))

        def episode(path, success):
            trace = [dict(action=step, ok=step != "refuel", obs=dict(entities=[]), features=[1]) for step in path]
            return dict(trace=trace, success=success, errors=[] if success else ["failed command at 1"],
                        archive="world-0", session=1, calls=len(path) - path.count("stop"), decisions=len(path))

        good = episode(["dig", "stop"], True)
        bad = episode(["refuel"], False)
        runs = dict(v4=bad, both=bad, wording=good, v5=good)
        gain = a.paired_row(spec, runs)
        loss = a.paired_row(spec, {**runs, "both": good, "v5": bad})
        self.assertEqual(gain["v5_vs_v4_first_difference"], 1)
        self.assertIsNone(gain["v5_vs_wording_first_difference"])
        result = a.totals([gain, loss])
        self.assertEqual(result["v5"]["failed_opening_refuel"], 1)
        self.assertEqual(result["v5_vs_both"]["gain"], 1)
        self.assertEqual(result["v5_vs_both"]["loss"], 1)
        self.assertEqual(result["v5_vs_both"]["net"], 0)
        self.assertEqual(result["v5_vs_wording"]["delta_pp"], -50)

    def test_rewrite_requires_same_start_and_target(self):
        specs, rows, episodes = {}, [], {m: {} for m in a.ALL}
        for group, goal in [("regular", "Dig"), ("blind", "Mine the block")]:
            specs[group] = dict(family="ore", target={"slot": 1}, fixture=dict(goal=goal, budget=3))
            row = dict(id=group, group=group, goal=goal, v4_training_instruction=group == "regular")
            for m in a.ALL:
                passed = group == "regular" or m != "v5"
                row[m + "_success"] = passed
                row[m + "_first"] = "dig"
                row[m + "_path"] = "dig stop" if passed else "dig dig"
                episodes[m][group] = dict(trace=[dict(obs=dict(entities=[]), features=[1])])
            rows.append(row)
        result = a.wording_twins(rows, specs, episodes)
        self.assertEqual(result["models"]["v5"], dict(familiar=1, rewritten=0, changed_first=0, changed_path=1))
        self.assertEqual(rows[1]["wording_twin"], "regular")
        specs["blind"]["fixture"]["budget"] += 1
        with self.assertRaisesRegex(ValueError, "Different rewrite fixtures"):
            a.wording_twins(rows, specs, episodes)

    def test_four_goal_changes_and_site_bootstrap(self):
        rows, records = [], {m: {} for m in a.ALL}
        for n in range(4):
            row = dict(site="lane", group="routes", id=str(n))
            for m in a.ALL:
                action = "dig" if m == "v5" and n < 2 else "stop"
                row[m + "_first"] = row[m + "_path"] = action
                row[m + "_success"] = action == "dig"
                records[m][str(n)] = dict(trace=[dict(obs=dict(entities=[]), features=[0])])
            rows.append(row)
        sites = a.site_data(rows, records)
        stats = a.responses(rows, sites)
        self.assertEqual(stats["v5"]["passed"]["2"], 1)
        self.assertEqual(stats["goal_pairs"], 6)
        self.assertEqual(stats["v5_vs_both"]["path"]["v5_separates"], 4)
        self.assertEqual(stats["v5_vs_v4"]["first"]["both_same"], 2)
        self.assertEqual(a.bootstrap(sites, draws=20)["v5_vs_v4"]["interval_pp"], [50, 50])
        # A second domain with an opposite effect cancels exactly in every
        # stratified draw, even with only one site in each domain.
        opposite = dict(sites[0], group="building", v5_passed=0, v4_passed=2)
        mixed = a.bootstrap(sites + [opposite], draws=20)
        self.assertEqual(mixed["v5_vs_v4"]["interval_pp"], [0, 0])
        records["v5"]["3"]["trace"][0]["features"] = [1]
        self.assertFalse(a.site_data(rows, records)[0]["matched"])


if __name__ == "__main__":
    unittest.main()
