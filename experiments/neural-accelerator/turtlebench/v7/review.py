"""Build an offline V6 versus V7 review from audited Minecraft sessions."""

import argparse
import base64
from collections import defaultdict
from functools import lru_cache
import gzip
import math
from pathlib import Path
import re

import numpy as np

from ..generalization.full.review import check, compact, pack
from ..v6.footprint import measure
from ..v6.review import attach_sensors, digest, read
from ..world import ACTIONS
from .endpoints import report as endpoints
from .analyze import DRAWS, META, MODELS, SEED, SIZES, holm, read_profile, summarize_suite

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WEIGHTS = {m: ROOT / m / "policy.npz" for m in MODELS}
BENCHMARKS = {"contrast": ROOT / "contrast/benchmark.json",
              "sealed": ROOT / "v6/sealed/benchmark.json", "rules": HERE / "sealed/benchmark.json"}
WIDTH = {"v6": 330, "v7": 530}


def inspect_models():
    """Recover the shared blend and measure dense inference arrays without auxiliary heads."""
    storage = measure()
    with np.load(WEIGHTS["v6"]) as old, np.load(WEIGHTS["v7"]) as new:
        for name in old.files:
            if not name.startswith("net."):
                check(np.array_equal(old[name], new[name]), f"Changed frozen parameter {name}")
            check(old[name].shape == new[name].shape and old[name].dtype == new[name].dtype,
                  f"Changed parent dimensions for {name}")
        extra = [new[name] for name in new.files if name.startswith("extension.")]
        check(extra and set(new.files) == set(old.files) | {
            k for k in new.files if k.startswith("extension.")}, "Unknown V7 arrays")
        center = float(old["center"])
        support = [int.from_bytes(row.tobytes(), "big") >> 3 for row in old["support"]]
        check(old["support"].shape == (len(support), 25), "Bad bit packing")
        base = storage["layouts"]["dynamic_goal_minimum_before_code"]["bytes"]
        footprint = dict(
            capacity=storage["quotas_bytes"]["computer_space_limit"],
            minimum={"v6": base, "v7": base + sum(a.nbytes for a in extra)},
            extra_parameters=sum(a.size for a in extra), center=center,
            support=len(support), query_width=new["extension.query.weight"].shape[1],
        )

    @lru_cache(maxsize=None)
    def blend(bits):
        # V6 and V7 share the nearest-neighbour support and the same 197-bit slice.
        packed = int.from_bytes(np.packbits(bits).tobytes(), "big") >> 3
        d = min((packed ^ sample).bit_count() for sample in support)
        return dict(distance=d, learned_weight=1 / (1 + math.exp(-1.8 * (d - center))))

    return footprint, blend


def sensor_change(a, b):
    """Find the single changed fact in two opening Minecraft sensor readings."""
    changes = []
    for field, n in (("blocks", 3), ("items", 1)):
        before, after = ({tuple(row[:n]): row[n:] for row in obs[field]} for obs in (a, b))
        check(before.keys() == after.keys(), "Incompatible twin sensor frames")
        for key, value in before.items():
            if value != after[key]:
                changes.append(dict(field=field, key=list(key), before=value, after=after[key]))
    check(len(changes) == 1 and all(a[k] == b[k] for k in a if k not in ("blocks", "items")),
          "Expected one changed observation per matched request")
    return changes[0]


def match_rules(trials):
    """Summarize the information preserved by the *first* policy input on matched sites."""
    twins = defaultdict(list)
    for row in trials["v6"].values():
        twins[row["pair"], row["slot"]].append(row["id"])
    result = {}
    for a, b in twins.values():
        for current, other in ((a, b), (b, a)):
            bits, change = {}, None
            for model in MODELS:
                x, y = [trials[model][key]["trace"][0] for key in (current, other)]
                diff = sensor_change(x["obs"], y["obs"])
                check(change is None or diff == change, "Unmatched conditions across models")
                change = diff
                bits[model] = sum(i != j for i, j in zip(x["features"], y["features"], strict=True))
            result[current] = dict(twin=other, delta=change, changed_bits=bits)
    check(len(result) == SIZES["rules"], "Missing matched requests")
    return result


def summarize(suite, trials, extra):
    row = trials["v6"]
    f = row["fixture"]
    materials = {b[3] for b in f["blocks"] + f["drops"]} | {s[1] for s in f["items"]}
    if "fuelChest" in f:
        materials.add(f["fuelChest"][3])
    outcomes = {
        model: dict(passed=t["success"], calls=t["calls"], first=t["trace"][0]["action"],
                    failed=any(not e["ok"] for e in t["trace"]))
        for model, t in trials.items()
    }
    meta = {k: row[k] for k in META} if suite == "rules" else {}
    return dict(suite=suite, id=row["id"], site=row.get("site"), family=row["family"],
                group=row["group"], goal=f["goal"], materials=sorted(materials),
                models=outcomes, data=pack(trials), **meta, **extra)


def verify_stats(folder, report):
    """Bind all displayed statistics to the archived trials, including paired intervals."""
    hashes, sessions, suites = {}, set(), {}
    rng = np.random.default_rng(SEED)
    for suite in SIZES:
        names = (*MODELS, "reference") if suite == "rules" else MODELS
        profiles = {m: read_profile(folder, suite, m, sessions, hashes) for m in names}
        suites[suite] = summarize_suite(profiles, suite, rng)
    holm([r for s in suites.values() for r in s["paired"].values()])
    check(suites == report["suites"] and hashes == report["sha256"], "Stale comparison")
    check(len(sessions) == report["sessions"] and report["method"]["draws"] == DRAWS,
          "Stale method or session count")


