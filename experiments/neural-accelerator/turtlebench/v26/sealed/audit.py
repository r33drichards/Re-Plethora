"""Independent exclusion checks. Never read model outputs or evaluation labels."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

from ...v5.data import identifiers, norm
from ...world import compact
from .design import fragments

HERE = Path(__file__).resolve().parent
SEAL = "05500f4ba9bba8b66e2ae30f2238dde3942b3f12d2f9cfb1397d2494f51c75fe"
REPORT = HERE/"audit.json"


def digest(data):
    return sha256(data).hexdigest()


def audit(training_only=False):
    manifest = (HERE/"manifest.json").read_bytes()
    if digest(manifest)!=SEAL:
        raise ValueError("Seal changed")
    meta = json.loads(manifest)
    if digest((HERE/"benchmark.json").read_bytes())!=meta["sha256"]:
        raise ValueError("Sealed data changed")
    for name,stamp in meta["source_sha256"].items():
        if digest((HERE/name).read_bytes())!=stamp:
            raise ValueError(("Changed seal source",name))
    conditions,cues = fragments()
    if sorted(digest(x.encode()) for x in conditions)!=meta["condition_hashes"]:
        raise ValueError("Condition signatures changed")
    if sorted(digest(x.encode()) for x in cues)!=meta["cue_hashes"]:
        raise ValueError("Action cue signatures changed")
    training,development,geometry,vectors,panels = [],[],[],[],[]
    hashes,report = {},{}
    files = sorted(HERE.parent.glob("training-*.jsonl.gz"),key=lambda p: int(p.name.split("-")[1].split(".")[0]))
    if [p.name for p in files]!=[f"training-{i}.jsonl.gz" for i in range(1,len(files)+1)]:
        raise ValueError("Expected contiguous corpus partitions")
    for path in files:
        hashes[path.name] = digest(path.read_bytes())
        with gzip.open(path) as src:
            training.extend(norm(row["goal"]) for row in map(json.loads,src))
    if not training:
        raise ValueError("Empty training set")
    if not training_only:
        dev = HERE.parent/"development.jsonl.gz"
        hashes[dev.name] = digest(dev.read_bytes())
        with gzip.open(dev) as src:
            for row in map(json.loads,src):
                if len(row["goals"])!=2 or len(row["worlds"])!=2:
                    raise ValueError("Expected two prompts and two worlds")
                development.extend(norm(g) for g in row["goals"])
                for f in row["worlds"]:
                    g,v = identifiers(f)
                    patch = sorted((d,c) for c,y,d,air in g[0] if y==0 and 3<=d<=5 and -2<=c<=2 and not air)
                    panels.append(digest(compact(patch).encode()))
                    geometry.append(digest(compact(g).encode()))
                    vectors.append(digest(v))
        if not development:
            raise ValueError("Empty development set")
    for name,source,field in (("training",training,"prompt"),("development",development,"prompt"),
                              ("geometry",geometry,"geometry"),("legacy_197",vectors,"vector"),
                              ("panel",panels,"panel")):
        if not source:
            continue
        values = {digest(s.encode()) for s in source} if field=="prompt" else set(source)
        overlap = values.intersection(meta[field+"_hashes"])
        report[name] = dict(n=len(source),unique=len(values),overlaps=len(overlap))
    if any(row["overlaps"] for row in report.values()):
        raise ValueError(("Seal overlap",report))
    # Exact phrases are reported separately. Shared vocabulary is intentional.
    merged = "|".join(training+development)
    for name,frames in (("condition_fragments",conditions),("cue_fragments",cues)):
        report[name] = dict(n=len(frames),overlaps=sum(frame in merged for frame in frames))
    return dict(seal=SEAL,sha256=hashes,checks=report)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    opts = p.add_mutually_exclusive_group()
    opts.add_argument("--training-only",action="store_true")
    opts.add_argument("--record",action="store_true")
    opts.add_argument("--check",action="store_true")
    args = p.parse_args()
    summary = json.dumps(audit(args.training_only),indent=2,sort_keys=True)+"\n"
    if args.record:
        with REPORT.open("x") as out:
            out.write(summary)
    if args.check and summary!=REPORT.read_text():
        raise ValueError("Exclusion report changed")
    print(summary,end="")
