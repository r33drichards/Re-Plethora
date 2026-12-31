"""Build an offline replay of the five audited V6/V7/V8 Minecraft suites."""
import argparse
import base64
from collections import defaultdict
from pathlib import Path
import re

import numpy as np

from ..generalization.full.review import check, compact, pack
from ..v6.footprint import measure
from ..v6.review import attach_sensors, digest, read
from ..v7.review import inspect_models as inspect_parent
from ..world import ACTIONS
from .spatial import JOBS, KEYS, MATS, WIDTH as OBJECT_WIDTH, commit_state, scene
from .analyze import DRAWS, MATCHED, META, MODELS, SEED, SIZES, holm, read_profile, summarize_suite

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WEIGHTS = {m: ROOT / m / "policy.npz" for m in MODELS}
BENCHMARKS = {"contrast": ROOT / "contrast/benchmark.json",
              "sealed": ROOT / "v6/sealed/benchmark.json",
              "rules": ROOT / "v7/sealed/benchmark.json",
              "transfer": HERE / "sealed/benchmark.json"}
WIDTH = {"v6": 330, "v7": 530}


def inspect_models(training):
    """Count checkpoint bytes separately from inference arrays and shared TACT resources."""
    storage, blend = inspect_parent()
    old = measure()["policy"]
    with np.load(WEIGHTS["v8"], allow_pickle=False) as archive:
        added = [archive[name] for name in archive.files if name.startswith(("motor.", "choice."))]
        check(str(archive["parent"]) == training["parent"] and
              int(archive["width"]) == training["selected_width"], "Wrong V8 checkpoint metadata")
    check(added and sum(a.size for a in added) == training["trainable"], "Unexpected V8 parameters")
    base = old["prior"]["parameters"] + old["controller"]["parameters"]
    base -= old["pending_head_included_in_controller"]["parameters"]
    storage["parameters"] = dict(v6=base, v7=base+storage["extra_parameters"],
                                 v8=base+sum(a.size for a in added))
    storage["minimum"]["v8"] = storage["minimum"]["v6"] + sum(a.nbytes for a in added)
    storage["encoder"] = storage["minimum"]["v6"] - old["inference_arrays_bytes"]
    return storage, blend


def sensor_changes(a, b):
    """Keep a structured diff. Swaps, insertions and deletions remain visible."""
    changes = []
    for field in sorted(a.keys() | b.keys()):
        before, after = a.get(field), b.get(field)
        if before == after:
            continue
        if field in ("blocks", "items"):
            n = 3 if field == "blocks" else 1
            left, right = ({tuple(row[:n]): row[n:] for row in rows} for rows in (before, after))
            for key in sorted(left.keys() | right.keys()):
                if left.get(key) != right.get(key):
                    changes.append(dict(field=field, key=list(key), before=left.get(key), after=right.get(key)))
        else:
            changes.append(dict(field=field, before=before, after=after))
    return changes


def match_rules(suite, trials):
    """Read the archived grading requirements *after* evaluation for the job comparison."""
    from .diagnose import choices, distance, requested

    targets = {row["id"]: row["target"] for row in read(BENCHMARKS[suite])["cases"]}
    graded = {k: dict(row, _target=targets[k]) for k, row in trials["v8"].items()}
    goals = {k: requested(row) for k, row in graded.items()}
    twins = defaultdict(list)
    for row in trials["v6"].values():
        twins[row["pair"], row["slot"]].append(row["id"])
    result = {}
    for a, b in twins.values():
        if suite == "transfer":
            check(trials["v6"][a]["fixture"]["goal"] == trials["v6"][b]["fixture"]["goal"],
                  f"Transfer wording differs for {a} and {b}")
        for current, other in ((a, b), (b, a)):
            changed_bits, delta = {}, None
            for model in MODELS:
                x, y = [trials[model][key]["trace"][0] for key in (current, other)]
                diff = sensor_changes(x["obs"], y["obs"])
                check(delta is None or diff == delta, "Unmatched observations across models")
                delta = diff
                if model in WIDTH:
                    changed_bits[model] = sum(i != j for i, j in zip(x["features"], y["features"], strict=True))
            check(goals[current] and goals[other] and goals[current] != goals[other],
                  f"Indistinct grading targets for {current} and {other}")
            job_check = choices(trials["v8"][current], goals[current], goals[other])
            before, after = [trials["v8"][k]["trace"][0]["features"] for k in (current, other)]
            result[current] = dict(twin=other, delta=delta, changed_bits=changed_bits,
                                   same_bytes=before == after, expected=goals[current],
                                   distance=distance(graded[current]), job_check=job_check)
    check(len(result) == SIZES[suite], "Missing matched requests")
    return result


