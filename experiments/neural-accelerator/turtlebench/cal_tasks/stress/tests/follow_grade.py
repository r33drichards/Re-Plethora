"""Replay both heads and the goal ablation in Docker, using the same verifier for all."""
from pathlib import Path
import json
from world import verify
from range_grade import check

if __name__=='__main__':
    targets=json.loads(Path('/tests/targets.json').read_text())
    runs=json.loads(Path('/submission.json').read_text())
    assert runs and set(runs)<=set(('oracle','calibrated','original','robust','blank','custom'))
    results={}
    for k,seqs in runs.items():
        results[k]=[check(row,a) if row['flexible'] else verify(row['fixture'],row['target'],a)
                    for row,a in zip(targets,seqs,strict=True)]
    dest=Path('/logs/verifier')
    (dest/'outcomes.json').write_text(json.dumps(results))
    (dest/'reward.json').write_text(json.dumps({v:sum(r['success'] for r in rows)/len(rows) for v,rows in results.items()}))
