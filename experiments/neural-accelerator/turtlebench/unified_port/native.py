"""Create a verifier reference with the actual game encoder and a separate PyTorch policy."""
from pathlib import Path
import tempfile
import subprocess
import json
import numpy as np

from .check import lua, samples, bare, HERE, ROOT, TEST
from ..world import ACTIONS
from ..unified import Policy


def main():
    _, episodes=samples()
    episodes=episodes[:2]
    goals=[ep['goal'] for ep in episodes]
    cobalt=ROOT/"upstream/wasmcraft/vendor/Cobalt-0.7.3.jar"
    jdk=ROOT/"deps/jdk/bin"
    with tempfile.TemporaryDirectory(dir=HERE) as base:
        base=Path(base)
        input_file=base/"goals.lua"
        input_file.write_text("return "+lua(goals))
        cp=f"{ROOT}/deps/cc.jar:{cobalt}"
        subprocess.run([str(jdk/"javac"),"-J-XX:TieredStopAtLevel=1","-J-XX:ActiveProcessorCount=1",
            "-proc:none","-d",str(base),"-cp",cp,str(HERE/"NativeScores.java"),
            str(ROOT/"src/main/java/dev/crabcraft/accelerator/NeuralAccelerator.java")],check=True,cwd=ROOT)
        cmd=[str(jdk/"java"),"-XX:TieredStopAtLevel=1","-XX:ActiveProcessorCount=1","-Xmx384m",
             "-cp",cp+":"+str(base),"NativeScores",str(input_file)]
        lines=subprocess.run(cmd,check=True,stdout=subprocess.PIPE,text=True,cwd=ROOT).stdout.splitlines()
    means={k:np.fromstring(v,dtype=np.float32,sep=",") for k,v in zip(goals,lines,strict=True)}
    assert all(x.shape==(512,) and np.isfinite(x).all() for x in means.values())
    class Cached:
        def goals(self, xs):
            return np.stack([means[x] for x in xs])
    policy=Policy(engine=Cached())
    pairs=[(ep['goal'],bare(obs)) for ep in episodes for obs in ep['snapshots']]
    logits=policy.logits(pairs).numpy()
    n=len(episodes[0]['snapshots'])
    old=json.loads((HERE/"cpu-pin.json").read_text())
    delta=float(np.max(np.abs(np.array(old["logits"])-logits[:n])))
    report=dict(reference="Game encoder and PyTorch V4",upstream_max_logit_delta=delta,
                actions=[ACTIONS[i] for i in logits.argmax(axis=1)])
    parity=json.loads((HERE/"parity.json").read_text())
    assert report["actions"]==parity["actions"]["onboard-fuel"]+parity["actions"]["beacon-build-00"]
    print(report)
    old["logits"]=logits[:n].tolist()
    (HERE/"native-reference.json").write_text(json.dumps(report,indent=2)+"\n")
    (TEST/"expected.json").write_text(json.dumps(old,separators=(",",":"),sort_keys=True)+"\n")

if __name__=="__main__":
    main()
