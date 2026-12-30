"""Optional deterministic JSON transport for a V4 action. No token generation."""
import json
from .world import ACTIONS, command


def encode_call(label):
    """Serialize a legal action using the same one-call protocol as the JSON bridge."""
    if label not in ACTIONS:
        raise ValueError("unknown_action")
    native = command(label)
    if isinstance(native, list):
        name, n = native
        args = {"slot": n} if name == "select" else {}
    else:
        name, args = native, {}
    return json.dumps([{"name": name, "arguments": args}], separators=(",", ":"))
