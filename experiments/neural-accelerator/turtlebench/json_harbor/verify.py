"""Validate raw generations and map only dispatched commands to the shared Minecraft grader."""
from collections import Counter
import json
from pathlib import Path

if __package__:
    from ..primitive import parse_call, prompt
    from ..mc_harbor.collect import verify_case
    from ..mc_harbor.grade import sensor_frame, stacks
else:
    from primitive import parse_call, prompt
    from grade import verify_case, sensor_frame, stacks


def checked(row, submitted, records):
    """Reject untrusted trace/receipt mismatches. A malformed decision is an ordinary scored failure."""
    trace = submitted["trace"]
    f = row["fixture"]
    if not 1 <= len(trace) <= f["budget"]:
        raise ValueError("Decision count out of range")
    valid = []
    reason = "budget" if len(trace) == f["budget"] else "loop"
    for i, event in enumerate(trace):
        server = records[i]["response"]
        cc = server["steps"][0] if i else server["initial"]
        state = server["after"]
        actual = sensor_frame(cc, state, f)
        actual.update(pos=state["pos"], facing=state["facing"], fuel=cc["fuel"], slot=cc["slot"],
                      items=stacks(cc["inventory"]), previous=trace[i-1]["action"] if i else "start")
        if (event["obs"] != actual or event["request"] != prompt(f["goal"], actual)
                or any(cc[k] != state[k] for k in ("fuel", "slot"))
                or actual["items"] != stacks(state["inventory"])):
            raise ValueError(f"Input mismatch on decision {i+1}")
        try:
            action = parse_call(event["raw"])
        except ValueError as exc:
            if (i != len(trace)-1 or event["action"] is not None or event["error"] != str(exc)
                    or event["dispatched"] or event["ok"]):
                raise ValueError("Invalid output was not rejected immediately")
            reason = "rejected"
            break
        dispatched = action != "stop"
        if event["action"] != action or event["error"] is not None or event["dispatched"] != dispatched:
            raise ValueError("Reported command differs from generation")
        if not dispatched:
            if i != len(trace)-1 or not event["ok"]:
                raise ValueError("Invalid stop record")
            reason = "stop"
        else:
            step, = records[i+1]["response"]["steps"]
            if step["ok"] != event["ok"]:
                raise ValueError("CC receipt differs from recorded success")
            if not step["ok"]:
                if i != len(trace)-1:
                    raise ValueError("Action after failed command")
                reason = "execution"
        # The common verifier expects the original goal. The entire rendered
        # request was independently reconstructed and checked immediately above.
        valid.append(dict(event, request=f["goal"]))
    if reason != submitted["termination"] or records[-1]["request"]["stopped"] != (reason == "stop"):
        raise ValueError("Incorrect termination reason")
    calls = sum(s["dispatched"] for s in trace)
    if len(records) != calls + 2:
        raise ValueError("Unexpected or missing physical action")
    # A rejected decision has no primitive. Grade the real prefix and record
    # the rejected generation as a separate failure, never a fabricated stop.
    result = verify_case(row, "json", dict(submitted, trace=valid), records)
    if any(s.startswith(("command mismatch", "unmatched commands", "reading mismatch",
                         "wrong world", "session or nonce", "starting ", "case order"))
           for s in result["errors"]):
        raise ValueError(result["errors"])
    if reason == "rejected":
        result["errors"].insert(0, "invalid JSON tool call")
        result["success"] = False
    result.update(decisions=len(trace), termination=reason)
    return result


def main():
    spec = json.loads(Path("/tests/targets.json").read_text())
    submission = json.loads(Path("/submission.json").read_text())
    if list(submission) != spec["profiles"] or spec["profiles"] != ["json"]:
        raise ValueError("Profile mismatch")
    used, scores = set(), []
    for row, run in zip(spec["cases"], submission["json"], strict=True):
        ident = run["session"]
        if type(ident) is not int or ident in used:
            raise ValueError("Invalid or duplicated session")
        used.add(ident)
        log = Path("/server-ledger") / f"{ident}.jsonl"
        records = [json.loads(line) for line in log.read_text().splitlines()]
        result = checked(row, run, records)
        print(row["id"], result["success"], result["termination"], result["errors"])
        scores.append(result)
    reward = {"json": sum(s["success"] for s in scores) / len(scores)}
    dest = Path("/logs/verifier")
    (dest/"outcomes.json").write_text(json.dumps({"json": scores}, indent=2))
    (dest/"reward.json").write_text(json.dumps(reward))
    print(reward, Counter(s["termination"] for s in scores))


if __name__ == "__main__":
    main()
