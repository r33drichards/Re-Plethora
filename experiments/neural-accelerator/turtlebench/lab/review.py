"""Recreate the self-contained, offline experiment viewer from released evidence."""
from collections import defaultdict
import json
from pathlib import Path
import sys

from ..v8.spatial import JOBS

HERE = Path(__file__).parent


def read(path):
    return json.loads((HERE/path).read_text())


def report():
    root = Path("results/lablive")
    summary = read(root/"comparison.json")
    cross = read("results/labcross/summary.json")
    runs = {k: {r["id"]: r for r in read(root/f"blind/{k}/combined.json")["cases"]}
            for k in ("trial", "v8", "reference")}
    matches = defaultdict(list)
    for row in read("blind/benchmark.json")["cases"]:
        key = row["id"]
        data = dict(id=key, goal=row["fixture"]["goal"], target=JOBS[row["job"]],
                    novel=row["novel"], group=row["group"], family=row["family"])
        for model, results in runs.items():
            event = results[key]
            steps = event["trace"]
            data[model] = dict(actions=[s["action"] for s in steps], passed=event["success"],
                               opening=steps[0].get("routing"))
            if model == "trial":
                data["obs"] = steps[0]["obs"]
            assert data[model]["passed"] == cross[model]["cases"][key]["passed"]
        matches[row["pair"], row["slot"]].append(data)
    assert len(matches) == 48 and all(len(pair) == 2 and pair[0]["goal"] == pair[1]["goal"]
                                      for pair in matches.values())
    suites = []
    for name in ("original", "contrast", "sealed", "rules", "transfer", "blind"):
        s = summary["suites"][name]
        result = {k: s["models"][k]["passed"] for k in ("trial", "v8")}
        suites.append(dict(label=name.title(), **result, **s["paired"]["trial-v8"]))
    rules = read(root/"rules/trial/combined.json")["cases"]
    prior = read("../v8/results/v8live/rules/v8/combined.json")["cases"]
    changes = []
    for old, new in zip(prior, rules, strict=True):
        assert new["id"] == old["id"] and old["fixture"] == new["fixture"]
        if new["success"] == old["success"]:
            continue
        assert old["trace"][0]["obs"] == new["trace"][0]["obs"]
        change = dict(id=new["id"], goal=new["fixture"]["goal"], obs=new["trace"][0]["obs"])
        for k, r in (("v8", old), ("trial", new)):
            change[k] = dict(passed=r["success"], opening=r["trace"][0]["routing"],
                             actions=[s["action"] for s in r["trace"]])
        changes.append(change)
    assert len(changes) == 3 and sum(v["trial"]["passed"] for v in changes) == 1
    for a, b in [("v8", "motor"), ("reader", "trial")]:
        assert all(cross[a]["cases"][k]["passed"] == cross[b]["cases"][k]["passed"]
                   for k in runs["v8"])
    return dict(changes=changes, ledger=read("ledger.json"), pairs=list(matches.values()), suites=suites,
                cross={k: [v["passed"], v["both"]] for k, v in cross.items()},
                onboard=read("port/evidence/summary.json")["cases"])


if __name__ == "__main__":
    text = (HERE/"review.template").read_text().replace(
        "__EVIDENCE__", json.dumps(report(), separators=(",", ":")).replace("<", "\\u003c"))
    path = HERE/"index.html"
    if "--check" in sys.argv:
        assert path.read_text() == text
    else:
        path.write_text(text)
