"""Independent Docker verifier over Java GameTest snapshots, CC readings and command receipts."""
from collections import Counter
import json
from pathlib import Path
import re

from case import check as check_beacon
from world import ACTIONS, DIRECTIONS, HEADINGS, block_id, command


def stacks(rows):
    return sorted([[r["slot"], r["name"].removeprefix("minecraft:"), r["count"]] for r in rows])


def totals(rows):
    result = Counter()
    for _, name, count in rows:
        result[name] += count
    return result


def block_map(state):
    result = {}
    for b in state["blocks"]:
        kind = b["name"].removeprefix("minecraft:")
        if kind in ("wheat", "carrots"):
            kind += "[age=" + re.search(r"age=(\d+)", b["state"])[1] + "]"
        result[b["x"], b["y"], b["z"]] = kind
    return result


def wanted_blocks(entries):
    return {(x, y, z): name if block_id(name) in ("wheat", "carrots") else block_id(name)
            for x, y, z, name in entries}


def cargo(state):
    return {(b["x"], b["y"], b["z"]): totals(stacks(b["inventory"]))
            for b in state["blocks"] if b.get("inventory")}


def sensor_frame(cc, state, fixture):
    def relative(p):
        return tuple(x-y for x, y in zip(p, state["pos"]))

    scanned = {(b["x"], b["y"], b["z"]): b["name"].removeprefix("minecraft:")
               for b in cc["blocks"]}
    for pos, name in block_map(state).items():
        if block_id(name) in {"wheat", "carrots", "bedrock", "dirt", "air"}:
            scanned[relative(pos)] = name
    floor = scanned.get((0, -1, 0), "grass_block" if state["pos"][1] == 0 else "air")
    return dict(
        floor=floor,
        blocks=[[*p, name] for p, name in sorted(scanned.items()) if name != "air"],
        entities=[[e["x"], e["y"], e["z"], e["item"].removeprefix("minecraft:"), e["count"]]
                  for e in cc["entities"] if "item" in e],
        fuel_chest=list(relative(fixture["fuelChest"][:3])) if "fuelChest" in fixture else None)


def final_errors(row, state, trace):
    if row["family"] == "beacon-build":
        return check_beacon(row, state, trace)
    target = row["target"]["state"]
    issues = [k for k in ("pos", "facing", "slot") if state[k] != target[k]]
    fuel = target["fuel"]
    if row.get("flexible"):
        # Permit alternate safe turnarounds. North and east routes use the same metric.
        start = row["fixture"]["fuel"]
        refuels = sum(s["action"] == "refuel" for s in trace)
        moves = sum(s["action"] in ("forward", "back", "up", "down") for s in trace)
        fuel = start + 80*refuels - moves
        if refuels != int(start < sum(abs(x) for x in target["pos"])):
            issues.append("unnecessary or missing refuel")
    if state["fuel"] != fuel:
        issues.append("fuel")
    if block_map(state) != wanted_blocks(target["blocks"]):
        issues.append("blocks")
    if cargo(state) != {(x, y, z): Counter(stock) for x, y, z, stock in target["chests"] if stock}:
        issues.append("chest contents")
    if any("item" in e for e in state["entities"]):
        issues.append("loose items")
    # Use the original live minima for random vanilla yields. Other item totals are exact.
    variable = {"wheat": {"wheat_seeds"}, "carrots": {"carrot"}, "ore": {"raw_copper"},
                "tunnel": {"raw_copper"}, "fuel-return": {"raw_copper"},
                "fuel-sweep": {"raw_copper"}, "fuel-transfer": {"raw_copper"}}.get(row["family"], set())
    items, required = totals(stacks(state["inventory"])), totals(target["items"])
    for name in sorted(set(items) | set(required)):
        if items[name] < required[name] or (name not in variable and items[name] != required[name]):
            issues.append("inventory " + name)
    return issues


def initial_errors(row, state):
    f = row["fixture"]
    errors = []
    if (state["pos"] != [0, 0, 0] or state["slot"] != 1 or state["fuel"] != f["fuel"]
            or state["facing"] != f["facing"] or stacks(state["inventory"]) != sorted(f["items"])):
        errors.append("starting turtle")
    if block_map(state) != wanted_blocks(f["blocks"]):
        errors.append("starting blocks")
    expected = {}
    if "fuelChest" in f:
        x, y, z, name, count = f["fuelChest"]
        expected[x, y, z] = Counter({name: count})
    if cargo(state) != expected:
        errors.append("starting chest")
    if totals([[0, e["item"].removeprefix("minecraft:"), e["count"]]
               for e in state["entities"] if "item" in e]) != totals([d[2:] for d in f["drops"]]):
        errors.append("starting drops")
    return errors