def summarize(suite, trials, extra):
    row = trials["v6"]
    f = row["fixture"]
    materials = {b[3] for b in f["blocks"] + f["drops"]} | {s[1] for s in f["items"]}
    if "fuelChest" in f:
        materials.add(f["fuelChest"][3])
    outcomes = {
        model: dict(passed=t["success"], calls=t["calls"], first=t["trace"][0]["action"],
                    elapsed=t["elapsed_ms"], decisions=len(t["trace"]),
                    inference=round(sum(e["inference_ms"] for e in t["trace"]), 3),
                    failed=any(not e["ok"] for e in t["trace"]))
        for model, t in trials.items()
    }
    routing = trials["v8"]["trace"][0]["routing"]
    meta = {k: row[k] for k in META} if suite in MATCHED else {}
    return dict(suite=suite, id=row["id"], site=row.get("site"), family=row["family"],
                group=row["group"], goal=f["goal"], materials=sorted(materials),
                route=routing["route"], job=routing["job"], branch=routing["branch"],
                slow=row["archive"] == "world-0", models=outcomes, data=pack(trials), **meta, **extra)


def profiles(suite):
    return (*MODELS, "reference") if suite == "transfer" else MODELS


def verify_stats(folder, report):
    """Bind all displayed statistics to the archived trials, including paired intervals."""
    hashes, sessions, suites = {}, set(), {}
    rng = np.random.default_rng(SEED)
    for suite in SIZES:
        rows = {m: read_profile(folder, suite, m, sessions, hashes) for m in profiles(suite)}
        suites[suite] = summarize_suite(rows, suite, rng)
    holm([r for s in suites.values() for r in s["paired"].values()])
    check(suites == report["suites"] and hashes == report["sha256"], "Stale comparison")
    check(len(sessions) == report["sessions"] and report["method"]["draws"] == DRAWS
          and report["method"]["seed"] == SEED, "Stale method or session count")


def check_inputs(model, row, blend):
    trace = row["trace"]
    if model in WIDTH:
        check(all(len(e["features"]) == WIDTH[model] and set(e["features"]) <= {0, 1} for e in trace),
              f"Bad sensor bits in {model}/{row['id']}")
        row["derived_blend"] = [blend(tuple(e["features"][:197])) for e in trace]
    if model == "v8":
        objects, quantities = scene(trace[0]["obs"])
        row["derived_opening"] = dict(objects=objects.tolist(), quantities=dict(zip(KEYS, quantities.tolist())))
        for step, event in enumerate(trace):
            check(bytes(event["features"]) == compact(event["obs"]).encode(),
                  f"Observation and serialized sensor reading differ in {row['id']} at {step}")
            r = event["routing"]
            check(r["route"] in {"general", "direct", "conditional"} and
                  r == dict(trace[0]["routing"], progress=step),
                  f"Invalid or inconsistent routing in {row['id']} at {step}")
            if r["job"] is not None:
                # Recompute the exact input to the motor network. General dispatch uses V6 instead.
                event["derived_controller"] = commit_state(
                    JOBS.index(r["job"]), trace[0]["obs"], event["obs"]).tolist()
            if r["route"] == "conditional":
                check(r["job"] == r["alternatives"][r["branch"]] and
                      len(r["attention"]) == len(objects) and abs(sum(r["attention"])-1) < 1e-5 and
                      all(k in KEYS for k in r["operands"]), f"Inconsistent decision in {row['id']}")


def curriculum():
    """Bundle the exact training corpus, preserving compressed download fingerprints."""
    folder = HERE / "data"
    manifest = read(folder / "manifest.json")
    packed = {}
    for name, fingerprint in manifest["files"].items():
        check(digest(folder / name) == fingerprint, f"Training set changed for {name}")
        packed[name] = base64.b64encode((folder / name).read_bytes()).decode("ascii")
    return dict(manifest=manifest, files=packed, jobs=JOBS, keys=KEYS, materials=MATS, width=OBJECT_WIDTH)