def training_examples(training):
    """Embed the original verifiable training requests and each sampled command path."""
    examples = HERE / "data/train.jsonl"
    check(digest(examples) == training["data"]["files"]["train.jsonl"], "Training sites changed")
    rewards = read(HERE / "rewards.json")
    check(rewards["actions"] == ACTIONS and rewards["synthetic_training"], "Wrong rollout format")
    paths = {}
    for stage in training["screen"]:
        if stage["stage"] != "grpo":
            continue
        seed = stage["seed"]
        data = HERE / f"rollouts-{seed}.jsonl.gz"
        check(digest(data) == stage["rollouts_sha256"], f"Rollouts changed for {seed}")
        counts = next(r for r in rewards["seeds"] if r["seed"] == seed)
        check(counts["mixed"] == sum(r["mixed"] for r in stage["curve"])
              and counts["trajectories"] == sum(sum(r["counts"].values()) for r in stage["curve"]),
              f"Wrong training totals for {seed}")
        paths[str(seed)] = base64.b64encode(data.read_bytes()).decode("ascii")
    return dict(rewards=rewards, rollouts=paths,
                sites=base64.b64encode(gzip.compress(examples.read_bytes(), 6, mtime=0)).decode("ascii"))


def read_probes(folder, report):
    """Optional offline interventions must agree with measured inputs and hashes."""
    path = folder / "probes.json"
    if not path.exists():
        return None
    data = read(path)
    check(data["benchmark_sha256"] == report["sha256"]["rules"], "Stale probe benchmark")
    for m in MODELS:
        counts = data["models"][m]
        check(counts["checkpoint_sha256"] == report["sha256"][m], f"Stale {m} probe")
        twins = report["suites"]["rules"]["models"][m]["twins"]
        swaps = counts["fixed_text"]
        check(swaps["n"] == counts["fixed_observation"]["n"] == counts["originals_verified"]
              == 2 * twins["n"] and swaps["changed_raw"] == 2 * (twins["n"] - twins["same_raw"])
              and swaps["changed_bits"] == 2 * (twins["n"] - twins["same_sensor_bits"]),
              f"{m} intervention inputs differ from traces")
    return data


def collect(run, comparison):
    folder = HERE / "results" / run
    summary = read(comparison)
    hashes = {m: digest(p) for m, p in WEIGHTS.items()}
    training = read(HERE / "training.json")
    check(hashes["v7"] == training["checkpoint_sha256"] and hashes["v6"] == training["data"]["parent"],
          "Model differs from the training manifest")
    check(training["data"] == read(HERE / "data/manifest.json"), "Training data mismatch")
    check(any(r["stage"] == "grpo" and r["seed"] == training["selected_seed"]
              and r["sha256"] == hashes["v7"] for r in training["screen"]), "Missing selected run")
    benchmarks = {s: digest(p) for s, p in BENCHMARKS.items()}
    for suite in ("sealed", "rules"):
        check(benchmarks[suite] == training["data"][suite] == read(BENCHMARKS[suite].with_name("manifest.json"))["sha256"],
              f"Seal mismatch for {suite}")
    check({**hashes, **benchmarks} == summary["sha256"], "Stale fingerprints")
    verify_stats(folder, summary)
    storage, blend = inspect_models()
    seen, cases = set(), []
    for suite, n in SIZES.items():
        trials = {}
        names = (*MODELS, "reference") if suite == "rules" else MODELS
        for model in names:
            path = folder / suite / model / "combined.json"
            data = read(path)
            check(data["actions"] == ACTIONS and len(data["cases"]) == n, f"Wrong protocol in {path}")
            trials[model] = {r["id"]: r for r in data["cases"]}
        extra = match_rules(trials) if suite == "rules" else {}
        for key in trials["v6"]:
            check(key not in seen, f"Case ID reused across suites {key}")
            seen.add(key)
            evidence = {}
            for model in names:
                row = attach_sensors(folder, model, trials[model][key])
                if model in MODELS:
                    check(all(len(e["features"]) == WIDTH[model] for e in row["trace"]),
                          f"Wrong sensor width in {model} for {key}")
                    row["derived_blend"] = [blend(tuple(e["features"][:197])) for e in row["trace"]]
                evidence[model] = row
            cases.append(summarize(suite, evidence, extra.get(key, {})))
    return dict(run=run, cases=cases, models=hashes, benchmarks=benchmarks, actions=ACTIONS,
                endpoints=endpoints(folder),
                training=training, samples=training_examples(training),
                method=summary["method"], storage=storage, probes=read_probes(folder, summary),
                weights={m: base64.b64encode(p.read_bytes()).decode("ascii") for m, p in WEIGHTS.items()},
                checkpoint_bytes={m: p.stat().st_size for m, p in WEIGHTS.items()},
                summary=summary["suites"], sessions=summary["sessions"])


def render(data):
    template = (HERE / "review.template").read_text(encoding="utf-8")
    check(template.count("/*DATA*/") == 1, "Missing report placeholder")
    return template.replace("/*DATA*/", compact(data).replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="v7live")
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
