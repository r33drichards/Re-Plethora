"""Check instruction novelty, physical geometry and the model inputs actually seen in Minecraft."""

import argparse
import json
import re
from collections import Counter, defaultdict

from ..generalization.audit import geometry, layout
from ..tact_engine import BPE
from .design import BENCH, GROUPS, HERE, bits, norm, prior, read
from .jobs import PROFILES, RESULTS


def get_starts(folder, cases):
    """An input shared by all twelve live policy runs per site. Do not average variants."""
    observed = defaultdict(set)
    ids = {c["id"]: c["site"] for c in cases}
    for model in PROFILES:
        rows = read(folder / model / "combined.json")["cases"]
        assert len(rows) == len(ids) and {r["id"] for r in rows} == set(ids)
        for r in rows:
            assert ids[r["id"]] == r["site"]
            v = bytes(r["trace"][0]["features"])
            assert len(v) == 197 and set(v) <= {0, 1}
            observed[r["site"]].add(v)
    assert all(len(v) == 1 for v in observed.values())
    return {site: next(iter(v)) for site, v in observed.items()}


def describe(rows):
    fixtures = [c["fixture"] for c in rows]
    tokenizer = BPE()
    requests = [tokenizer.request(f["goal"]) for f in fixtures]
    return dict(
        cases=len(rows),
        families=len({r["family"] for r in rows}),
        instructions=len({f["goal"] for f in fixtures}),
        normalized_instructions=len({norm(f["goal"]) for f in fixtures}),
        unique_token_sequences=len({r[:256] for r in requests}),
        max_tokens=max(map(len, requests)),
        truncated=sum(len(r) > 256 for r in requests),
        distinct_hardware=len({layout(f) for f in fixtures}),
        relative_layouts=len({layout(f, relative=True) for f in fixtures}),
        geometries=len({geometry(f) for f in fixtures}),
    )


def coverage(folder):
    prompts, known = prior()
    rows = read(HERE / "benchmark.json")["cases"]
    previous = read(BENCH / "mc_harbor/results/v4/combined.json")["cases"]
    old_fixtures = [c["fixture"] for c in previous]
    old_fixtures.extend(
        json.loads(line)["fixture"] for line in (BENCH / "training_data/v4.jsonl").read_text().splitlines()
    )
    design = read(BENCH / "generalization/results/design.json")
    old_fixtures.extend(c["fixture"] for group in design["layouts"].values() for c in group)
    old_geometry = set(map(geometry, old_fixtures))
    fixtures = {r["site"]: r["fixture"] for r in rows}
    seen = get_starts(folder, rows)
    unmodified = {
        module.__name__.split(".")[-1] + "-" + name: f
        for module in GROUPS
        for name, f, _ in module.sites()
    }
    assert set(unmodified) == set(seen) == set(fixtures)
    distances = {}
    known_ints = [int.from_bytes(v, "little") for v in known]
    for site, vector in seen.items():
        value = int.from_bytes(vector, "little")
        distances[site] = min((value ^ other).bit_count() for other in known_ints)
    return dict(
        original319=describe(previous),
        contrast480=describe(rows),
        shared_normalized_prompts=sorted(r["id"] for r in rows if norm(r["fixture"]["goal"]) in prompts),
        live_model_sessions=3 * len(rows),
        sites=len(seen),
        unique_live_vectors=len(set(seen.values())),
        novel_live_vectors=len(set(seen.values()) - known),
        prior_start_vectors=len(known),
        planned_vs_live_mismatches=sorted(site for site, f in fixtures.items() if bits(f) != seen[site]),
        closest_prior_bit_distance=dict(sorted(Counter(distances.values()).items())),
        distance_by_site=distances,
        unmodified_geometries=len(set(map(geometry, unmodified.values()))),
        new_geometries_before_floor_changes=len(set(map(geometry, unmodified.values())) - old_geometry),
        new_geometries_after_floor_changes=len(set(map(geometry, fixtures.values())) - old_geometry),
        floor_changes={
            site: f["blocks"][len(unmodified[site]["blocks"]):]
            for site, f in fixtures.items() if f["blocks"] != unmodified[site]["blocks"]
        },
        reference_paths=len({tuple(r["plan"]) for r in rows}),
        reference_calls=dict(sorted(Counter(len(r["plan"]) - 1 for r in rows).items())),
        reference_first_choices=dict(sorted(Counter(
            len({r["plan"][0] for r in rows if r["site"] == site}) for site in seen
        ).items())),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", default="contrast480")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__ or not re.fullmatch("[a-zA-Z0-9_-]{1,42}", args.run):
        parser.error("Use a valid run ID and enable assertions.")
    dest = RESULTS / args.run / "coverage.json"
    data = coverage(dest.parent)
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if args.check:
        assert dest.read_text() == payload
    else:
        dest.write_text(payload)
    print({k: v for k, v in data.items() if k != "distance_by_site"})
