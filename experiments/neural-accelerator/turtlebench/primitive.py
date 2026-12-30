"""Strict one-call transport. Also usable in the stdlib-only Harbor verifier."""
import json

if __package__:
    from .world import ACTIONS, request as prompt
else:
    from world import ACTIONS, request as prompt


SCHEMA = "<tools>\n" + "\n".join(
    "select(slot:integer!)" if a == "select1" else f"{a}()"
    for a in ACTIONS if a != "select2"
)
NO_ARGUMENTS = frozenset(ACTIONS) - {"select1", "select2"}


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate_key")
    return obj


def _constant(_):
    raise ValueError("invalid_json")


def parse_call(raw):
    """Accept only the declared JSON protocol. Never execute arbitrary method names."""
    if not isinstance(raw, str):
        raise ValueError("invalid_json")
    try:
        calls = json.loads(raw, object_pairs_hook=_unique, parse_constant=_constant)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("invalid_json") from exc
    if not isinstance(calls, list) or len(calls) != 1:
        raise ValueError("not_one_call")
    call = calls[0]
    if not isinstance(call, dict) or call.keys() != {"name", "arguments"}:
        raise ValueError("bad_call_shape")
    name, args = call["name"], call["arguments"]
    if not isinstance(name, str) or (name != "select" and name not in NO_ARGUMENTS):
        raise ValueError("unknown_tool")
    if name == "select":
        if (isinstance(args, dict) and args.keys() == {"slot"}
                and type(args["slot"]) is int and args["slot"] in (1, 2)):
            return f'select{args["slot"]}'
    elif args == {}:
        return name
    raise ValueError("invalid_arguments")
