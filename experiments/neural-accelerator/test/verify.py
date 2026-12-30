"""Cross-check benchmark logs against independently generated upstream predictions."""
import csv
import json
import math
import statistics
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
ref = json.loads((root/'results/upstream.json').read_text())
folder = Path(sys.argv[1]) if len(sys.argv)>1 else root/'results/cobalt'

def read(name):
    with (folder/f'{name}.csv').open(newline='') as f:
        return list(csv.DictReader(f))

def summary(values):
    times = sorted(values)
    n = len(times)
    return dict(n=n, min=min(times), median=statistics.median(times),
                p95=times[math.ceil(n*0.95)-1], max=max(times))

requests = read('bench')
assert len(requests) == len(ref['rows']) == 12
failures = []
for row, js in zip(requests,ref['rows']):
    assert row['request'] == js['request']
    assert row['input_exact'] == row['output_exact'] == 'true'
    assert int(row['input_tokens']) == len(js['ids'])
    assert int(row['output_tokens']) == len(js['out'])
    assert row['prediction'] == js['text']
    assert abs(float(row['request_ms'])-float(row['encode_ms'])-float(row['generate_ms'])) < 0.0001
    if json.loads(row['prediction']) != js['expected']:
        failures.append(row['request'])
    assert (row['semantic']=='true') == (row['request'] not in failures)

projection = read('projection')
assert [sum(r['phase']==key for r in projection) for key in ('warm','trial','batch')] == [20,80,10]
results = dict(
    exact=len(requests), semantic=len(requests)-len(failures), incorrect=failures,
    request_ms=summary(float(r['request_ms']) for r in requests),
    encode_ms=summary(float(r['encode_ms']) for r in requests),
    generate_ms=summary(float(r['generate_ms']) for r in requests),
    projection_ms=summary(float(r['elapsed_ms']) for r in projection if r['phase']=='trial'),
    projection_batch_ms_per_call=summary(float(r['elapsed_ms'])/int(r['calls'])
                                         for r in projection if r['phase']=='batch'),
)
if (folder/'baselines.csv').exists():
    samples = read('baselines')
    results['matched_projection_ms'] = {}
    for kernel in ['native', 'lua', 'lua_lut', 'wasm']:
        warm = [r for r in samples if r['kernel']==kernel and r['phase']=='warm']
        hot = [float(r['elapsed_ms']) for r in samples if r['kernel']==kernel and r['phase']=='trial']
        assert len(warm)==3 and len(hot)==7
        results['matched_projection_ms'][kernel] = summary(hot)
print(json.dumps(results,indent=2))
