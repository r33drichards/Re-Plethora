"""Build an offline comparison of three independently graded Minecraft rollouts."""

import argparse
import base64
import gzip
import json
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1]
MODELS = {
    "v4": BENCH / "models/unified.npz",
    "wording": HERE.parent / "weights/wording-1901.npz",
    "both": HERE.parent / "weights/both-1901.npz",
}
SCORED = 319


def check(condition, message):
    if not condition:
        raise ValueError(message)


def compact(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False, sort_keys=True)


def details(folder, profile, row, actions):
    """Match each action to its pre-action sensor reading and actual CC response."""
    session = row["session"]
    path = folder / row["archive"] / "ledger" / f"{session}.jsonl"
    first, *receipts, last = [json.loads(line) for line in path.read_text().splitlines()]
    check(first["request"]["profile"] == profile, f"Wrong model in {path}")
    check(first["request"]["id"] == row["id"], f"Wrong case in {path}")
    check(
        all(r["response"]["session"] == session for r in (first, *receipts, last)),
        f"Mixed sessions {path}",
    )
    check(
        last["request"]["kind"] == "finish" and last["response"]["after"] == row["after"],
        f"Wrong end {path}",
    )
    trace = row["trace"]
    check(trace and len(trace) == row["decisions"], f"Wrong decision count {path}")
    check(
        row["calls"] == len(receipts) == sum(t["action"] != "stop" for t in trace),
        f"Missing calls {path}",
    )
    states = [first["response"]["initial"]] + [r["response"]["steps"][0] for r in receipts]
    for i, t in enumerate(trace):
        obs, scores = t["obs"], t["scores"]
        check(t["request"] == row["fixture"]["goal"], f"Wrong prompt {path} step {i + 1}")
        check(
            len(t["features"]) == 197 and len(scores) == len(actions), f"Unexpected policy shape {path}"
        )
        check(t["action"] == actions[scores.index(max(scores))], f"Wrong prediction {path} step {i + 1}")
        check(
            all(obs[k] == states[i][k] for k in ("fuel", "slot")), f"Sensor mismatch {path} step {i + 1}"
        )
        if t["action"] == "stop":
            check(i == len(trace) - 1, f"Followed a stop in {path}")
            continue
        receipt = states[i + 1]
        command = [receipt["command"], *receipt["args"]]
        call = command if len(command) > 1 else command[0]
        check(
            receipts[i]["request"]["commands"] == [call] and t["ok"] == receipt["ok"],
            f"Command mismatch {path} step {i + 1}",
        )
    # Every decision sees states[i]. The receipt at states[i+1] exists only for a CC call.
    return dict(row, cc=states, settle_ticks=last["response"]["ticks"])


def pack(records):
    """Compress by case for a fast offline page. A case can be opened independently."""
    payload = gzip.compress(compact(records).encode(), compresslevel=5, mtime=0)
    return base64.b64encode(payload).decode("ascii")


def bundle(items, control, actions, hashes, run_name):
    rows = []
    corpus = (BENCH / "training_data/v4.jsonl").read_bytes()
    manifest = json.loads((BENCH / "models/unified.json").read_text())
    check(sha256(corpus).hexdigest() == manifest["sha256"]["v4.jsonl"], "Wrong training corpus")
    seen = {goal for row in corpus.splitlines() for goal in json.loads(row)["goals"]}
    keys = [k for k in items["v4"] if k != control]
    for key in [*keys, control]:
        sample = items["v4"][key]
        fixture = sample["fixture"]
        materials = {b[3] for b in fixture["blocks"]} | {e[3] for e in fixture["drops"]}
        materials.update(item[1] for item in fixture["items"])
        if "fuelChest" in fixture:
            materials.add(fixture["fuelChest"][3])
        shared_fields = ("id", "group", "family", "fixture")
        trials = {k: items[k][key] for k in MODELS}
        check(
            all(all(t[s] == sample[s] for s in shared_fields) for t in trials.values()),
            f"Mismatched case {key}",
        )
        meta = {
            name: dict(passed=t["success"], calls=t["calls"], path=[s["action"] for s in t["trace"]])
            for name, t in trials.items()
        }
        rows.append(
            dict(
                id=key,
                family=sample["family"],
                group=sample["group"],
                goal=fixture["goal"],
                materials=sorted(materials),
                exposure="seen" if fixture["goal"] in seen else "new",
                models=meta,
                data=pack(trials),
            )
        )
    return dict(cases=rows[:-1], control=rows[-1], models=hashes, actions=actions, run=run_name)


def collect(run_name):
    folder = HERE / "results" / run_name
    sessions, items, hashes = set(), {}, {}
    control = actions = None
    for name, weights in MODELS.items():
        data = json.loads((folder / name / "combined.json").read_text())
        hashes[name] = sha256(weights.read_bytes()).hexdigest()
        check(
            data["profile"] == name and data["checkpoint_sha256"] == hashes[name],
            f"Unexpected model {name}",
        )
        control = control or data["control"]["id"]
        actions = actions or data["actions"]
        check(
            actions == data["actions"] and control == data["control"]["id"],
            "Different protocol or control",
        )
        items[name] = {}
        for r in [*data["cases"], data["control"]]:
            token = (r["archive"], r["session"])
            check(token not in sessions and r["id"] not in items[name], f"Repeated trial {name} {token}")
            sessions.add(token)
            items[name][r["id"]] = details(folder, name, r, actions)
        check(
            len(data["cases"]) == SCORED and set(items["v4"]) == set(items[name]),
            f"Missing trial {name}",
        )
    return bundle(items, control, actions, hashes, run_name)


def render(data):
    template = (HERE / "review.template").read_text(encoding="utf-8")
    check(template.count("/*DATA*/") == 1, "Missing payload marker")
    return template.replace("/*DATA*/", compact(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="full319")
    parser.add_argument("--out", type=Path, default=HERE / "index.html")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.run.replace("-", "").replace("_", "").isalnum():
        parser.error("Invalid run ID")
    data = collect(args.run)
    page = render(data)
    if args.check:
        check(args.out.read_text(encoding="utf-8") == page, f"Stale report {args.out}")
    else:
        args.out.write_text(page, encoding="utf-8")
    print(args.out, len(data["cases"]), "scored cases and 1 control across", len(MODELS), "models")
