"""Apply the published diminishing-returns rule using development rollouts only."""
import json
import sys
from .curriculum import EXTRA
from .development import exclusions, footprint
from .language import FILES, HERE, DEV, CACHE, load, store, read, h, norm
from .fit import checkpoint
from ..v7.data import keys
from ..v8.corpus import digest
from ..world import compact


def audit():
    geo,vec,texts,panels=exclusions()
    seen=set()
    for part in (*FILES,EXTRA):
        for item in load(part):
            key=h(norm(item["goal"]))
            assert key not in seen and key not in texts
            seen.add(key)
    assert len(seen)==58000
    for item in load(DEV):
        for s in item["goals"]:
            key=h(norm(s))
            assert key not in seen and key not in texts
            seen.add(key)
        for f in item["worlds"]:
            g,v=keys(f)
            assert g not in geo and v not in vec and footprint(f) not in panels
    assert len(seen)==58512
    return dict(training=58000,dev=512,overlaps=0)


def key(row):
    return row["dev"]["complete"],row["dev"]["passed"],-row["version"]


def decide(candidates):
    assert candidates[0]["eligible"] and candidates[0]["version"]==11
    best=candidates[0]
    streak=0
    progress=[]
    for row in candidates[1:]:
        assert streak<2, "Candidate after stopping point"
        gain=0
        if row["eligible"] and key(row)>key(best):
            gain=row["dev"]["complete"]-best["dev"]["complete"]
            best=row
        streak=streak+1 if gain*100<256 else 0
        progress.append(dict(version=row["version"],gain=gain,streak=streak,leader=best["version"]))
    if streak<2:
        raise ValueError("Continue development")
    return best,max((r for r in candidates[1:] if r["eligible"]),key=key),progress


def main(last,check):
    results=[read(CACHE/f"eval-{v}.json") for v in range(10,last+1)]
    control=results[0]["summary"]
    assert control["weights"]==digest(HERE.parent/"v10/policy.npz")
    candidates=[x["summary"] for x in results[1:]]
    for v,c in enumerate(candidates,11):
        assert c["version"]==v and c["weights"]==digest(checkpoint(v))
        assert c["training"]==read(checkpoint(v).with_suffix(".json"))
        for f,value in c["training"]["training"].items():
            assert digest(HERE/f)==value
    best,chosen,progress=decide(candidates)
    screen=audit()
    for v,name in ((11,"policy.npz"),(chosen["version"],"challenger.npz")):
        target=HERE/name
        if check or target.exists():
            assert target.read_bytes()==checkpoint(v).read_bytes()
        else:
            target.write_bytes(checkpoint(v).read_bytes())
    logs={f"v{i}":dict(dev=r["dev"],earlier=r["earlier"]) for i,r in enumerate(results,10)}
    store(HERE/"decisions.json.gz",compact(logs),check)
    inputs=["PROTOCOL.md","language.py","curriculum.py","development.py","policy.py","binding.py","fit.py",
            "measure.py","select.py","train.sh","decisions.json.gz","sealed/manifest.json","port/binding.lua",
            "port/spatial-goal.txt","../v10/policy.npz","../v10/policy.py","../v10/spatial.py","../v10/freeze.json",
            "../v9/policy.npz","../v9/slots.py","../v8/policy.npz","../lab/champion.npz","../v6/policy.npz",
            *[p.name for p in (*FILES,EXTRA,DEV)]]
    info=dict(v10=control,candidates=candidates,winner=f'v{best["version"]}',challenger=f'v{chosen["version"]}',
              progress=progress,exclusion=screen,checkpoint_sha256=digest(HERE/"policy.npz"),
              challenger_sha256=digest(HERE/"challenger.npz"),sha256={k:digest(HERE/k) for k in inputs})
    store(HERE/"freeze.json",json.dumps(info,sort_keys=True,indent=2)+"\n",check)
    print(info["winner"],info["progress"],info["checkpoint_sha256"],info["challenger_sha256"])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main(int(sys.argv[1]),"--check" in sys.argv)
