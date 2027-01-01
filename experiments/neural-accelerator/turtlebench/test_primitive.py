"""Protocol checks run without PyTorch, Harbor or game files."""
import json
import unittest

from .decision_json import encode_call
from .primitive import SCHEMA, parse_call
from .world import ACTIONS, command


class ProtocolTest(unittest.TestCase):
    def test_all_labels(self):
        self.assertEqual(len(ACTIONS), 20)
        self.assertEqual(len(set(SCHEMA.splitlines()[1:])), 19)
        for action in ACTIONS:
            with self.subTest(action=action):
                self.assertEqual(parse_call(encode_call(action)), action)
        self.assertEqual(command(parse_call('[{"name":"select","arguments":{"slot":2}}]')), ["select", 2])
        self.assertEqual(command(parse_call('[{"name":"refuel","arguments":{}}]')), ["refuel", 1])
        self.assertEqual(parse_call(' [ { "arguments": {}, "name": "stop" } ]\n'), "stop")

    def test_serializer_rejects_unknown_actions(self):
        for name in ("select", "select0", "select16", "turtle.forward", "exec", True, None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                encode_call(name)

    def test_no_coercion(self):
        for bad in [True, False, "1", 0, -1, 3, 2.0, None, [], {}, float("nan"), float("inf")]:
            with self.subTest(value=bad), self.assertRaises(ValueError):
                parse_call(json.dumps([dict(name="select", arguments=dict(slot=bad))]))

    def test_no_repair(self):
        ok = dict(name="forward", arguments={})
        for bad in [None, ok, [], [ok, ok], ["forward"], [dict(name="dig")],
                    [dict(ok, extra=1)], [dict(ok, name="select1")], [dict(ok, name=["dig"])],
                    [dict(ok, name="turtle.forward")], [dict(ok, name="stop()")],
                    [dict(ok, arguments={"times": 2})], [dict(ok, arguments=[])],
                    [dict(ok, name="select", arguments={"slot": 1, "extra": 1})]]:
            with self.subTest(value=bad), self.assertRaises(ValueError):
                parse_call(json.dumps(bad))
        for raw in ('[{"name":"dig","name":"stop","arguments":{}}]',
                    '[{"name":"select","arguments":{"slot":2,"slot":1}}]',
                    "garbage", "[]\n[]", encode_call("dig")+"please", None, b"[]"):
            with self.subTest(value=raw), self.assertRaises(ValueError):
                parse_call(raw)


if __name__ == "__main__":
    unittest.main()
