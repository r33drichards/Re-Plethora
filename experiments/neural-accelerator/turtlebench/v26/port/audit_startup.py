"""Archive and check watchdog errors before first observation, separately from decisions."""
import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from .audit import check_install, collect, lines, save, snapshot
from .export import CASES, HERE, ROOT, WEIGHTS, CHALLENGER_WEIGHTS, digest, read, specification


def audit(folder, challenger):
    case = folder.name
    assert case in CASES and (folder/"case.txt").read_text().strip() == case
    charged = check_install(folder, int(case[-1]), specification(case), challenger)
    assert not (folder/"sensors.jsonl").exists()
    rows = lines(folder/"onboard.jsonl")
    assert rows[0]["event"] == "mount" and rows[0]["capacity"] - rows[0]["free"] == charged
    events = [r["event"] for r in rows]
    assert events[-1] == "finish" and events[:-1] == ["mount","loaded","bound"][:len(events)-1]
    assert rows[-1]["status"] == "failure" and "Too long without yielding" in rows[-1]["reason"]
    assert rows[-1]["reason"] == (folder/"failed").read_text().strip()
    assert snapshot(folder/"before.json") == snapshot(folder/"after.json")
    test, = ElementTree.parse(folder/"gametest.xml").findall(".//testcase")
    assert test.get("name") == "onboard.trial" and test.find("failure") is not None
    assert "ONBOARD VERIFIED=false" in (folder/"server.log").read_text()
    assert int((folder/"exit.txt").read_text()) != 0
    return dict(case=case, challenger=challenger, events=events, outcome="startup_failed",
                checkpoint_sha256=digest(CHALLENGER_WEIGHTS if challenger else WEIGHTS),
                reason=rows[-1]["reason"], elapsed_ms=rows[-1]["ms"], charged=charged,
                decisions=0, commands=0, sensors=0, changed_world=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", metavar="NAME")
    parser.add_argument("--challenger", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    archive = HERE/"startup-failures"
    if args.collect:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", args.collect):
            raise ValueError("Invalid GameTest name")
        case = (ROOT/"deps"/("v26-onboard-"+args.collect)/"case.txt").read_text().strip()
        if case not in CASES:
            raise ValueError("Unexpected case")
        archive.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=archive) as tmp:
            stage = Path(tmp)/"evidence"
            stage.mkdir()
            collect(args.collect, stage/case, preflight=True)
            save(stage/"summary.json", audit(stage/case, args.challenger))
            stage.rename(archive/args.collect)
    for folder in sorted(archive.iterdir()):
        saved = read(folder/"summary.json")
        assert saved == audit(folder/saved["case"], saved["challenger"])
        print(folder.name, json.dumps(saved))
