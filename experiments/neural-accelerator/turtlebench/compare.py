"""Match independent Harbor trials and audit the impact of strict one-call transport."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
from statistics import median

from .primitive import parse_call
from .decision_json import encode_call

HERE = Path(__file__).resolve().parent
MC = HERE / "mc_harbor/results"
JSON = HERE / "json_harbor/results"
SFT = HERE / "sft_harbor/results"


def read(path):
    return json.loads(path.read_text())


def unique(rows):
    table = {r["id"]: r for r in rows}
    if len(rows) != 319 or len(table) != len(rows):
        raise ValueError("Expected 319 distinct live cases")
    return table


def response_type(event):
    """Break out arrays from syntax and schema failures, without dispatching anything."""
    try:
        value = json.loads(event["raw"])
    except json.JSONDecodeError:
        return "syntax_error"
    if not isinstance(value, list):
        return "non_array"
    if not value:
        return "empty_array"
    if len(value) > 1:
        # This inspection cannot influence a run. The one-call bridge rejected the whole array.
        try:
            for c in value:
                parse_call(json.dumps([c]))
        except ValueError:
            return "multiple_with_invalid_call"
        return "multiple_individually_legal"
    return event["error"] or "accepted"


def transport(row):
    for event in row["trace"]:
        label = event["action"]
        if parse_call(encode_call(label)) != label:
            raise ValueError(f"Serialization changed {row['id']}: {label}")
    return len(row["trace"])


def shared_prefix(direct, other, *, model_inputs=False):
    """Compare up to the first difference in the raw frame or the chosen model features."""
    a, b = direct["trace"], other["trace"]
    for i, (x, y) in enumerate(zip(a, b)):
        if x["obs"] != y["obs"]:
            # Random loot counts can differ between worlds. Keep the exact
            # reading comparison and independently compare the trained inputs.
            if not model_inputs or x["features"] != y["features"]:
                return i, "frame"
        if "features" in y and x["features"] != y["features"]:
            raise ValueError(f"V4 and tuned JSON feature mismatch on {direct['id']} at step {i+1}")
        if x["action"] != y["action"]:
            return i, "rejection" if y["error"] else "choice"
    return min(len(a), len(b)), "same" if len(a) == len(b) else "length"


def compare(name, other, trained):
    previous = unique([r for p in ("fresh", "fast1", "fast2")
                       for s in read(MC/p/"summary.json").values() for r in s["v3"]])
    v4 = read(MC/name/"combined.json")
    raw = read(JSON/other/"combined.json")
    tuned = read(SFT/trained/"combined.json")
    current = unique(v4["cases"])
    profiles = {name: unique(data["cases"]) for name, data in (("json", raw), ("sft", tuned))}
    if (v4["profile"] != "v4" or raw["profile"] != "json" or tuned["profile"] != "sft"
            or any(current.keys() != t.keys() for t in (previous, *profiles.values()))):
        raise ValueError("Mismatched profiles or live case identities")
    pairs = []
    for key, row in current.items():
        old = previous[key]
        if not all(old[k] == row[k] for k in ("fixture", "family")):
            raise ValueError(f"V3 fixture or instruction mismatch on {key}")
        step = row["trace"][0]
        record = dict(id=key, group=row["group"], family=row["family"],
                      v3=old["success"], v4=row["success"], v4_decisions=transport(row),
                      v4_calls=row["calls"], v4_first=step["action"])
        for profile, data in profiles.items():
            candidate = data[key]
            if not all(candidate[k] == row[k] for k in ("fixture", "family", "group")):
                raise ValueError(f"{profile} fixture or instruction mismatch on {key}")
            guess = candidate["trace"][0]
            record[profile] = candidate["success"]
            record[profile+"_same_first_observation"] = step["obs"] == guess["obs"]
            record[profile+"_decisions"] = len(candidate["trace"])
            record[profile+"_calls"] = candidate["calls"]
            record[profile+"_first"] = guess["action"]
            record[profile+"_first_response"] = response_type(guess)
            record[profile+"_termination"] = candidate["termination"]
            same, diverged = shared_prefix(row, candidate)
            record[profile+"_shared_decisions"] = same
            record[profile+"_divergence"] = diverged
            if profile == "sft":
                length, reason = shared_prefix(row, candidate, model_inputs=True)
                record["sft_same_input_steps"] = length + int(reason in ("choice", "rejection"))
                record["sft_input_divergence"] = reason
        pairs.append(record)

    def summary(rows):
        keys = ("v3", "v4", "json", "sft", "v4_calls", "json_calls", "sft_calls")
        return dict(cases=len(rows), **{key: sum(r[key] for r in rows) for key in keys})

    def inference(rows):
        times = [e["inference_ms"] for r in rows for e in r["trace"]]
        first = [r["trace"][0]["inference_ms"] for r in rows]
        return dict(median_first_ms=median(first), median_all_ms=median(times))

    result = dict(
        totals=summary(pairs),
        by_group={g: summary([p for p in pairs if p["group"] == g])
                  for g in sorted(set(p["group"] for p in pairs))},
        comparison={model: dict(
            both=sum(p["v4"] and p[model] for p in pairs),
            neither=sum(not p["v4"] and not p[model] for p in pairs),
            v4_only=[p["id"] for p in pairs if p["v4"] and not p[model]],
            other_only=[p["id"] for p in pairs if p[model] and not p["v4"]])
            for model in ("v3", *profiles)},
        v4_json_roundtrips=sum(p["v4_decisions"] for p in pairs),
        v4_inference=inference(current.values()))
    for model, cases in profiles.items():
        events = [e for r in cases.values() for e in r["trace"]]
        result[model] = dict(
            first_frame_mismatches=[p["id"] for p in pairs if not p[model+"_same_first_observation"]],
            first_responses=Counter(p[model+"_first_response"] for p in pairs),
            all_responses=Counter(map(response_type, events)),
            parsed_actions=Counter(e["action"] for e in events if e["action"]),
            failed_commands=Counter(e["action"] for e in events if e["dispatched"] and not e["ok"]),
            terminations=Counter(p[model+"_termination"] for p in pairs),
            divergence=Counter(p[model+"_divergence"] for p in pairs),
            equal_decisions_on_common_prefix=sum(p[model+"_shared_decisions"] for p in pairs),
            same_first_choice=sum(p["v4_first"] == p[model+"_first"] for p in pairs),
            inference=inference(cases.values()))
    result["sft"]["matched_input_comparison"] = dict(
        steps=sum(p["sft_same_input_steps"] for p in pairs),
        first_difference=Counter(p["sft_input_divergence"] for p in pairs),
        v4_only=Counter(p["sft_input_divergence"] for p in pairs if p["v4"] and not p["sft"]))
    return pairs, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decision", default="v4")
    parser.add_argument("--json", default="json")
    parser.add_argument("--sft", default="sft")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name in (args.decision, args.json, args.sft):
        if not name.replace("-", "").replace("_", "").isalnum():
            parser.error("Invalid run ID")
    pairs, result = compare(args.decision, args.json, args.sft)
    output = JSON / args.json
    csv_text = io.StringIO()
    writer = csv.DictWriter(csv_text, fieldnames=list(pairs[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(pairs)
    for file, text in (("paired.csv", csv_text.getvalue()),
                       ("paired.json", json.dumps(result, indent=2, sort_keys=True)+"\n")):
        path = output / file
        if args.check:
            if path.read_text() != text:
                raise ValueError(f"Mismatch in {path}")
        else:
            with path.open("x") as f:
                f.write(text)
    print(result["totals"])
    for model in ("json", "sft"):
        print(model, result[model]["all_responses"], result[model]["terminations"])
    print("V4 JSON round trips", result["v4_json_roundtrips"])


if __name__ == "__main__":
    main()