def verify_training(training, samples, hashes):
    check(training["data"] == samples["manifest"], "Mismatch with curriculum manifest")
    check(training["data"]["new_seal"] == digest(BENCHMARKS["transfer"].with_name("manifest.json")),
          "Transfer seal differs from training manifest")
    check(training["protocol"] == digest(HERE / "PROTOCOL.md"), "V8 protocol changed")
    check(training["parent"] == hashes["v6"] and training["checkpoint_sha256"] == hashes["v8"],
          "Wrong V8 frozen parent or add-on")
    candidates = training["screen"]
    check(len(candidates) == len({(r["width"], r["seed"]) for r in candidates}) == 4,
          "Expected four distinct capacity and seed candidates")
    for r in candidates:
        d = r["development"]
        rates = {k: d[k]["passed"] / d[k]["n"] for k in ("direct", "paired", "general")}
        check(r["retention"] == rates["general"] and r["score"] == sum(rates.values()) / 3,
              "Wrong development score")
    qualified = [r for r in candidates if r["retention"] >= .98]
    best = max(qualified or candidates, key=lambda r: (
        1 if qualified else r["retention"], r["score"], -r["parameters"], -r["seed"]))
    check(len(qualified) == training["qualified"] and best["sha256"] == hashes["v8"]
          and best["width"] == training["selected_width"] and best["seed"] == training["selected_seed"]
          and best["parameters"] == training["trainable"]
          and best["bytes"] == training["checkpoint_bytes"] == WEIGHTS["v8"].stat().st_size,
          "Inconsistent V8 development selection")


def collect(run, comparison):
    from .probe import run as probe
    folder = HERE / "results" / run
    swaps = probe(folder)
    forced = read(folder / "route_probe.json")
    onboard = dict(fuel=read(HERE / "port/evidence/summary.json"),
                   pair=read(HERE / "port/paired/summary.json"), parity=read(HERE / "port/parity.json"))
    check(forced["checkpoint_sha256"] == onboard["fuel"]["checkpoint_sha256"] == digest(WEIGHTS["v8"]),
          "Route or disk diagnostics use another checkpoint")
    if (folder / "interventions.json").is_file():
        check(swaps == read(folder / "interventions.json"), "Stale intervention results")
    summary = read(comparison)
    hashes = {m: digest(p) for m, p in WEIGHTS.items()}
    training = read(HERE / "training.json")
    for model in MODELS:
        check(hashes[model] == read(WEIGHTS[model].with_name("training.json"))["checkpoint_sha256"],
              f"Checkpoint differs from {model} training manifest")
    benchmarks = {s: digest(p) for s, p in BENCHMARKS.items()}
    for suite in ("sealed", "rules", "transfer"):
        check(benchmarks[suite] == read(BENCHMARKS[suite].with_name("manifest.json"))["sha256"],
              f"Seal mismatch for {suite}")
    check({**hashes, **benchmarks} == summary["sha256"], "Stale fingerprints")
    verify_stats(folder, summary)
    samples = curriculum()
    verify_training(training, samples, hashes)
    storage, blend = inspect_models(training)
    seen, cases = set(), []
    for suite, n in SIZES.items():
        trials = {}
        for model in profiles(suite):
            path = folder / suite / model / "combined.json"
            data = read(path)
            check(data["actions"] == ACTIONS and len(data["cases"]) == n, f"Wrong protocol in {path}")
            trials[model] = {r["id"]: r for r in data["cases"]}
        extra = match_rules(suite, trials) if suite in MATCHED else {}
        for key in trials["v6"]:
            check(key not in seen, f"Case ID reused across suites {key}")
            seen.add(key)
            evidence = {}
            for model, group in trials.items():
                row = attach_sensors(folder, model, group[key])
                check_inputs(model, row, blend)
                evidence[model] = row
            cases.append(summarize(suite, evidence, extra.get(key, {})))
    return dict(run=run, cases=cases, swaps=swaps, forced=forced, onboard=onboard, models=hashes, benchmarks=benchmarks, actions=ACTIONS,
                training=training, curriculum=samples, method=summary["method"], storage=storage,
                weights={m: base64.b64encode(p.read_bytes()).decode("ascii") for m, p in WEIGHTS.items()},
                checkpoint_bytes={m: p.stat().st_size for m, p in WEIGHTS.items()},
                summary=summary["suites"], sessions=summary["sessions"])


def render(data):
    template = (HERE / "review.template").read_text(encoding="utf-8")
    check(template.count("/*DATA*/") == 1, "Missing report placeholder")
    return template.replace("/*DATA*/", compact(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="v8live")
    parser.add_argument("--comparison", type=Path, default=HERE / "results/comparison.json")
    parser.add_argument("--out", type=Path, default=HERE / "index.html")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Expected a run ID")
    report = collect(args.run, args.comparison)
    page = render(report)
    if args.check:
        check(args.out.read_text(encoding="utf-8") == page, f"Stale report {args.out}")
    else:
        args.out.write_text(page, encoding="utf-8")
    print(len(report["cases"]), "instructions,", report["sessions"], "sessions,", len(page.encode()), "bytes")
