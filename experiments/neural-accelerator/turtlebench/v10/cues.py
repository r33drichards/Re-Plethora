"""Post-hoc slot diagnostic. Delete c.if after parsing and rescore the frozen head only."""
from collections import Counter
import gzip
import json
import sys

import torch

from ..v9.slots import features, structure, words
from ..v9.language import TRAIN as V9
from .language import TRAIN as V10
from .jobs import HERE, read, frozen
from .policy import Policy


def ablate(stream):
    return [s for s in stream if s!="c.if"]


def support(path):
    counts = Counter(valid=0, after_action=0, after_action_with_if=0)
    with gzip.open(path) as src:
        for row in map(json.loads,src):
            if row["blocked"]:
                continue
            s = structure(row["tags"],words(row["goal"]))
            counts["valid"] += 1
            for i,t in enumerate(s[:-1]):
                if t=="action":
                    counts["after_action"] += s[i+1] in ("c.yes","c.no")
                    counts["after_action_with_if"] += (s[i+1]=="c.if" and s[i+2] in ("c.yes","c.no"))
    return dict(counts)


@torch.inference_mode()
def analyze(folder):
    model = Policy()
    assert frozen()==read(HERE/"freeze.json")["checkpoint_sha256"]
    def assign(stream, surface):
        a,b = model.slot(torch.tensor(features(stream))).tolist()
        return surface[::-1] if a[1]+b[0]>a[0]+b[1] else surface

    rows = {r["id"]:r for r in read(folder/"spatial/v10/combined.json")["cases"]}
    items = []
    for prompt in read(HERE/"meaning.json")["models"]["v10"]["requests"]:
        if prompt["method"]!="spatial":
            continue
        a,b = [rows[e["id"]]["trace"][0]["routing"] for e in prompt["episodes"]]
        p = a["program"]
        assert p==b["program"]
        s,jobs = p["structure"],p["text_order"]
        after = assign(ablate(s),jobs)
        assert assign(s,jobs)==prompt["jobs"]
        items.append(dict(id=prompt["episodes"][0]["id"],stream=s,surface=jobs,
                          expected=prompt["expected_jobs"],held=prompt["jobs"],ablated=after,
                          before=prompt["binding_match"],after=after==prompt["expected_jobs"]))
    return dict(note="Exploratory head-only test on native V10 programs. No change to policy or live scores.",
                v9_train=support(V9),v10_train=support(V10), native=len(items),
                affected=sum("c.if" in r["stream"] for r in items),
                correct=sum(r["before"] for r in items),correct_after=sum(r["after"] for r in items),
                losses=sum(r["before"] and not r["after"] for r in items),
                gains=sum(not r["before"] and r["after"] for r in items),records=items)


def main():
    data = analyze(HERE/"results/v10live")
    print({k:v for k,v in data.items() if k!="records"})
    dest = HERE/"cues.json"
    if "--check" in sys.argv:
        assert read(dest)==data
    else:
        with dest.open("x") as out:
            out.write(json.dumps(data,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main()
