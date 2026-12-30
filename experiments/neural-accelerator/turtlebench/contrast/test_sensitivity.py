"""Synthetic receipts for the supplementary audit, independent of live scores."""

import unittest
from unittest.mock import patch

from . import sensitivity as audit
from ..mc_harbor.grade import sensor_frame


def dig_episode():
    """One legal dig followed by stop. Two contracts share the same final state."""
    stone = dict(x=0, y=0, z=-1, name="minecraft:stone")
    fixture = dict(goal="Turn around", blocks=[[0, 0, -1, "stone"]], items=[], drops=[],
                   facing="north", budget=2, fuel=60)
    start = dict(blocks=[stone], inventory=[], pos=[0, 0, 0], slot=1, facing="north", fuel=60, entities=[])
    end = dict(start, blocks=[], inventory=[dict(slot=1, name="minecraft:cobblestone", count=1)])
    initial = dict(start)
    receipt = dict(end, ok=True, command="dig", args=[])
    records = [
        dict(request=dict(fixture, kind="run", id="a", profile="v4", nonce=1, commands=[]),
             response=dict(session=7, nonce=1, after=start, initial=initial)),
        dict(request=dict(session=7, nonce=2, kind="step", commands=["dig"]),
             response=dict(session=7, nonce=2, before=start, after=end, steps=[receipt])),
        dict(request=dict(session=7, nonce=3, kind="finish", stopped=True),
             response=dict(session=7, nonce=3, after=end, ticks=2)),
    ]
    trace = []
    for a, state, cc, items, prev in [
        ("dig", start, initial, [], "start"),
        ("stop", end, receipt, [[1, "cobblestone", 1]], "dig"),
    ]:
        obs = dict(sensor_frame(cc, state, fixture), pos=state["pos"], facing="north",
                   slot=1, fuel=60, items=items, previous=prev)
        trace.append(dict(action=a, ok=True, request=fixture["goal"], obs=obs))
    episode = dict(id="a", fixture=fixture, session=7, trace=trace)
    expected = dict(pos=[0, 0, 0], slot=1, facing="north", fuel=60, items=items, blocks=[], chests=[])
    target = dict(state=expected, allowed=[["dig", [0, 0, -1]]])
    sibling = dict(id="b", family="mine", fixture=dict(fixture, goal="Dig the stone"), target=target)
    return episode, records, sibling


class Diagnostics(unittest.TestCase):
    def test_sibling_requires_valid_commands_and_authorized_edits(self):
        episode, records, sibling = dig_episode()
        wrong_edit = dict(sibling, id="c", target=dict(sibling["target"], allowed=[]))
        short = dict(sibling, id="d", fixture=dict(sibling["fixture"], budget=1))
        site = [dict(id="a"), sibling, wrong_edit, short]
        self.assertEqual(audit.matching_siblings("v4", episode, records, site), ["b"])
        records[1]["response"]["steps"][0]["ok"] = False
        self.assertEqual(audit.matching_siblings("v4", episode, records, site), [])
        records[1]["response"]["steps"][0]["ok"] = True
        episode["trace"].pop()
        self.assertEqual(audit.matching_siblings("v4", episode, records, site), [])

    def test_only_fuel(self):
        episode, records, sibling = dig_episode()
        source = dict(sibling, id="a", site="mine", fixture=episode["fixture"])
        source["target"]["state"]["fuel"] = 58
        with patch.object(audit, "ledger", return_value=records):
            for errors in [["fuel"], ["fuel", "blocks"]]:
                episode.update(audit.verify_case(source, "v4", episode, records))
                self.assertEqual(episode["errors"], errors)
                result = audit.audit_profile(None, "v4", {"a": episode}, {"a": source}, {"mine": [source]})
                self.assertEqual(result["fuel_only"]["ids"], ["a"] if len(errors) == 1 else [])
                source["target"]["state"]["blocks"] = source["fixture"]["blocks"]

    def test_wrong_slot_is_independent_of_selected_slot(self):
        key = "routes-single-pickup-3"
        source = dict(id=key, site="here", target=dict(state=dict(items=[[2, "apple", 3]])))
        stack = dict(name="minecraft:apple", count=3, slot=1)
        episode = dict(id=key, success=True, after=dict(slot=2, inventory=[stack]), trace=[dict(action="stop", ok=True)])
        with patch.object(audit, "ledger", return_value=[]), patch.object(audit, "verify_case", return_value=episode):
            for slot in (1, 2):
                stack["slot"] = slot
                result = audit.audit_profile(None, "v4", {key: episode}, {key: source}, {"here": [source]})
                self.assertEqual(result["wrong_cargo_slot"]["ids"], [key] if slot == 1 else [])

    def test_exact_shuffle(self):
        # Four runs that all stop at a site with a single correct stop objective.
        rows = {i: dict(success=i == 0, trace=[dict(action="stop", ok=True)]) for i in range(4)}
        result = audit.breakdown(rows, 3)
        self.assertEqual(result["expected_passes_after_within_site_shuffle"], 1)
        self.assertEqual(result["outcomes"], {"passed": 1, "stopped_immediately": 3})
        rows[1]["trace"] = [dict(action="dig", ok=False)]
        result = audit.breakdown(rows, 2)
        self.assertEqual(result["failed_first_calls"], {"dig": 1})
        self.assertEqual(result["expected_passes_after_within_site_shuffle"], 0.75)

    def test_crossbeam_uses_start_heading_and_receipts(self):
        def places(xs):
            steps = [dict(response=dict(before=dict(pos=[x, 0, 0], facing="north"),
                                        steps=[dict(command="placeUp", ok=True)])) for x in xs]
            return list(audit.placements([{}, *steps, {}]))

        literal = places([1, 0, -1])
        self.assertEqual(literal[0], (1, 1, 0))
        self.assertFalse(audit.out_of_order("left to right", "south", literal))
        self.assertTrue(audit.out_of_order("left to right", "north", literal))
        self.assertTrue(audit.out_of_order("left to right", "south", places([0, 1, -1])))


if __name__ == "__main__":
    unittest.main()
