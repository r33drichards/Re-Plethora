"""Private Docker verifier. Re-run submitted primitive sequences from clean initial states."""
import json
from pathlib import Path
from world import verify
def main():
    rows=json.loads(Path('/tests/targets.json').read_text())
    runs=json.loads(Path('/submission.json').read_text())
    assert isinstance(runs,dict) and runs
    reward={}
    details={}
    for variant,seqs in runs.items():
        assert variant in ['oracle','base','gain','decoder','adapter','no_goal','custom']
        assert isinstance(seqs,list) and len(seqs)==len(rows)
        verdicts=[verify(r['fixture'],r['target'],s) for r,s in zip(rows,seqs,strict=True)]
        details[variant]=verdicts
        reward[variant]=sum(v['success'] for v in verdicts)/len(rows)
    d=Path('/logs/verifier')
    (d/'outcomes.json').write_text(json.dumps(details,indent=2))
    (d/'reward.json').write_text(json.dumps(reward))
    print(json.dumps(reward))
if __name__=='__main__':main()