def verify_case(row, profile, submitted, records):
    issues = []
    trace = submitted["trace"]
    session = submitted["session"]
    if row["id"] != submitted["id"]:
        issues.append("case order")
    f = row["fixture"]
    first, *steps, finish = records
    setup = first["request"]
    if (setup["kind"] != "run" or setup["id"] != row["id"] or setup["profile"] != profile
            or setup["commands"] or any(f[k] != setup.get(k) for k in f if k not in ("goal", "budget"))):
        issues.append("wrong world or profile")
    if finish["request"]["kind"] != "finish" or not finish["request"]["stopped"]:
        issues.append("incomplete")
    if row["family"] == "beacon-build" and finish["response"]["ticks"] < 160:
        issues.append("beacon settling time")
    for i, record in enumerate(records):
        req, res = record["request"], record["response"]
        if (res["session"] != session or req["nonce"] != res["nonce"]
                or (i and req.get("session") != session)):
            issues.append("session or nonce mismatch")
    start = first["response"]["after"]
    issues.extend(initial_errors(row, start))
    actions = [s["action"] for s in trace]
    if (not actions or len(actions) > f["budget"] or actions[-1] != "stop"
            or "stop" in actions[:-1] or any(a not in ACTIONS for a in actions)):
        issues.append("invalid action list or missing stop")
    actual = [s for s in trace if s["action"] != "stop"]
    if len(actual) != len(steps):
        issues.append("unmatched commands")
    for i, (record, event) in enumerate(zip(steps, actual)):
        req, res = record["request"], record["response"]
        a = event["action"]
        c = command(a)
        call = [c] if isinstance(c, str) else c
        receipt, = res["steps"]
        if (req["kind"] != "step" or req["commands"] != [c]
                or [receipt["command"], *receipt["args"]] != call):
            issues.append(f"command mismatch at {i+1}")
        if not receipt["ok"] or not event["ok"]:
            issues.append(f"failed command at {i+1}")
        if row["family"] != "beacon-build" and a.startswith(("dig", "place")):
            before = res["before"]
            ray = DIRECTIONS[HEADINGS.index(before["facing"])]
            delta = (0, 1, 0) if a.endswith("Up") else (0, -1, 0) if a.endswith("Down") else ray
            target = [x+y for x, y in zip(before["pos"], delta)]
            if [("dig" if a.startswith("dig") else "place"), target] not in row["target"]["allowed"]:
                issues.append(f"unauthorized edit at {i+1}")
    # Check submitted observations against the *preceding* independent server snapshot
    # and CC reply. The policy never receives verifier targets or the server ledger.
    for i, (record, event) in enumerate(zip(records[:-1], trace)):
        res = record["response"]
        cc = res["steps"][0] if i else res["initial"]
        state, obs = res["after"], event["obs"]
        if (event["request"] != f["goal"]
                or any(obs[k] != v for k, v in sensor_frame(cc, state, f).items())
                or any(state[k] != obs[k] for k in ("pos", "facing", "fuel", "slot"))
                or any(cc[k] != obs[k] for k in ("fuel", "slot"))
                or stacks(state["inventory"]) != obs["items"] or stacks(cc["inventory"]) != obs["items"]
                or obs["previous"] != ("start" if i == 0 else actions[i-1])):
            issues.append(f"reading mismatch at {i+1}")
    final = finish["response"]["after"]
    issues.extend(final_errors(row, final, trace))
    return dict(id=row["id"], session=session, success=not issues, errors=issues,
                decisions=len(trace), calls=len(steps), after=final)


def main():
    spec = json.loads(Path("/tests/targets.json").read_text())
    submission = json.loads(Path("/submission.json").read_text())
    if set(submission) != set(spec["profiles"]):
        raise ValueError("Profile mismatch")
    used = set()
    results, reward = {}, {}
    for profile in spec["profiles"]:
        cases = results[profile] = []
        for row, run in zip(spec["cases"], submission[profile], strict=True):
            session = run["session"]
            if type(session) is not int or session in used:
                raise ValueError("Invalid or repeated turtle session")
            used.add(session)
            path = Path("/server-ledger") / f"{session}.jsonl"
            records = [json.loads(line) for line in path.read_text().splitlines()]
            outcome = verify_case(row, profile, run, records)
            print(profile, row["id"], outcome["success"], outcome["errors"])
            cases.append(outcome)
        reward[profile] = sum(r["success"] for r in cases)/len(cases)
    dest = Path("/logs/verifier")
    (dest / "outcomes.json").write_text(json.dumps(results, indent=2))
    (dest / "reward.json").write_text(json.dumps(reward))
    print(reward)


if __name__ == "__main__":
    main()
