"""Package committed project files plus the pinned TACT runtime, or just the verified disk."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import json, subprocess, sys

ROOT=Path(__file__).resolve().parents[1]
TB=ROOT/'turtlebench'
OUTPUT=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT.parent
OUTPUT.mkdir(parents=True,exist_ok=True)
def write(dest,files):
    with ZipFile(dest,'w',compression=ZIP_DEFLATED,compresslevel=6) as out:
        for name,source in sorted(files.items()):
            if isinstance(source,bytes):out.writestr(name,source)
            else:out.write(source,name)
    with ZipFile(dest) as check:
        assert check.testzip() is None
        assert len(check.namelist())==len(set(check.namelist()))==len(files)
    print(dest.name,len(files),dest.stat().st_size,flush=True)
    return sha256(dest.read_bytes()).hexdigest()+'  '+dest.name+'\n'

def main():
    files=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
    project={f'neural-accelerator/{f}':ROOT/f for f in files if f}
    assert 'neural-accelerator/turtlebench/onboard/evidence-final/summary.json' in project
    upstream=ROOT/'upstream/TACT'
    for f in [upstream/'LICENSE',*sorted((upstream/'tact').glob('*.py')),*sorted((upstream/'docs/model').glob('*'))]:
        project['neural-accelerator/'+str(f.relative_to(ROOT))]=f
    for file,expected in json.loads((TB/'engine-check.json').read_text())['sha256'].items():
        assert sha256((ROOT/file).read_bytes()).hexdigest()==expected,file
    project['neural-accelerator/START-HERE.md']=b'# TurtleBench\n\nOpen [the review notebook](index.html), [inspect math and unsupported instructions](turtlebench/v26/index.html), [inspect V17 through V25](turtlebench/v17/index.html), [compare V11 through V16](turtlebench/v11/index.html), [inspect V10 spatial reasoning](turtlebench/v10/index.html), [inspect V9 on both clause orders](turtlebench/v9/index.html), [inspect the TurtleLab experiments](turtlebench/lab/index.html), [compare V8 with V6 and V7 on five suites](turtlebench/v8/index.html), [compare V6 and V7 on unseen rules](turtlebench/v7/index.html), [compare V6 in Minecraft](turtlebench/v6/index.html), [explore the paper references](turtlebench/v6/citations.html), [review V5](turtlebench/v5/index.html), [explore four goals per site](turtlebench/contrast/index.html), [compare the three checkpoints in Minecraft](turtlebench/generalization/full/index.html), [inspect the held-out curves](turtlebench/generalization/index.html), read [the held-out study](turtlebench/generalization/README.md) or read the [V4 Minecraft report](turtlebench/UNIFIED.md) or [explore V4 decisions](turtlebench/unified_review/index.html). For historical comparisons, open [the interactive run explorer](turtlebench/results/view.html) or read the [results](turtlebench/REPORT.md). The [setup guide](turtlebench/README.md) covers training, Harbor and real Minecraft. Earlier mangrove experiments are documented separately in the project root.\n'
    checksums=write(OUTPUT/'TACT-TurtleBench.zip',project)
    review={f.removeprefix('neural-accelerator/'):v for f,v in project.items() if f.endswith('.html')}
    assert len(review) == 25 and 'index.html' in review
    checksums+=write(OUTPUT/'TACT-Review.zip',review)
    disk={f'model/{p.name}':p for p in (ROOT/'floppy/model').iterdir() if p.is_file()}
    folder=TB/'portable'
    disk.update({'tact.lua':ROOT/'floppy/tact.lua','goal.txt':(TB/'onboard/terse-goal.txt').read_bytes().rstrip(b'\r\n'),
        'adapter.f32':folder/'calibrated.f32','adapter.lua':folder/'adapter.lua'})
    for r in json.loads((TB/'onboard/evidence-final/payload.json').read_text()):
        source=disk[r['path']]
        payload=source if isinstance(source,bytes) else source.read_bytes()
        assert sha256(payload).hexdigest()==r['sha256'],r['path']
    disk.update({'adapter.json':folder/'calibrated.json','fuel-return.json':folder/'fuel-return.json','recommend.lua':folder/'recommend.lua',
        'README.md':(folder/'README.md').read_text().split('## Reproduce the port check')[0].encode()})
    assert sum(len(x) if isinstance(x,bytes) else x.stat().st_size for x in disk.values())<8388608
    checksums+=write(OUTPUT/'TACT-turtle-floppy-v3.zip',disk)
    from turtlebench.unified_port.prepare import files as v4_files
    current = dict(v4_files())
    assert sum(len(data) for data in current.values()) < 8388608
    checksums+=write(OUTPUT/'TACT-turtle-floppy.zip',current)
    from turtlebench.v8.port.export import files as v8_files, manifest, CAPACITY
    current = dict(v8_files())
    assert sum(len(data) for data in current.values()) < CAPACITY
    assert manifest(current.items()) == json.loads((TB/'v8/port/evidence/payload.json').read_text())
    checksums+=write(OUTPUT/'TurtleBench-V8-floppy.zip',current)
    from turtlebench.lab.port.export import files as lab_files
    current = dict(lab_files())
    assert sum(len(data) for data in current.values()) < CAPACITY
    assert manifest(current.items()) == json.loads((TB/'lab/port/evidence/fuel/payload.json').read_text())
    checksums+=write(OUTPUT/'TurtleLab-floppy.zip',current)
    from turtlebench.v9.port.export import files as v9_files, charged
    current = dict(v9_files())
    assert charged(current) < CAPACITY
    assert manifest(current.items()) == json.loads((TB/'v9/port/evidence/fuel/payload.json').read_text())
    checksums+=write(OUTPUT/'TurtleBench-V9-floppy.zip',current)
    from turtlebench.v10.port.export import files as v10_files, charged
    current = dict(v10_files())
    assert charged(current) < CAPACITY
    assert manifest(current.items()) == json.loads((TB/'v10/port/evidence/fuel/payload.json').read_text())
    checksums+=write(OUTPUT/'TurtleBench-V10-floppy.zip',current)
    from turtlebench.v11.port.export import files as v11_files, verify_disk
    from turtlebench.v11.jobs import CHALLENGER
    for flag, model in ((False,'v11'),(True,CHALLENGER)):
        current = dict(v11_files(challenger=flag))
        verify_disk(current,challenger=flag)
        checksums+=write(OUTPUT/f'TurtleBench-{model.upper()}-floppy.zip',current)
    from turtlebench.v17.port.export import files as v17_files, verify_disk
    from turtlebench.v17.jobs import CHALLENGER
    for flag, model in ((False,'v17'),(True,CHALLENGER)):
        current = dict(v17_files(challenger=flag))
        verify_disk(current,challenger=flag)
        checksums+=write(OUTPUT/f'TurtleBench-{model.upper()}-floppy.zip',current)
    from turtlebench.v26.port.export import files as v26_files, verify_disk
    from turtlebench.v26.jobs import CHALLENGER
    for flag, model in ((False,'v26'),(True,CHALLENGER)):
        current = dict(v26_files(challenger=flag))
        verify_disk(current,challenger=flag)
        checksums+=write(OUTPUT/f'TurtleBench-{model.upper()}-floppy.zip',current)
    (OUTPUT/'TACT-TurtleBench-SHA256.txt').write_text(checksums)
    print(checksums,end='')
if __name__=='__main__':main()
