from pathlib import Path
import json,shutil
from .scenes import GOALS,dataset
from .world import ACTIONS, compact,verify
HERE=Path(__file__).parent
def main():
    manifest={}
    for split in ['train','dev','test']:
        cases=list(dataset(split))
        manifest[split]=[{k:c[k] for k in ['id','family','new_wording','fixture']} for c in cases]
    assert not (set(compact(r['fixture']) for r in manifest['test'])&set(compact(r['fixture']) for r in manifest['train']+manifest['dev']))
    for family in sorted(GOALS):
        d=HERE/'tasks'/family
        for child in ['tests','solution','environment']:(d/child).mkdir(parents=True,exist_ok=True)
        rows=[c for c in cases if c['family']==family]
        assert len(rows)==6
        for r in rows:
            assert verify(r['fixture'],r['target'],r['plan'])['success']
            for bad in [[],['mine'],['stop','dig'],['stop','stop'],['dig']*65]:
                assert not verify(r['fixture'],r['target'],bad)['success']
        intro=("Work through each of the six independent worlds in order. The turtle starts at (0,0,0) in slot 1. East is +x, up +y, south +z. The floor at y=-1 is grass unless overridden. Block tuples are [x,y,z,id], drops also have counts and items are [slot,id,count]. Fuel chest data describes the starting stock. Do not damage unrelated blocks or lose items. End with stop and respect each world’s maximum action count. Every move consumes one fuel. The primitive refuel consumes one selected coal for 80 fuel. Select1 and select2 change the slot. Emit /submission.json with a single key custom containing six lists of action strings. Every action must succeed.\nLegal commands: "+', '.join(ACTIONS)+"\n\nWorlds\n")
        (d/'instruction.md').write_text(intro+json.dumps([r['fixture'] for r in rows],indent=1)+'\n')
        (d/'task.toml').write_text('schema_version = "1.4"\n[metadata]\ncategory = "minecraft"\nfamily = "'+family+'"\n[agent]\ntimeout_sec = 1800.0\n[verifier]\ntimeout_sec = 90.0\n[environment]\ndocker_image = "python:3.12-slim"\n')
        (d/'environment/Dockerfile').write_text('FROM python:3.12-slim\n')
        for name in ['world.py','grade.py']:shutil.copy2(HERE/name,d/'tests'/name)
        (d/'tests/targets.json').write_text(compact([{k:r[k] for k in ['fixture','target']} for r in rows])+'\n')
        (d/'tests/test.sh').write_text('#!/bin/sh\nset -eu\npython /tests/grade.py\n')
        (d/'solution/solve.sh').write_text("#!/bin/sh\nset -eu\ncat >/submission.json <<'END'\n"+compact({'oracle':[r['plan'] for r in rows]})+"\nEND\n")
        for file in ['tests/test.sh','solution/solve.sh']:(d/file).chmod(0o755)
    print('Task families:',len(GOALS),'held-out fixtures:',len(manifest['test']))
if __name__=='__main__':main()
