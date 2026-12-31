"""Post-seal fingerprint comparison. No benchmark cases, weights, or model outputs."""
from hashlib import sha256
import gzip
import json
from pathlib import Path

from ...v5.data import identifiers, norm
from ...world import compact

HERE = Path(__file__).resolve().parent
PINNED = {
    "sealed/manifest.json":"59a4ef280f14bb6aaccb9c4cd5c185844e1824c3f65053c329d47aa27ff80bd9",
    "training.jsonl.gz":"7a9ea77123d75f6148d51a91d9b18d6b16ee5f4fff42927efb4a7ae48525b3ee",
    "development.jsonl.gz":"53c7d540604a0a97c974c61051a4a409bc6d324c38dab265750cabc06ab209dd",
}


def digest(data):
    return sha256(data).hexdigest()


def audit():
    for name,expected in PINNED.items():
        if digest((HERE.parent/name).read_bytes())!=expected:
            raise ValueError(("File changed",name))
    meta = json.loads((HERE/"manifest.json").read_bytes())
    with gzip.open(HERE.parent/"training.jsonl.gz") as src:
        training = [digest(norm(c["goal"]).encode()) for c in map(json.loads,src)]
    development,geometry,vectors = [],[],[]
    with gzip.open(HERE.parent/"development.jsonl.gz") as src:
        for case in map(json.loads,src):
            if len(case["goals"])!=2 or len(case["worlds"])!=2:
                raise ValueError("Expected two prompts and two worlds")
            development.extend(digest(norm(g).encode()) for g in case["goals"])
            for f in case["worlds"]:
                g,v = identifiers(f)
                geometry.append(digest(compact(g).encode()))
                vectors.append(digest(v))
    if [len(training),len(development),len(geometry),len(vectors)]!=[24000,640,640,640]:
        raise ValueError("Unexpected input size")
    report = {}
    for name,source,field in (("training",training,"prompt"),("development",development,"prompt"),
                              ("geometry",geometry,"geometry"),("legacy_197",vectors,"vector")):
        overlap = set(source).intersection(meta[field+"_hashes"])
        report[name] = dict(n=len(source),unique=len(set(source)),overlaps=len(overlap))
    if any(row["overlaps"] for row in report.values()):
        raise ValueError(("Seal overlap",report))
    return report


if __name__=="__main__":
    print(json.dumps(audit(),indent=2,sort_keys=True))
