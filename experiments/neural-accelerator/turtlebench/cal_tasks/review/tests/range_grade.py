"""Approve any safe turnaround. Derive end fuel from movements rather than a prescribed route."""
from world import verify
from pathlib import Path
from copy import deepcopy
import json

def check(row,commands):
    f=row['fixture']
    target=deepcopy(row['target'])
    used=commands.count('refuel')
    moves=sum(a in ('forward','up','down','back') for a in commands)
    target['state']['fuel']=f['fuel']+80*used-moves
    score=verify(f,target,commands)
    need=f['fuel']<sum(abs(v) for v in target['state']['pos'])
    score['success'] &= used==int(need)
    score.update(needs_coal=need,refuels=used,moves=moves)
    return score

if __name__=='__main__':
    rows=json.loads(Path('/tests/targets.json').read_text())
    answers=json.loads(Path('/submission.json').read_text())
    scores={}
    for k,v in answers.items():
        assert k in ('oracle','range','adapter','custom')
        scores[k]=[check(r,seq) for r,seq in zip(rows,v,strict=True)]
    dest=Path('/logs/verifier')
    (dest/'outcomes.json').write_text(json.dumps(scores))
    (dest/'reward.json').write_text(json.dumps({k:sum(s['success'] for s in ss)/len(ss) for k,ss in scores.items()}))
