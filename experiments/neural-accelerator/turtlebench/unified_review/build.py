"""Build the offline review from verified Minecraft logs, without running any model."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
ARCHIVE = BENCH / "mc_harbor/results"
COMPARISONS = ("json", "sft")


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def enrich(run, profile, actions):
    """Link each decision to the CC observation that preceded it and the actual next request."""
    folder = ARCHIVE / run["archive"]
    log = folder / "ledger" / f'{run["session"]}.jsonl'
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    first, *commands, finish = rows
    require(first["request"]["profile"] == profile, f"Unexpected controller in {log}")
    require(all(r["response"]["session"] == run["session"] for r in rows), f"Mixed sessions in {log}")
    require(finish["request"]["kind"] == "finish" and finish["response"]["after"] == run["after"],
            f"Final state mismatch in {log}")
    require(len(commands) == sum(t["action"] != "stop" for t in run["trace"]), f"Missing receipt in {log}")
    states = [first["response"]["initial"]] + [row["response"]["steps"][0] for row in commands]
    for i, t in enumerate(run["trace"]):
        obs, action, sensor = t["obs"], t["action"], states[i]
        require(allsame(obs, sensor, ("fuel", "slot")), f"Inventory read mismatch at {log} #{i+1}")
        if profile == "v4" and "scores" in t:
            scores = t["scores"]
            require(len(actions) == len(scores) and action == actions[scores.index(max(scores))],
                    f"Action differs from largest logit in {log} #{i+1}")
        if action == "stop":
            require(i == len(run["trace"]) - 1, f"Early stop in {log}")
            continue
        sent, result = commands[i]["request"]["commands"], states[i+1]
        call = [result["command"], *result["args"]]
        require(sent == [call if len(call)>1 else call[0]] and result["ok"] == t["ok"],
                f"CC reply mismatch at {log} #{i+1}")
    tick = folder / "tick_ms"
    record = dict(run, cc=states, profile=profile, tick_ms=int(tick.read_text()) if tick.exists() else 50,
                  settle_ticks=finish["response"]["ticks"])
    # Keep independent Java snapshots for construction so each tile in the visual
    # comes from the server. Elsewhere the CC readings suffice for step inspection.
    if run["family"] in ("beacon-build", "turn-only"):
        record["ledger"] = rows
    return record


def allsame(a, b, keys):
    return all(a[k] == b[k] for k in keys)


def attach_json(data, profile, path):
    """Compare per fixture. A failed parse has no corresponding turtle command."""
    comparison = read(path)
    require(comparison["profile"] == profile and len(comparison["cases"]) == 319,
            f"Expected the 319-case {profile} comparison")
    data[profile] = {k: v for k, v in comparison.items() if k not in ("cases", "control")}
    if profile == "sft":
        upstream = comparison["upstream"]
        tuned = hashlib.sha256((BENCH/"models/json_sft.npz").read_bytes()).hexdigest()
        require(upstream["unified_sha256"] == data["model"] and upstream["sft_sha256"] == tuned,
                "Tuned JSON checkpoint differs from its archive")
        require(not upstream["schema_used"], "The tuned model should only encode the instruction")
    trials = {trial["id"]: trial for trial in [*comparison["cases"], comparison["control"]]}
    require(len(trials) == 320, "Non-unique comparison case IDs")
    for run in [*data["cases"], data["control"]]:
        trial = trials[run["id"]]
        require(allsame(run, trial, ("fixture", "family", "group")), "Mismatched comparison " + run["id"])
        archive = path.parent.parent / trial["archive"]
        ledger = archive / "ledger" / f'{trial["session"]}.jsonl'
        first, *calls, finish = [json.loads(line) for line in ledger.read_text().splitlines()]
        # The frozen and tuned emitters share the strict JSON transport and verifier.
        require(first["request"]["profile"] == "json" and finish["response"]["after"] == trial["after"],
                f"Wrong JSON trial in {ledger}")
        readings = [first["response"]["initial"], *[call["response"]["steps"][0] for call in calls]]
        dispatched = sum(bool(t["dispatched"]) for t in trial["trace"])
        require(len(calls) == dispatched == trial["calls"], f"Unmatched CC calls in {ledger}")
        for i, t in enumerate(trial["trace"]):
            require(allsame(t["obs"], readings[i], ("fuel", "slot")), f"Sensor mismatch in {ledger}")
            if profile == "sft":
                require(len(t["features"]) == 197 and len(t["output_ids"]) <= 15,
                        f"Unexpected tuned JSON format in {ledger}")
            if t["dispatched"]:
                require(t["ok"] == readings[i+1]["ok"] and not t["error"],
                        f"Controller receipt mismatch in {ledger}")
            else:
                require(i == len(trial["trace"])-1, f"Unexpected follow-up response in {ledger}")
        errors = sum(bool(t.get("error")) for t in trial["trace"])
        run[profile+"_stats"] = dict(
            success=trial["success"], rejected=errors, termination=trial["termination"],
            error=trial["trace"][-1].get("error"),
            truncated=sum(bool(t.get("truncated")) for t in trial["trace"]),
            same_initial=run["trace"][0]["obs"] == trial["trace"][0]["obs"],
            calls=dispatched, responses=len(trial["trace"]))
        if profile == "sft":
            for i, (decision, reply) in enumerate(zip(run["trace"], trial["trace"])):
                if decision["features"] != reply["features"]:
                    break
                if decision["action"] != reply["action"]:
                    run["sft_stats"].update(divergence="rejection" if reply["error"] else "choice",
                                            step=i, direct=decision["action"])
                    break
        run[profile] = dict(trial, cc=readings)


def collect(decision="v4", frozen="json", tuned="sft"):
    combined = read(ARCHIVE / decision / "combined.json")
    actions = combined["actions"]
    runs = combined["cases"]
    require(combined["profile"] == "v4", "Expected the V4 evaluation")
    require(len(runs) == len({(r["archive"], r["session"]) for r in runs}) == 319,
            "Incomplete or repeated V4 sessions")
    build, = [r for r in runs if r["family"] == "beacon-build"]
    previous, = read(ARCHIVE/"fresh/summary.json")["construction"]["v3"]
    require(build["fixture"] == previous["fixture"], "Beacon setup differs from the historical run")
    old = enrich(dict(previous, archive="fresh", suite="construction", group="construction"), "v3", actions)
    cases = [enrich(run, "v4", actions) for run in runs]
    control = enrich(combined["control"], "v4", actions)
    require(control["fixture"] == dict(build["fixture"], goal=control["fixture"]["goal"]),
            "Control setup differs from construction")
    digest = hashlib.sha256((BENCH/"models/unified.npz").read_bytes()).hexdigest()
    require(digest == combined["checkpoint_sha256"], "Weights differ from the recorded V4 checkpoint")
    data = dict(cases=cases, previous=old, control=control, actions=actions, model=digest)
    for profile, run in zip(COMPARISONS, (frozen, tuned), strict=True):
        attach_json(data, profile, BENCH / f"{profile}_harbor/results" / run / "combined.json")
    return data


def render(data):
    def compact(obj):
        return json.dumps(obj, separators=(",", ":"), allow_nan=False)

    def pack(case):
        # Keep the two featured sessions immediately readable. Compress larger
        # groups by session so opening a single case never inflates the whole set.
        if case["family"] in ("beacon-build", "turn-only"):
            return case
        metadata = {k: case[k] for k in ("id", "group", "family", "fixture", "success", "calls", "errors")}
        for profile in COMPARISONS:
            if profile in case:
                metadata[profile+"_stats"] = case[profile+"_stats"]
        detail = {k: v for k, v in case.items() if k not in metadata}
        metadata["zip"] = base64.b64encode(gzip.compress(compact(detail).encode(), compresslevel=4, mtime=0)).decode()
        return metadata

    payload = compact(dict(data, cases=[pack(r) for r in data["cases"]])).replace("<", r"\u003c")
    return (HERE/"page.template").read_text(encoding="utf8").replace("/*RECORDS*/", payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decision", default="v4")
    parser.add_argument("--json", default="json")
    parser.add_argument("--sft", default="sft")
    parser.add_argument("--out", type=Path, default=HERE/"index.html")
    opts = parser.parse_args()
    for name in (opts.decision, opts.json, opts.sft):
        if not name.replace("-", "").replace("_", "").isalnum():
            parser.error("Invalid run ID")
    data = collect(opts.decision, opts.json, opts.sft)
    destination = opts.out
    destination.write_text(render(data), encoding="utf8")
    print(destination, destination.stat().st_size, "bytes")
    print(sum(r["success"] for r in data["cases"]), "passes in", len(data["cases"]), "V4 sessions")
