"""Run the dedicated-server control. Only use in the throwaway world prepared by dedicated.py."""
import subprocess, time, os, sys
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here.parents[1]/'dedicated')
if not Path('eula.txt').exists() or 'eula=true' not in Path('eula.txt').read_text().splitlines():
    raise SystemExit('Dedicated server requires your agreement to the Minecraft EULA')
root=Path('world/computercraft/computer/42')
if (root/'mode').read_text()!='pickup' or Path('world/level.dat').exists(): raise SystemExit('Need fresh positive-control fixture')
out=Path('dedicated.log')
with out.open('w') as f:
    p=subprocess.Popen(['java','-XX:ActiveProcessorCount=4','-Xmx3G','-jar','launcher.jar','nogui'],stdin=subprocess.PIPE,stdout=f,stderr=subprocess.STDOUT,text=True)
    def send(command):
        print(command,flush=True)
        p.stdin.write(command+'\n')
        p.stdin.flush()
    def wait(fn,timeout=240):
        until=time.monotonic()+timeout
        while p.poll() is None and time.monotonic()<until:
            if fn():return
            time.sleep(.5)
        raise RuntimeError('Server exited or timed out. See dedicated.log')
    def done():
        return (root/'ok').exists() or (root/'failed').exists()
    try:
        wait(lambda: 'For help, type "help"' in out.read_text())
        for command in (here/'positive.txt').read_text().splitlines():
            send(command)
            if command.startswith('forceload'): time.sleep(3)
        wait(done)
        send('data get block 0 65 0')
        send('data get block 0 66 0')
        send('execute unless entity @e[type=minecraft:item] run say Ground clear')
        send('tick query')
        time.sleep(2)
        failed=(root/'failed').exists()
        if failed and not (root/'pickup.log').exists(): raise RuntimeError((root/'failed').read_text())
        if (Path('world/computercraft/disk/42/test/baselines.lua')).exists():
            send('setblock 0 66 0 air')
            time.sleep(2)
            status='failed' if failed else 'ok'
            (root/status).rename(root/('pickup-'+status))
            (root/'mode').write_text('baselines')
            send((here/'positive.txt').read_text().splitlines()[-1])
            wait(done)
            send('tick query')
            time.sleep(1)
            if (root/'failed').exists():raise RuntimeError((root/'failed').read_text())
        if failed:raise RuntimeError('No validated pickup plan')
    finally:
        if p.poll() is None: send('stop')
        p.wait(timeout=90)
