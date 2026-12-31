"""Isolate benchmark fingerprints, validate teacher contracts and build the V7 splits."""
import argparse
from collections import Counter
import json
from hashlib import sha256
from pathlib import Path

from ..v5.data import FROZEN, HOLDOUT, identifiers, norm
from ..world import World, compact
from .common import DATA, EPISODES, HERE, digest, legacy, parent, read, setup
from .rules import TRAIN, DEV, groups, verify

PREVIOUS = HERE.parent/"v6/sealed/benchmark.json"
SEAL6 = "c805ee763896145bf2e322fa3a602e1d49d88f44dc708e183b4a299dd896ff5b"
SEAL = HERE/"sealed/manifest.json"


def h(value):
    return sha256(value if isinstance(value,bytes) else value.encode()).hexdigest()


def keys(f):
    geo,v = identifiers(f)
    return h(compact(geo)), h(v)


def phrases(choice):
    return [choice["goal"],*choice.get("rewrites",[])]


def protected():
    # Reduce both historical suites to exclusions only. Never read new sealed
    # cases, evaluator source, live outcomes or actions when preparing data.
    result = {}
    for name,path,expected,n in (("contrast",HOLDOUT,FROZEN,480),("sealed",PREVIOUS,SEAL6,120)):
        assert digest(path)==expected
        fs = [r["fixture"] for r in read(path)["cases"]]
        geo,vec = zip(*(keys(f) for f in fs))
        words = {h(norm(f["goal"])) for f in fs}
        assert len(words)==n
        result[name] = set(geo),set(vec),words
    info = read(SEAL)
    result["rules"] = tuple(set(info[k+"_hashes"]) for k in ("geometry","vector","prompt"))
    assert len(result["rules"][2])==160
    return result


def write(path,blob,check):
    if check or path.exists():
        assert path.read_bytes()==blob, path
    else:
        path.write_bytes(blob)


def build(check):
    setup()
    DATA.mkdir(exist_ok=True)
    protect = protected()
    geo,vec,words = (set.union(*(p[i] for p in protect.values())) for i in range(3))
    inherited = [set(),set(),set()]
    for part in ("train","dev"):
        for _,f,c,_ in legacy(part):
            g,v = keys(f)
            inherited[0].add(g)
            inherited[1].add(v)
            inherited[2].update(h(norm(goal)) for goal in phrases(c))
    overlap = {name:[len(a&b) for a,b in zip(inherited,values)]
               for name,values in protect.items()}
    assert not any(any(row) for row in overlap.values()), overlap
    # Original benchmark is only a retention check, with inherited overlap.
    from ..mc_harbor.v4 import suites
    original = [r["fixture"] for rows,_ in suites().values() for r in rows]
    words.update(h(norm(f["goal"])) for f in original)
    for f in original:
        g,v = keys(f)
        geo.add(g)
        vec.add(v)

    blocked = Counter()
    table,files,registered = {},{},{}
    for split in ("train","layout","rule"):
        cases, rules, sizes = [], Counter(), Counter()
        sites,starts,requests = set(),set(),set()
        steps = 0
        for row in groups(split):
            f = row["fixture"]
            assert "goal" not in f
            g,v = keys(f)
            commands = [c["plan"] for c in row["choices"]]
            texts = [h(norm(goal)) for c in row["choices"] for goal in phrases(c)]
            if g in geo or v in vec or set(texts)&words:
                blocked[split] += 1
                continue
            assert g not in sites and len(set(texts))==len(texts)
            sites.add(g)
            starts.add(v)
            requests.update(texts)
            for c,plan in zip(row["choices"],commands,strict=True):
                w = World(f)
                assert plan[-1]=="stop" and len(plan)<=f["budget"]
                for a in plan:
                    assert w.step(a),(row["site"],a)
                assert verify(f,c,w),(row["site"],c["rule"])
                steps += len(plan)
                rules[c["rule"]] += 1
            sizes[len(commands)] += 1
            cases.append(row)
        geo.update(sites)
        vec.update(starts)
        if split=="train":
            # Reuse of wording on the layout split is intentional.
            training_requests = requests
        if split=="rule":
            assert not training_requests & requests
            assert not inherited[2]&requests
        assert set(rules)==set(sum((DEV if split=="rule" else TRAIN).values(),()))
        name = split+".jsonl"
        blob = "".join(compact(row)+"\n" for row in cases).encode()
        write(DATA/name,blob,check)
        files[name]=h(blob)
        registered[split]=set(rules)
        table[split]=dict(sites=len(cases),vectors=len(starts),normalized_requests=len(requests),
                          goals=sum(rules.values()),decisions=steps,per_rule=rules,choices_per_site=sizes)
        print(split,len(cases),"sites",sum(rules.values()),"episodes",steps,"steps",flush=True)
    assert registered["train"]==registered["layout"] and not registered["rule"]&registered["train"]
    report = dict(files=files,splits=table,discarded_sites=blocked,source=digest(Path(__file__)),
                  generator=digest(HERE/"rules.py"),parent=digest(parent.WEIGHTS),replay=digest(EPISODES),
                  contrast=FROZEN,sealed=SEAL6,rules=read(SEAL)["sha256"],seal_manifest=digest(SEAL),
                  overlap_fields=["geometry","initial_197_bits","normalized_request"],
                  inherited_intersections=overlap,
                  new_intersections={k:[0,0,0] for k in protect})
    write(DATA/"manifest.json",(json.dumps(report,indent=2,sort_keys=True)+"\n").encode(),check)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
