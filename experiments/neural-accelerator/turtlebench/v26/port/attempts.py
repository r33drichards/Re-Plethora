"""Build the chronological index of every on-turtle launch, including startup failures."""
import argparse
import re
from collections import Counter

from .audit import lines, save
from .audit_startup import audit as startup
from .export import CASES, FREEZE, HERE, ROOT, charged, digest, evidence, files, manifest, read


def load_cost(challenger):
    # policy.lua calls string.unpack exactly once per scalar in H.fields.
    disk = dict(files(challenger=challenger))
    assert manifest(disk.items()) == read(evidence(challenger)/CASES[0]/"disk_after.json")
    fields = re.findall(r'\{"([^"]+)","([^"]+)",(\d+)\}', disk["layout.lua"].decode())
    widths = {"<f":4, "<d":8, "B":1}
    size = sum(widths[fmt]*int(n) for _,fmt,n in fields)
    assert size == len(disk["controllers.bin"])
    return dict(charged_bytes=charged(disk), controller_bytes=size,
                controller_unpack_calls=sum(int(n) for _,_,n in fields),
                new_reader_scalars=sum(int(n) for key,_,n in fields if key.startswith("arithmetic.reader.")))


def index():
    labels = ["v26", read(FREEZE)["challenger"]]
    rows = []
    def record(folder, challenger, row, outcome):
        mount, *_, finish = lines(folder/"onboard.jsonl")
        assert mount["event"] == "mount" and finish["event"] == "finish"
        assert outcome == "startup_failed" or row["decisions"] > 0
        rows.append(dict(profile=labels[challenger], case=row["case"], outcome=outcome,
                         mounted_utc_ms=mount["utc_ms"], elapsed_ms=finish["ms"],
                         decisions=row["decisions"], commands=row["commands"],
                         reason=finish.get("reason"), evidence=folder.relative_to(HERE).as_posix()))
    for challenger in (False, True):
        base = evidence(challenger)
        cases = read(base/"summary.json")["cases"]
        assert tuple(c["case"] for c in cases) == CASES
        for row in cases:
            record(base/row["case"], challenger, row, "passed" if row["passed"] else "failed")
    for path in sorted((HERE/"startup-failures").iterdir()):
        row = read(path/"summary.json")
        challenger = row["challenger"]
        folder = path/row["case"]
        assert row == startup(folder, challenger)
        repeated = evidence(challenger)/row["case"]
        for name in ("payload.json", "disk_after.json", "build.json", "fixture.json"):
            assert read(folder/name) == read(repeated/name)
        assert lines(folder/"onboard.jsonl")[0]["utc_ms"] < lines(repeated/"onboard.jsonl")[0]["utc_ms"]
        record(folder, challenger, row, "startup_failed")
    rows.sort(key=lambda r: r["mounted_utc_ms"])
    assert len({r["mounted_utc_ms"] for r in rows}) == len(rows)
    return dict(loader={label:load_cost(bool(i)) for i,label in enumerate(labels)},
                launches=len(rows), outcomes=dict(Counter(r["outcome"] for r in rows)),
                note="Repeat only recorded startup failures before sensing and inference. "
                     "Each retry uses the same disk, mod, startup and fixture hashes.",
                attempts=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--local", action="store_true", help="Compare every local v26-onboard-* run before archiving")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    result = index()
    if args.local:
        folders = list((ROOT/"deps").glob("v26-onboard-*"))
        actual = [digest(base/"world/computercraft/computer/42/onboard.jsonl") for base in folders]
        expected = [digest(HERE/row["evidence"]/"onboard.jsonl") for row in result["attempts"]]
        assert sorted(actual) == sorted(expected), "Local attempts do not match the archived trials"
    dst = HERE/"attempts.json"
    if args.check:
        assert result == read(dst)
    else:
        save(dst, result)
    print(result["outcomes"])
