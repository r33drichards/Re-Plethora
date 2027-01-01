"""Separate the observer fixture from the deployable remapped Fabric mod."""
from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path
import json, os
out = Path('build/rig')
out.mkdir(parents=True,exist_ok=True)
with ZipFile(os.environ.get('REMAPPED_MOD', 'build/libs/neural-accelerator-0.1.0.jar')) as build, \
     ZipFile(out/'neural-accelerator.jar','w',ZIP_DEFLATED) as mod, \
     ZipFile(out/'mangrove-test.jar','w',ZIP_DEFLATED) as rig:
    for member in build.namelist():
        if member.endswith('/'): continue
        target=rig if member.startswith('dev/crabcraft/rig/') else mod
        target.writestr(member,build.read(member))
    assert 'dev/crabcraft/rig/MangroveTest.class' in rig.namelist()
    rig.writestr('fabric.mod.json',json.dumps(dict(schemaVersion=1,id='mangrovetest',version='0.1.0',
        name='Isolated turtle test',environment='server',
        entrypoints={'fabric-gametest':['dev.crabcraft.rig.MangroveTest']},
        depends={'neuralaccelerator':'*','fabric-gametest-api-v1':'*'})))
