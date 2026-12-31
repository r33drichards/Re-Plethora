"""Read V10 exclusion fields and the sealed fingerprints, without answer or result access."""
from hashlib import sha256
import gzip
import json
from pathlib import Path

from ...v5.data import identifiers, norm
from ...world import compact

HERE = Path(__file__).resolve().parent
SEAL = "32456cc5de7aff505550e848390d6e3df5a9f1ce3dcaa7d36103a4fa6020668b"


def digest(data):
    return sha256(data).hexdigest()


def audit():
    manifest = (HERE/"manifest.json").read_bytes()
    if digest(manifest)!=SEAL:
        raise ValueError("Seal changed")
    meta = json.loads(manifest)
    train = HERE.parent/"training.jsonl.gz"
    dev = HERE.parent/"development.jsonl.gz"
    hashes = {p.name:digest(p.read_bytes()) for p in (train,dev)}
    if hashes != {
        "training.jsonl.gz":"6e0a6fb2399b371e5330067c4c6fde1fca59174e9b623cf1ca9fe96ecb566c12",
        "development.jsonl.gz":"84c0cd0ae4e8ad653a75399476709945646a6cf7c6133acea5811a12dcc60d31",
    }:
        raise ValueError("Changed V10 corpus")
    with gzip.open(train) as src:
        training = [digest(norm(c["goal"]).encode()) for c in map(json.loads,src)]
    development,geometry,vectors,panels = [],[],[],[]
    with gzip.open(dev) as src:
        for case in map(json.loads,src):
            if len(case["goals"])!=2 or len(case["worlds"])!=2:
                raise ValueError("Expected two prompts and two worlds")
            development.extend(digest(norm(g).encode()) for g in case["goals"])
            for f in case["worlds"]:
                g,v = identifiers(f)
                patch = sorted((d,c) for c,y,d,air in g[0] if y==0 and 3<=d<=5 and -2<=c<=2 and not air)
                panels.append(digest(compact(patch).encode()))
                geometry.append(digest(compact(g).encode()))
                vectors.append(digest(v))
    if not training or not development:
        raise ValueError("Empty V10 corpus")
    report = {}
    for name,source,field in (("training",training,"prompt"),("development",development,"prompt"),
                              ("geometry",geometry,"geometry"),("legacy_197",vectors,"vector"),
                              ("panel",panels,"panel")):
        overlap = set(source).intersection(meta[field+"_hashes"])
        report[name] = dict(n=len(source),unique=len(set(source)),overlaps=len(overlap))
    if any(row["overlaps"] for row in report.values()):
        raise ValueError(("Seal overlap",report))
    return dict(sha256=hashes,checks=report)


if __name__=="__main__":
    print(json.dumps(audit(),indent=2,sort_keys=True))
