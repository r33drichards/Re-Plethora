"""Prepare the optional positive control in a fresh, loopback-only dedicated test world."""
from pathlib import Path
import shutil,subprocess,os
os.chdir(Path(__file__).resolve().parents[2])
base=Path("dedicated")
if (base/'world/level.dat').exists():
    raise SystemExit("Use a fresh project directory for the positive control")
subprocess.run(['python3','test/world/split.py'],check=True)
for name in ['mods','config','world/computercraft/computer/42','world/computercraft/disk/42']:
    (base/name).mkdir(parents=True,exist_ok=True)
for name in ['libraries','.fabric/server','.fabric/remappedJars','versions']:
    src=Path('server')/name
    if src.is_dir():
        shutil.copytree(src,base/name,dirs_exist_ok=True)
for name in ['deps/cc.jar','deps/api.jar','build/rig/neural-accelerator.jar']:
    shutil.copy2(name,base/'mods')
shutil.copy2('deps/launcher.jar',base)
(base/'server.properties').write_text('''server-ip=127.0.0.1
server-port=25583
level-name=world
level-type=minecraft:flat
generate-structures=false
view-distance=3
simulation-distance=3
spawn-protection=0
difficulty=peaceful
spawn-animals=false
spawn-monsters=false
online-mode=true
enable-query=false
enable-rcon=false
''')
(base/'config/computercraft-server.toml').write_text('[http]\nenabled = false\nwebsocket_enabled = false\n')
computer=base/'world/computercraft/computer/42'
disk=base/'world/computercraft/disk/42'
shutil.copytree('floppy',disk,dirs_exist_ok=True)
shutil.copy2('test/world/startup.lua',computer)
(computer/'mode').write_text('pickup')
src=Path('floppy/harvest.lua').read_text().split('local function run()')[0]
(disk/'pickup.lua').write_text(src.replace('"/harvest.log"','"/pickup.log"')+Path('test/world/pickup-tail.lua').read_text())
# Stage optional benchmark runtimes here only. They are not distributed with the project.
for src,dest in [('upstream/crabcraft/host/runtime.lua','runtime.lua'),('upstream/wasmcraft/dist/wasmcraft.lua','wasmcraft.lua'),
                 ('test/baselines.lua','baselines.lua'),('deps/kernel.wasm','kernel.wasm')]:
    if Path(src).exists():shutil.copy2(src,disk/'test'/dest)
