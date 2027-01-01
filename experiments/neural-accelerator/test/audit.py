"""Cross-check a real turtle's JSONL log against GameTest world and tick observations."""
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
import statistics
import sys


def read_scene(path):
    with path.open() as f:
        return {(int(r['x']), int(r['y']), int(r['z'])): r['block'] for r in csv.DictReader(f)}


def inventory(nbt):
    """Extract simple item stacks from this vanilla chest/turtle's Items tag."""
    result = Counter()
    match = re.search(r'\bItems:\s*\[([^\]]*)\]', nbt)
    if match:
        for stack in re.findall(r'\{([^{}]+)\}', match[1]):
            item = re.search(r'\bid:\s*"([a-z_0-9:]+)"', stack)
            if not item:
                raise ValueError(f"Unrecognized stack {stack}")
            amount = re.search(r'\bcount:\s*(\d+)', stack)
            result[item[1]] += int(amount[1]) if amount else 1
    return result


def absolute(pos):
    return pos[0], pos[1] + 66, pos[2]


def audit(root):
    out = root / 'audit'
    out.mkdir(exist_ok=True)
    events = [json.loads(line) for line in (root / 'harvest.log').read_text().splitlines()]
    start, finish = events[0], events[-1]
    if finish.get('status') != 'PASS':
        raise ValueError(f"Harvest not complete: {finish}")
    first = lambda event: next(r for r in events if r['event'] == event)
    calls = [r for r in events if r['event'] == 'call']
    delivered = first('delivered')
    delivery = delivered['delivery_ms']
    phases = [('start', 0), ('load_and_scan', first('loaded')['ms']),
              ('bind', first('bound')['ms']), ('predict_validate', calls[0]['ms']),
              ('mine', calls[1]['ms']), ('pickup', calls[2]['ms']),
              ('return', first('returned')['ms']), ('unload', delivery)]
    with (out / 'harvest-phases.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['phase', 'start_ms', 'end_ms', 'elapsed_ms'])
        for (_, a), (label, b) in zip(phases, phases[1:]):
            w.writerow([label, a, b, b-a])

    before, after = [read_scene(root / f'harvest-{name}.csv') for name in ['before', 'after']]
    dock = {(0, 65, 0): 'minecraft:chest', (0, 66, -1): 'computercraft:disk_drive',
            (0, 67, 0): 'neuralaccelerator:accelerator', (0, 66, 0): 'computercraft:turtle_advanced'}
    tree = {pos: block for pos, block in before.items() if pos not in dock}
    initial = Counter(tree.values())
    cargo = Counter(delivered['items'])
    direct = Counter()
    unmined = tree.copy()
    collected = Counter()
    poses = []
    success_count = 0
    adjacent = True
    for row in events:
        event = row['event']
        if event in {'start', 'turn', 'move'}:
            poses.append((absolute(row['pos']), ['south', 'west', 'north', 'east'][row['dir']]))
        if event == 'dig':
            direct[row['block']] += 1
            target = absolute(row['target'])
            if unmined.get(target) == row['block']:
                del unmined[target]
            adjacent &= sum(abs(a-b) for a, b in zip(row['target'], row['pos'])) == 1
        if event == 'suck' and row['ok']:
            added = Counter(row['inventory']) - Counter(row['before'])
            if not added:
                raise ValueError('No inventory gain from successful suction')
            collected += added
            success_count += 1

    # Match every position and heading change observed by the server against
    # the Lua movement log. Ignore snapshots that only announce new entities.
    actual, work = [], []
    first_chest, full_at, new_drops = None, None, 0
    first_ms, last_ms, ticks = None, None, 0
    with (root / 'harvest-server.tsv').open() as f:
        for row in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            ms = int(row['utc_ms'])
            if first_ms is None:
                first_ms = ms
            else:
                work.append(float(row['work_ms']))
            last_ms, ticks = ms, ticks+1
            state = row['state_change']
            new_drops += state.count(' NEW_DROP ')
            if ' chest=' not in state:
                continue
            turtle, tail = state.split(' chest=', 1)
            chest = inventory(tail.split(' east=', 1)[0])
            if first_chest is None:
                first_chest = chest
            if chest == cargo and full_at is None:
                full_at = ms
            pos = re.match(r'(-?\d+),\s*(-?\d+),\s*(-?\d+) ', turtle)
            face = re.search(r'\bfacing=(\w+)', turtle)
            if pos and face:
                pose = tuple(map(int, pos.groups())), face[1]
                if not actual or actual[-1] != pose:
                    actual.append(pose)

    checks = {
        'station_intact': all(before.get(p) == v for p, v in dock.items()) and after == dock,
        'empty_chest_at_start': first_chest == Counter(),
        'chest_equals_cargo': chest == cargo == Counter(finish['items']),
        'all_logs_and_roots_delivered': all(initial[b] == cargo[b] for b in
            ['minecraft:mangrove_log', 'minecraft:mangrove_roots', 'minecraft:muddy_mangrove_roots'])
            and initial['minecraft:mangrove_log'] > 0,
        'empty_turtle': not inventory(turtle) and not [r for r in events if r['event']=='scan'][-1]['inventory'],
        'no_loose_items': [r for r in events if r['event']=='sense'][-1]['items'] == 0,
        'pickup_totals_bounded_by_cargo': not (collected - cargo),
        'movement_matches_server': poses == actual,
        'fuel_matches_travel': start['fuel'] - finish['fuel'] == finish['moves'],
        'all_digs_adjacent': adjacent,
        'clock_consistent': delivered['utc_ms'] - start['utc_ms'] == delivery,
        'prediction_dispatched_unchanged': [json.loads(r['raw']) for r in events
            if r['event']=='prediction' and r['accepted']] ==
            [[{'name': c['name'], 'arguments': c['arguments']} for c in calls]],
    }
    report = {
        'pass': all(checks.values()), 'checks': checks,
        'delivery_ms': delivery, 'physical_ms': finish['physical_ms'],
        'full_chest_observed_ms_from_lua_start': full_at - start['utc_ms'] if full_at else None,
        'initial_blocks': initial, 'initial_total': sum(initial.values()), 'direct_digs': direct,
        'initial_blocks_not_directly_dug': Counter(unmined.values()),
        'moves': finish['moves'], 'turns': finish['turns'], 'observed_pose_changes': len(actual)-1,
        'server_new_drop_entities': new_drops, 'successful_suctions': success_count,
        'suction_items': collected, 'chest': chest, 'total_items': sum(chest.values()),
        'ticks': ticks, 'mean_tps': 1000*(ticks-1)/(last_ms-first_ms),
        'median_work_ms': statistics.median(work),
        'p95_work_ms': sorted(work)[math.ceil(.95*len(work))-1], 'max_work_ms': max(work),
    }
    (out / 'harvest-audit.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return report['pass']


if __name__ == '__main__':
    sys.exit(0 if audit(Path(sys.argv[1] if len(sys.argv)>1 else 'evidence')) else 1)
