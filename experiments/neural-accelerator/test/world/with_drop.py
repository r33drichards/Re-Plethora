"""Repeat the same seed in another isolated GameTest world with one extra, identifiable item."""
import os,subprocess,shutil,time,sys
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here.parents[1])
if sys.argv[1:] not in ([],['--trace']): raise SystemExit("Only optional flag is --trace")
trace = '--trace' in sys.argv
base=Path('traced' if trace else 'with-drop')
if base.exists():raise SystemExit(f'Use a fresh {base} directory')
subprocess.run(['python3','test/world/split.py'],check=True)
for name in ['mods','world/computercraft/disk/42']:
    (base/name).mkdir(parents=True,exist_ok=True)
for name in ['libraries','.fabric/server','.fabric/remappedJars','versions']:
    src=Path('server')/name
    if src.is_dir():shutil.copytree(src,base/name,dirs_exist_ok=True)
for name in ['deps/cc.jar','deps/api.jar','deps/gametest.jar','build/rig/neural-accelerator.jar','build/rig/mangrove-test.jar']:
    shutil.copy2(name,base/'mods')
shutil.copy2('deps/launcher.jar',base)
shutil.copy2(here/'startup.lua',base)
disk=base/'world/computercraft/disk/42'
shutil.copytree('floppy',disk,dirs_exist_ok=True)
# Only change the clean-start gate, prompt grammar and delivery assertion.
src=(disk/'harvest.lua').read_text()
src=src.replace('and items==0,"Need one mangrove and empty test area"','and items==1,"Expected the single test item"')
src=src.replace('local _,items=sense()', '''local found,items=sense()
  assert(#found==1 and found[1].item=="minecraft:apple" and found[1].count==1,"Wrong test entity")''')
src=src.replace('Entity sensor: %d items','Entity sensor: %d item')
src=src.replace('  log("finish",{status="PASS"', '''  assert(cargo["minecraft:apple"]==1,"Missing control apple")
  log("finish",{status="PASS"''')
if trace: src=(here/'trace-calls.lua').read_text()+'\n'+src+'\ncalls.close()\n'
(disk/'harvest.lua').write_text(src)
(base/'server.properties').write_text('server-ip=127.0.0.1\nlevel-name=world\nview-distance=3\nsimulation-distance=3\n')
(base/'next').write_text('harvest')
os.chdir(base)
with open('test.log','w') as stream, open('host.csv','w') as host:
    server=subprocess.Popen(['java','-Xmx3G','-XX:ActiveProcessorCount=4','-Dfabric-api.gametest','-Dfabric-api.gametest.report-file=./gametest.xml','-Dtree.seed=42','-Dtree.control=true',*(['-Dtree.trace=true'] if trace else []),'-jar','launcher.jar','nogui'],stdout=stream,stderr=subprocess.STDOUT)
    monitor=subprocess.Popen(['python3',str(here/'monitor.py'),str(server.pid)],stdout=host)
    while server.poll() is None:
        if Path('harvest-after.csv').exists():
            Path('next').write_text('finish')
            break
        time.sleep(1)
    rc=server.wait()
    monitor.wait(timeout=10)
    raise SystemExit(rc)
