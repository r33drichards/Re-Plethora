"""Try one neural primitive at a time with both sensors in a fresh, isolated GameTest world."""
import os,subprocess,shutil,time,sys
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here.parents[1])
if sys.argv[1:] not in ([],['--compact']):raise SystemExit("Only optional flag is --compact")
compact = '--compact' in sys.argv
base=Path('compact-run' if compact else 'raw-run')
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
if compact:
    p=disk/'primitive.lua'
    src=p.read_text()
    src=src[:src.index('local schema=')]+(here/'compact.lua').read_text()+src[src.index('local tools='):]
    src=src.replace('Mine the mangrove tree, pick up all drops and put them in the chest. One action.', 'Go to the mangrove, mine it and bring the drops to the chest. Take one step.')
    src=src[:src.index('  local lines={goal')]+'''  local lines={goal, "Facing "..({"south +z","west -x","north -z","east +x"})[dir+1].." slot "..turtle.getSelectedSlot()}
'''+src[src.index('  local stackRows='):]
    src=src.replace('  include(stem)\n  for i=1,5 do include(blocks[i]) end','  -- Only the closest tree part and the chest.')
    src=src.replace('if #prior>2','if #prior>1')
    p.write_text(src)
(base/'server.properties').write_text('server-ip=127.0.0.1\nlevel-name=world\nview-distance=3\nsimulation-distance=3\n')
(base/'next').write_text('primitive')
os.chdir(base)
with open('test.log','w') as stream, open('host.csv','w') as host:
    server=subprocess.Popen(['java','-Xmx3G','-XX:ActiveProcessorCount=4','-Dfabric-api.gametest','-Dfabric-api.gametest.report-file=./gametest.xml','-Dtree.seed=42','-Dtree.control=true','-Dtree.mobile=true','-Dtree.trace=true','-jar','launcher.jar','nogui'],stdout=stream,stderr=subprocess.STDOUT)
    monitor=subprocess.Popen(['python3',str(here/'monitor.py'),str(server.pid)],stdout=host)
    while server.poll() is None:
        if Path('primitive-after.csv').exists():
            Path('next').write_text('finish')
            break
        time.sleep(1)
    rc=server.wait()
    monitor.wait(timeout=10)
    raise SystemExit(rc)
