"""Recheck split boundaries directly from all nine datasets after the freeze."""
import json
import sys

from ..v7.data import keys
from .development import footprint
from .jobs import HERE, datasets, read
from .language import FILES, DEV, h, load, norm


from .curriculum import EXTRA


def check():
    goals = lambda seq:{h(norm(text)) for text in seq}
    dev = load(DEV)
    train = goals(row["goal"] for f in (*FILES,EXTRA) for row in load(f))
    prompts = goals(text for row in dev for text in row["goals"])
    assert len(train)==58000 and len(prompts)==512 and not train & prompts
    layouts, vectors, panels = set(),set(),set()
    for row in dev:
        for f in row["worlds"]:
            g,v = keys(f)
            layouts.add(g)
            vectors.add(v)
            panels.add(footprint(f))
    report = {}
    for name, rows in datasets().items():
        tests = [r["fixture"] for r in rows]
        texts = goals(f["goal"] for f in tests)
        scene, vector = zip(*(keys(f) for f in tests))
        overlaps = dict(training_prompts=len(train & texts),dev_prompts=len(prompts & texts),
                        dev_geometry=len(layouts.intersection(scene)),dev_vectors=len(vectors.intersection(vector)))
        if name=="grammar":
            overlaps["dev_panels"] = len(panels.intersection(footprint(f) for f in tests))
        assert not any(overlaps.values()), (name,overlaps)
        report[name] = dict(episodes=len(rows),unique_prompts=len(texts),overlaps=overlaps)
    assert len(report)==9 and sum(r["episodes"] for r in report.values())==2071
    return report


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    result = check()
    dest = HERE/"splits.json"
    if "--check" in sys.argv:
        assert read(dest)==result
    else:
        with dest.open("x") as out:
            out.write(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print({name:item["overlaps"] for name,item in result.items()})
