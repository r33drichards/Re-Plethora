"""Summarise the primary trial within the turtle's exact delivery window."""
import sys,csv,json,statistics as st,math
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else 'evidence')
events=[json.loads(x) for x in (root/'harvest.log').read_text().splitlines()]
start=events[0]['utc_ms']
end=next(e['utc_ms'] for e in events if e['event']=='delivered')
def data(path,sep):
    with path.open() as f:
        return [x for x in csv.DictReader(f,delimiter=sep,quoting=csv.QUOTE_NONE) if start<=int(x['utc_ms'])<=end]
host=data(root/'host.csv',',')
ticks=data(root/'harvest-server.tsv','\t')
def summary(rows,key,scale=1):
    values=sorted(float(x[key])*scale for x in rows)
    return dict(median=st.median(values),p95=values[math.ceil(.95*len(rows))-1],max=max(values))
print(json.dumps(dict(start=start,end=end,wall_seconds=(end-start)/1000,
                      observed_ticks=len(ticks),tps=len(ticks)/(end-start)*1000,
                      tick_spacing_ms=summary(ticks,'tick_interval_ms'),
                      tick_work_before_pacing_ms=summary(ticks,'work_ms'),
                      samples=len(host),rss_MiB=summary(host,'rss_KiB',1/1024),
                      java_cpu_percent=summary(host,'java_process_cpu_percent'),
                      machine_steal_percent=summary(host,'machine_steal_percent')),indent=2))
