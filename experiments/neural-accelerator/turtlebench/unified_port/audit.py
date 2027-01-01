"""Offline Harbor receipt and deployment audit for the single V4 head."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import runpy
import sys

from .prepare import files, manifest, HERE


def read(path):
    return json.loads(path.read_text())


def task_digest(task, reference):
    """Recompute Harbor's local task digest, including the exact score file used."""
    digest = sha256()
    for name in ("environment/Dockerfile", "instruction.md", "task.toml",
                 "tests/check.py", "tests/expected.json", "tests/test.sh"):
        path = reference if name == "tests/expected.json" else task / name
        digest.update(f"{name}\0{sha256(path.read_bytes()).hexdigest()}\n".encode())
    return "sha256:" + digest.hexdigest()


def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled.")
    job=HERE/"results"/(sys.argv[1] if sys.argv[1:] else "tb-onboard-v4-native")
    trial,=job.glob("return-for-coal__*")
    data=read(trial/"agent/run.json")
    task=HERE/"tasks/return-for-coal"
    lock=read(trial/"lock.json")["task"]["digest"]
    cpu=HERE/"cpu-pin.json"
    native=task/"tests/expected.json"
    cpu_reference=lock==task_digest(task,cpu)
    reference=cpu if cpu_reference else native
    assert lock==task_digest(task,reference)
    # Both trials use the same grading code. Their goals and target frame hashes
    # match exactly. Only the numerical path used to predict scores differs.
    a,b=read(cpu),read(native)
    z1,z2=a.pop("logits"),b.pop("logits")
    assert a==b
    assert len(z1)==len(z2)==47 and all(x.index(max(x))==y.index(max(y)) for x,y in zip(z1,z2))
    checks=runpy.run_path(str(task/"tests/check.py"))
    if cpu_reference:
        with TemporaryDirectory(dir=HERE) as root:
            root=Path(root)
            (root/"expected.json").write_bytes(cpu.read_bytes())
            (root/"check.py").write_bytes((task/"tests/check.py").read_bytes())
            outcome=runpy.run_path(str(root/"check.py"))["grade"](data)
    else:
        outcome=checks["grade"](data)
    assert outcome==read(trial/"verifier/checks.json")
    assert read(trial/"verifier/reward.json")=={"reward":float(outcome["passed"])}
    job_result=read(job/"result.json")
    assert job_result["stats"]["n_errored_trials"]==0
    assert job_result["finished_at"] and job_result["stats"]["n_completed_trials"]==1
    trial_result=read(trial/"result.json")
    assert trial_result["reward_valid"] and not trial_result["exception_info"]
    assert trial_result["verifier_result"]["rewards"]==read(trial/"verifier/reward.json")
    assert data["payload.json"]==manifest(files())
    assert data["run"]==(trial/"agent/run.txt").read_text().strip()
    metadata=read(HERE/"adapter.json")
    parity=read(HERE/"parity.json")
    source=HERE.parent/"models/unified.npz"
    assert outcome["checkpoint_sha256"]==metadata["source_sha256"]==parity["checkpoint_sha256"]==sha256(source.read_bytes()).hexdigest()
    assert parity["head_sha256"]==metadata["sha256"]==sha256((HERE/"adapter.f32").read_bytes()).hexdigest()
    print(json.dumps(outcome,indent=2))
    assert read(HERE/"native-reference.json")["actions"] == (
        parity["actions"]["onboard-fuel"]+parity["actions"]["beacon-build-00"])
    if cpu_reference:
        assert not outcome["passed"]
        assert {k for k,ok in outcome["checks"].items() if not ok}=={"v4_logits"}
        print("Confirmed archived Harbor failure on the CPU reference. Reward remains zero.")
        return
    assert outcome["passed"]
    assert [r["action"] for r in data["onboard.jsonl"] if r["event"]=="prediction"] == (
        parity["actions"]["onboard-fuel"])
    for k in ("v4_logits","observations","actions","coal","server_transitions","sensors","v4_disk"):
        bad=deepcopy(data)
        first=next(d for d in bad["onboard.jsonl"] if d["event"]=="prediction")
        if k=="v4_logits": first["logits"][0]+=1
        if k=="observations": first["features"][196]^=1
        if k=="actions": first["action"]="stop"
        if k=="coal": next(d for d in bad["onboard.jsonl"] if d["event"]=="result" and d["action"]=="refuel")["fuel"]+=1
        if k=="server_transitions": bad["state.tsv"]=""
        if k=="sensors": bad["sensors.jsonl"].pop()
        if k=="v4_disk": bad["disk_after"].pop()
        fault=checks["grade"](bad)
        assert not fault["passed"] and not fault["checks"][k], k
    print("Verified Harbor verdict, source-to-disk hashes and seven negative controls.")


if __name__=="__main__":
    main()
