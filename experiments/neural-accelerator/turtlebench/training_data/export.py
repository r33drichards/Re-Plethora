"""Reproduce the four synthetic teacher corpora without running inference or training."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import itertools
import json
from pathlib import Path

import numpy as np

from .. import adapter, augment, calibrate, scenes
from ..beacon import train as builder
from ..world import ACTIONS, HEADINGS, World

ROOT = Path(__file__).resolve().parent
BENCH = ROOT.parent
REPORTS = {"v1": "models/adapter.json", "v2": "models/robust.json",
           "v3": "models/calibrated.json", "beacon": "beacon/builder.json"}


def read(relative):
    return json.loads((BENCH / relative).read_text())


def entry(name, index, family, fixture, goals, plan, source_id=None):
    # The teacher loops over its wording table. The fixture's original goal is
    # unused and can even belong to another family on paired-intent examples.
    hardware = {k: v for k, v in fixture.items() if k != "goal"}
    record = dict(id=f"{name}-{index:04d}", family=family, fixture=hardware,
                  goals=list(goals), plan=list(plan))
    if source_id is not None:
        record["source_id"] = source_id
    return record


def adapter_rows(name):
    if name == "v1":
        words = {tag: choices[:2] for tag, choices in scenes.GOALS.items()}
        rows = list(scenes.dataset("train"))
    else:
        words = augment.wordings()
        rows = list(augment.trajectories())
        if name == "v3":
            rows.extend(calibrate.near_empty())
    return [entry(name, i, row["family"], row["fixture"], words[row["family"]],
                  row["plan"], row.get("id")) for i, row in enumerate(rows)]


def beacon_rows(report):
    rows = []
    for heading, material in zip(report["training_headings"], report["training_materials"], strict=True):
        for count in report["preplaced_counts"]:
            for partial in itertools.combinations(range(1, 9), count):
                fixture = builder.layout(HEADINGS.index(heading), material, partial)
                world = builder.Practice(fixture)
                plan = []
                for action in builder.demonstrate(world):
                    plan.append(action)
                    assert world.step(action)
                assert world.stopped and not world.items and len(world.blocks) == 10
                rows.append(entry("beacon", len(rows), "beacon-build", fixture, [], plan))
    return rows


def validate(name, rows):
    """Replay labels in order and compare with the trainers and saved fit reports."""
    report = read(REPORTS[name])
    beacon = name == "beacon"
    teacher, expanded, families = Counter(), Counter(), Counter()
    feature_rows, labels = [], []
    teacher_hash = sha256()
    for i, row in enumerate(rows):
        assert row["id"] == f"{name}-{i:04d}"
        assert len(row["goals"]) == (0 if beacon else 2 if name == "v1" else 6)
        assert row["plan"][-1] == "stop" and row["plan"].count("stop") == 1
        families[row["family"]] += 1
        world = (builder.Practice if beacon else World)(row["fixture"])
        for action in row["plan"]:
            observer = world.observe()
            teacher[action] += 1
            expanded[action] += max(len(row["goals"]), 1)
            if beacon:
                vector = builder.features(observer)
                feature_rows.append(vector)
                labels.append(ACTIONS.index(action))
            else:
                vector = adapter.features(observer, range_aware=(name != "v1"))
                assert len(vector) == 146
            # One entry per decision, before wording expansion or beacon deduplication.
            teacher_hash.update(bytes(map(int, vector)) + bytes([ACTIONS.index(action)]))
            assert world.step(action), (row["id"], action, world.errors)
        assert world.stopped and not world.errors
    steps = sum(teacher.values())
    examples = sum(expanded.values())
    fit_count = examples
    if beacon:
        # Independently call the exact data() used by train.py. This catches
        # material, route, loop-order and feature discrepancies before fitting.
        n, x, y = builder.data()
        assert n == len(rows) == report["demonstration_worlds"]
        assert steps == report["decisions"]
        np.testing.assert_array_equal(np.asarray(feature_rows, dtype=np.float32), x)
        np.testing.assert_array_equal(np.asarray(labels), y)
        _, keep = np.unique(np.column_stack((x, y)), axis=0, return_index=True)
        fit_count = len(keep)
        assert fit_count == report["unique_feature_label_pairs"] == len(np.unique(x, axis=0))
        fit_labels = Counter(ACTIONS[y[k]] for k in keep)
    else:
        assert steps == report["teacher_steps"] and examples == report["examples"]
        if name == "v3":
            replay = len(list(augment.trajectories()))
            assert report["replay"] == replay and report["new"] == len(rows) - replay
        else:
            assert len(rows) == report["train_episodes"]
            assert expanded == Counter(report["class_counts"])
        fit_labels = expanded
    return dict(trajectories=len(rows), teacher_steps=steps, expanded_examples=examples,
                fit_rows=fit_count, unique_goals=len({s for r in rows for s in r["goals"]}),
                family_trajectories=dict(sorted(families.items())),
                teacher_labels={a: teacher[a] for a in ACTIONS},
                fit_labels={a: fit_labels[a] for a in ACTIONS},
                feature_label_sha256=teacher_hash.hexdigest(), report=REPORTS[name])


def generate():
    files, profiles = {}, {}
    for name in REPORTS:
        rows = beacon_rows(read(REPORTS[name])) if name == "beacon" else adapter_rows(name)
        if name == "v3":
            # V3 starts with an exact replay of V2, then adds near-empty routes.
            for original, replay in zip(files["v2.jsonl"].splitlines(), rows):
                a = json.loads(original)
                assert {**a, "id": replay["id"]} == replay
        filename = name + ".jsonl"
        data = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":"))+"\n" for r in rows).encode()
        files[filename] = data
        # Validate the actual serialized representation so no hidden Python
        # value or discarded field can affect the reconstructed observations.
        summary = validate(name, [json.loads(line) for line in data.splitlines()])
        profiles[name] = dict(file=filename, bytes=len(data), sha256=sha256(data).hexdigest(), **summary)
    manifest = dict(schema=1, actions=ACTIONS, profiles=profiles)
    files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2)+"\n").encode()
    return files, profiles


def main():
    if not __debug__:
        raise RuntimeError("Omit -O. The exporter uses assertions to check the training sources.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the checked-in bytes without writing")
    args = parser.parse_args()
    files, profiles = generate()
    for filename, data in files.items():
        path = ROOT / filename
        if args.check:
            if not path.exists() or path.read_bytes() != data:
                raise ValueError(f"Export mismatch in {path}")
        else:
            path.write_bytes(data)
    for name, p in profiles.items():
        print(f"{name}: {p['trajectories']} trajectories, {p['teacher_steps']} decisions, "
              f"{p['fit_rows']} rows per epoch")
    print("Checked" if args.check else "Wrote", sum(map(len, files.values())), "bytes")


if __name__ == "__main__":
    main()
