"""Sample server CPU, RSS and machine scheduling without querying the simulation."""
import csv, time, sys
from pathlib import Path
import os
pid = Path('/proc')/sys.argv[1]
clk = os.sysconf('SC_CLK_TCK')
prev=None
writer=csv.writer(sys.stdout)
writer.writerow(['utc_ms','rss_KiB','java_process_cpu_percent','machine_steal_percent'])
while (pid/'status').exists():
    try:
        stamp=time.time()
        rss=int(next(x for x in (pid/'status').read_text().splitlines() if x.startswith('VmRSS:')).split()[1])
        cpu=sum(map(int,(pid/'stat').read_text().split()[13:15]))/clk
        machine=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        if prev:
            writer.writerow([round(stamp*1000),rss,round((cpu-prev[1])/(stamp-prev[0])*100,2),
                round((machine[7]-prev[2][7])*100/max(1,sum(machine)-sum(prev[2])),2)])
            sys.stdout.flush()
        prev=stamp,cpu,machine
    except (OSError,StopIteration,IndexError): break
    time.sleep(1)
