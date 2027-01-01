"""Freeze immutable artifacts using only simulated development rollouts."""
import json
import sys
from ..world import compact
from ..v7.data import keys
from ..v8.corpus import digest
from ..v10.development import footprint
from .fit import checkpoint
from .language import HERE,DEV,CACHE,FILES,load,exclusions,h,norm,read,store
from .policy import PARENT
from .port.export import candidate,charged


def audit():
    geo,vec,prompts,panels=exclusions()
    dev=load(DEV)
    hashes=[h(norm(r["goal"])) for f in FILES for r in load(f)]
    assert len(hashes)==60000
    hashes.extend(h(norm(g)) for row in dev for g in row["goals"])
    assert len(hashes)==len(set(hashes))==60512 and prompts.isdisjoint(hashes)
    for row in dev:
        for f in row["worlds"]:
            a,b=keys(f)
            assert a not in geo and b not in vec and footprint(f) not in panels
    return dict(training=60000,dev=512,overlaps=0)


def rank(c):
    return c["dev"]["complete"],c["dev"]["passed"],-c["version"]


def decide(candidates):
    assert candidates[0]["version"]==26 and candidates[0]["eligible"]
    best=candidates[0]
    streak=0
    progress=[]
    for row in candidates[1:]:
        assert streak<2,"Already stopped"
        gain=0
        if row["eligible"] and rank(row)>rank(best):
            gain=row["dev"]["complete"]-best["dev"]["complete"]
            best=row
        streak=streak+1 if gain*100<256 else 0
        progress.append(dict(version=row["version"],gain=gain,leader=best["version"],streak=streak))
    if streak<2:
        raise ValueError("Continue development")
    return best,max((c for c in candidates[1:] if c["eligible"]),key=rank),progress


def main(last,check=False):
    results=[read(CACHE/f"eval-{v}.json") for v in (23,*range(26,last+1))]
    base=results[0]["summary"]
    assert base["weights"]==digest(PARENT)=="89bd637a47db486d55af0b6f3ccc6a36c1457d1af579425cea7c8989b974225b"
    candidates=[o["summary"] for o in results[1:]]
    best,challenger,progress=decide(candidates)
    print("Selected",best["version"],progress,flush=True)
    checks=audit()
    (HERE/"iterations").mkdir(exist_ok=True)
    for v,row in enumerate(candidates,26):
        src=checkpoint(v)
        assert row["version"]==v and row["weights"]==digest(src)
        assert row["training"]==read(src.with_suffix(".json"))
        assert row["bytes"]==charged(candidate(src))
        for name,sha in row["training"]["training"].items():
            assert digest(HERE/name)==sha
        dest=HERE/{26:"policy.npz",challenger["version"]:"challenger.npz"}.get(v,f"iterations/v{v}.npz")
        if check or dest.exists():
            assert dest.read_bytes()==src.read_bytes()
        else:
            dest.write_bytes(src.read_bytes())
    logs={f'v{r["summary"]["version"]}':dict(dev=r["dev"],earlier=r["earlier"]) for r in results}
    store(HERE/"decisions.json.gz",compact(logs),check)
    pin=["PROTOCOL.md","policy.py","logic.py","language.py","development.py","fit.py",
         "measure.py","select.py","train.sh","sealed/manifest.json","port/math.lua","port/product.txt",
         "port/missing.txt","port/export.py","decisions.json.gz","../v17/freeze.json","../v17/policy.py",
         "../v17/frame.py","../v17/challenger.npz","../v17/development.jsonl.gz",
         "../v17/language.py",*[p.name for p in (*FILES,DEV)]]
    freeze=dict(v23=base,candidates=candidates,progress=progress,exclusion=checks,
                winner="v"+str(best["version"]),challenger="v"+str(challenger["version"]),
                checkpoint_sha256=digest(HERE/"policy.npz"),challenger_sha256=digest(HERE/"challenger.npz"),
                sha256={k:digest(HERE/k) for k in pin})
    store(HERE/"freeze.json",json.dumps(freeze,sort_keys=True,indent=2)+"\n",check)
    print("Freeze",digest(HERE/"freeze.json"),flush=True)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    main(int(sys.argv[1]),"--check" in sys.argv)
