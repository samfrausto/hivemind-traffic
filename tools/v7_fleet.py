"""Distribute the fixed Hudson v7 circulating pilot across trusted computers.

Run from the research checkout. Only the pinned local worktree executes SUMO.
The exchange folder carries data, never executable commands or simulator code.
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'documentation/atlas-v7/pilot-manifest.csv'
PIN = '49bac2b259b7ab024aa1ce4d98c9f8b0363e921c'
STAGES = (7, 21, 48, 80, 144)
MINUTES, WARMUP = 40, 1200
COST = {1400: 85, 500: 31, 250: 16}
RUNNER = 'experiments/sumo_sweep.py'
SWEEP = Path('outputs/sumo-sweep')
MAP = Path('outputs/live-loop')
NET = MAP / 'la-sandbox-net-04/network.net.xml'
AV = 'traffic.driver_traits:UniformAV'
SPECS = {
    'none': ('none', []),
    'av-off': (AV, ['UniformAV']),
    'av-tight-app': (AV + '+traffic.sumo_queue:ShortGapTight+traffic.sumo_reroute:RerouteAppAV',
                     ['UniformAV', 'sumo-short-gap-tight-04', 'sumo-reroute-probe-app-av']),
    'av-v7': (AV + '+traffic.sumo_follow:TightFollow+traffic.sumo_reroute:RerouteSolo'
              '+traffic.sumo_chain:ChainFormEase+traffic.sumo_link:LinkBrakeEase+traffic.sumo_room:MergeRoom',
              ['UniformAV', 'sumo-follow-tight-04', 'sumo-reroute-probe-solo',
               'sumo-chain-v01-ease', 'sumo-link-brake-ease-v01', 'sumo-merge-room-v01']),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def uid():
    return uuid.uuid4().hex[:12]


def digest(file):
    with file.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def hashed(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def read(file):
    return json.loads(file.read_text(encoding='utf-8'))


def table(file):
    with file.open(encoding='utf-8-sig', newline='') as src:
        return list(csv.DictReader(src))


def publish(file, data):
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_name(uid() + '.part')
    if isinstance(data, Path):
        shutil.copyfile(data, tmp)
        require(digest(data) == digest(tmp), f'Transfer failed {file}')
    else:
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    require(not file.exists(), f'Already published {file}')
    tmp.rename(file)


def pack(folder, target):
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED, compresslevel=2) as z:
        for file in sorted(folder.rglob('*')):
            if file.is_file():
                z.write(file, file.relative_to(folder).as_posix())


def unpack(source, expected, dest):
    require(digest(source) == expected, f'Checksum mismatch {source}')
    dest.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(source) as z:
        for item in z.infolist():
            parts = item.filename.split('/')
            require(all(re.fullmatch(r'[\w .+@=-]+', part) and not part.endswith(('.', ' '))
                        and not Path(part).is_reserved() for part in parts), f'Unsafe path {parts}')
            target = dest.joinpath(*parts)
            target.parent.mkdir(exist_ok=True, parents=True)
            with z.open(item) as src, target.open('xb') as out:
                shutil.copyfileobj(src, out)


def key(case):
    n, seed, p, arm = case
    return f'n{n:04d}/seed-{seed:02d}/p{p:03d}/{arm}'


def name(case):
    return key(case).replace('/', '_')


def cases():
    # Construct the expected design independently, including release order.
    rows = table(MANIFEST)
    grid = {}
    for n in COST:
        for seed in range(1, 4):
            for p in (0, 50, 100, 10, 25, 75):
                stage = (80 if n == 1400 else 144) if seed > 1 else (
                    48 if p in (10, 25, 75) else 7 if n == 1400 else 21)
                for arm in (list(SPECS)[1:] if p else ['none']):
                    grid[n, seed, p, arm] = stage
    require(len(rows) == len(grid) == 144, 'Wrong pilot size')
    for row in rows:
        n, s, p = (int(row[k]) for k in ('total', 'seed', 'share'))
        case = n, s, p, row['arm']
        require(grid.pop(case, None) == int(row['first_stage']) and
                int(row['assigned_slots']) == (p*n + 50)//100 and
                (row['sim_minutes'], row['measure_from_s'], row['drivers'], row['protocol'],
                 row['simulator_commit']) == ('40', '1200', 'baseline-v4', 'v7-loop-dev01', PIN),
                f'Invalid manifest row {row}')
        yield int(row['first_stage']), case


def assignments(stage, pcs):
    require(1 <= pcs <= 32, 'Choose 1 to 32 PCs')
    minutes = [0] * pcs
    result = {}
    for batch, case in sorted(cases(), key=lambda x: -COST[x[1][0]]):
        if batch == stage:
            pc = minutes.index(min(minutes))
            minutes[pc] += COST[case[0]]
            result[name(case)] = pc + 1
    return result


def estimate(pcs, jobs):
    total = 0
    for stage in STAGES:
        owners = assignments(stage, pcs)
        times = {i: [0] * jobs for i in range(1, pcs + 1)}
        for case, pc in owners.items():
            slots = times[pc]
            slots[slots.index(min(slots))] += COST[int(case[1:5])]
        total += max(map(max, times.values()))
        print(f'{stage:3} cumulative runs, new cases per PC {dict(Counter(owners.values()))}, '
              f'{total/60:.1f} cumulative hours before setup, review and retries')


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root, text=True).strip()


def checkout(study):
    require(re.fullmatch('[a-f0-9]{12}', study), 'Bad study ID')
    sim = ROOT / 'outputs' / ('v7-' + study)
    if not sim.exists():
        sim.parent.mkdir(exist_ok=True)
        git(ROOT, 'worktree', 'add', '--detach', str(sim), PIN)
    require(Path(git(sim, 'rev-parse', '--show-toplevel')).resolve() == sim.resolve()
            and git(sim, 'rev-parse', 'HEAD') == PIN and not git(sim, 'status', '--porcelain'),
            f'Expected clean simulator at {PIN} in {sim}')
    (sim / 'outputs').mkdir(exist_ok=True)
    return sim


def execute(sim, log, args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('HIVEMIND_')}
    env.pop('PYTHONPATH', None)
    env.update(PYTHONHASHSEED='0', HIVEMIND_JUNCTION_HOLD='1', OMP_NUM_THREADS='1',
               OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', PYTHONNOUSERSITE='1')
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('x', encoding='utf-8') as stream:
        print(json.dumps([sys.executable, *args]), file=stream, flush=True)
        return subprocess.run([sys.executable, *args], cwd=sim, env=env, stdout=stream,
                              stderr=subprocess.STDOUT).returncode


def run(sim, dest, case, minutes, warmup):
    n, seed, p, arm = case
    args = [RUNNER, 'cell', '--out', str(dest.relative_to(sim)), '--seed', str(seed),
            '--total', str(n), '--share', str(p), '--arm', arm, '--minutes', str(minutes),
            '--measure-from', str(warmup), '--legs', '1', '--drivers', 'baseline-v4']
    log = dest / 'cell.log'
    require(execute(sim, log, args) == 0, f'Cell failed, see {log}')
    return args


def probe(sim):
    dest = sim / SWEEP / ('probe-' + uid())
    run(sim, dest, (60, 1, 50, 'av-v7'), 0.5, 5)
    r = read(dest / 'run.json')
    require(r['code'] == dict(commit=PIN, dirty=False) and '1.27.1' in str(r['sumo_version'])
            and r['layers'] == SPECS['av-v7'][1] and r['junction_hold']['on'], 'Failed release probe')
    return dict(network=digest(sim / NET), inputs=r['burden']['inputs_sha'], sumo=r['sumo_version'],
                python=list(sys.version_info[:2]), cars=hashed(table(dest / 'car_ledger.csv')),
                legs=hashed(table(dest / 'leg_ledger.csv')))


def protocol():
    return dict(pin=PIN, manifest=hashed(table(MANIFEST)),
                wrapper=hashed(Path(__file__).read_text(encoding='utf-8')))


def release(folder, config, stage, pcs, previous=None):
    publish(folder / f'stage-{stage:03}.json',
            dict(study=hashed(config), stage=stage, pcs=pcs, owners=assignments(stage, pcs),
                 previous=previous))


def init(folder, pcs):
    assignments(STAGES[0], pcs)
    require(not folder.exists() or not any(folder.iterdir()), 'Choose an empty new study folder')
    folder.mkdir(parents=True, exist_ok=True)
    study = uid()
    with (folder / 'coordinator.txt').open('x') as f:
        f.write(study)
    sim = checkout(study)
    reference = probe(sim)
    archive = sim / 'outputs/map.zip'
    pack(sim / MAP, archive)
    config = dict(id=study, protocol=protocol(), probe=reference, map_sha=digest(archive))
    publish(folder / 'map.zip', archive)
    publish(folder / 'study.json', config)
    release(folder, config, STAGES[0], pcs)
    print('Map and first assignments published. Each PC can now qualify.', sim)


def state(folder):
    config = read(folder / 'study.json')
    require(config['protocol'] == protocol(), 'Different code or study protocol. Check research branch.')
    stages = []
    owners = {}
    for file in sorted(folder.glob('stage-*.json')):
        item = read(file)
        stage = STAGES[len(stages)]
        require(file.name == f'stage-{stage:03}.json' and item['stage'] == stage and
                item['study'] == hashed(config) and item['owners'] == assignments(stage, item['pcs']),
                f'Inconsistent stage, check sync or assignments {file}')
        owners.update(item['owners'])
        stages.append(item)
    require(stages, 'Wait for first stage sync')
    return config, stages, owners


def qualify(sim):
    log = sim / 'outputs' / ('smoke-' + uid() + '.log')
    print('Running Hudson smoke and launcher checks. Logs under', log.parent, flush=True)
    require(execute(sim, log, [RUNNER, 'smoke', '--jobs', '1', '--tag', log.stem]) == 0,
            f'Smoke failed. Inspect {log}')
    old = sim / SWEEP / 'launcher-selftest'
    if old.exists():
        old.rename(old.with_name('previous-' + uid()))
    log = log.with_name('launcher-' + uid() + '.log')
    require(execute(sim, log, ['tools/sweep_launcher/selftest.py']) == 0,
            f'Launcher self-test failed. Inspect {log}')


def prepare(folder, config):
    sim = checkout(config['id'])
    stamp = sim / 'outputs/qualified.json'
    identity = dict(config=hashed(config), host=socket.gethostname(), python=platform.python_version())
    if not stamp.exists() or read(stamp) != identity:
        if not (sim / MAP).exists():
            with tempfile.TemporaryDirectory(dir=sim / 'outputs') as tmp:
                target = Path(tmp) / 'data'
                unpack(folder / 'map.zip', config['map_sha'], target)
                target.rename(sim / MAP)
        require(probe(sim) == config['probe'], 'Parity check failed. Compare versions, network and ledgers.')
        qualify(sim)
        if stamp.exists():
            stamp.rename(stamp.with_name('old-' + uid() + '.json'))
        publish(stamp, identity)
    require(digest(sim / NET) == config['probe']['network'], 'Local network changed')
    return sim


def audit(dest, config, case, blocks):
    n, seed, p, arm = case
    r = read(dest / 'run.json')
    a = read(dest / 'assignment.json')
    b = read(dest / 'burden.json')
    goals = read(dest / 'goals.json')
    cars = table(dest / 'car_ledger.csv')
    legs = table(dest / 'leg_ledger.csv')
    trips = table(dest / 'trips.csv')
    rule = r['goal_rule']
    horizon = MINUTES * 60
    expected = dict(total=n, seed=seed, share=p, arm=arm, minutes=MINUTES, measure_from_s=WARMUP,
                    drivers='baseline-v4', t_end=horizon, legs_per_trip=1, code=dict(commit=PIN, dirty=False),
                    behaviour=SPECS[arm][0], layers=SPECS[arm][1], sumo_version=config['probe']['sumo'])
    for field, value in expected.items():
        require(r[field] == value, f'{dest} {field} expected {value}, got {r[field]}')
    require(not (dest / 'failed.json').exists() and r['junction_hold']['on']
            and not r['driver_settings_changed']['regular'] and rule['goal_m'] == [2000, 8000]
            and rule['notice_m'] == [1000, 500], f'{dest} driver, goal or junction configuration')
    slots = {t['slot'] for t in trips}
    order = sorted(slots, key=lambda s: int(s.rsplit('_', 1)[1]))
    random.Random(f'share-sweep-v01:assign:{seed}').shuffle(order)
    k = (n*p + 50)//100
    selected = set(order[:k])
    draw = read(dest / 'treated.json')
    require(len(trips) == len(slots) == b['requests'] == a['N'] == n and a['seed'] == seed
            and a['ranking'] == order and a['k'] == len(draw) == k and set(draw) == selected,
            f'{dest} assignment mismatch')
    car_map = {c['slot']: c['car'] for c in cars}
    active = selected.intersection(car_map)
    require(set(car_map) <= slots and len(cars) == len(car_map) == len(goals) == r['placed']
            and len(active) == a['treated_on_road'] == r['treated'] == b['treated']
            and r['layer_counts'].get('UniformAV', {}).get('av_cars', 0) == len(active)
            and all(int(c['treated']) == (c['slot'] in selected) for c in cars + legs)
            and all(x['car'] == car_map[x['slot']] for x in legs), f'{dest} realized fleet mismatch')
    sequences = {s: goals[c] for s, c in car_map.items()}
    inputs = b['inputs']
    require(b == r['burden'] and b['H_s'] == horizon and b['inputs_sha'] == hashed(inputs)[:16]
            and b['cohort_sha'] == hashlib.sha256('\n'.join(sorted(slots)).encode()).hexdigest()[:16]
            and inputs['network_sha'] == config['probe']['network'][:16]
            and inputs['ranking_sha'] == hashed(order)[:16]
            and inputs['goals_sha'] == hashed(sorted((s, seq[:1]) for s, seq in sequences.items()))[:16],
            f'{dest} input mismatch')
    ref, longest = blocks.setdefault((n, seed), (inputs, {}))
    require(ref == inputs, f'{dest} different inputs in pair')
    for slot, seq in sequences.items():
        old = longest.get(slot, [])
        length = min(len(old), len(seq))
        require(seq and seq[:length] == old[:length], f'{dest} goal mismatch {slot}')
        if len(seq) > len(old):
            longest[slot] = seq
    require(len(legs) == r['legs_driven'] and
            sum(l['status'] == 'arrived' for l in legs) == r['legs_arrived'], f'{dest} leg count')
    arrived = Counter(l['slot'] for l in legs if l['status'] == 'arrived'
                      and WARMUP < float(l['end_t']) <= horizon)
    return dict(count=sum(arrived.values()), arrived=arrived, human=slots - selected,
                placed=r['placed'], treated=len(active), fallbacks=rule['first_goal_fallbacks'],
                later=rule['later_goal_fallbacks'], short=rule['driven_legs_short_of_notice'])


def contrasts(metrics):
    scale = 3600 / (MINUTES * 60 - WARMUP)
    for (n, s, p, arm), v in metrics.items():
        if arm != 'av-v7':
            continue
        for other in ('none', 'av-off', 'av-tight-app'):
            base = metrics[n, s, 0 if other == 'none' else p, other]
            human = v['human']
            delta = sum(v['arrived'][slot] - base['arrived'][slot] for slot in human)
            yield dict(total=n, seed=s, share=p, comparator=other, v7_arrivals=v['count'],
                       control_arrivals=base['count'], gain_per_vehicle_hour=(v['count']-base['count'])*scale/n,
                       regular_slots=len(human), regular_gain_per_hour=delta*scale/len(human) if human else 'NA')


def inventory(folder, stages, owners, verify=False):
    found = {}
    for file in (folder / 'results').glob('*.zip'):
        parts = file.name.split('.')
        require(len(parts) == 3 and parts[0] in owners and re.fullmatch('[0-9a-f]{64}', parts[1]),
                f'Unexpected archive {file}')
        key_ = parts[0]
        require(key_ not in found, f'Duplicate result {key_}. Hold for review.')
        if verify:
            require(digest(file) == parts[1], f'Corrupt or syncing {file}')
        found[key_] = file
    previous = {}
    for item in stages:
        if previous:
            old = {k: found[k].name for k in previous if k in found}
            require(len(old) == len(previous) and hashed(old) == item['previous']['inventory'],
                    'Reviewed batch changed or still syncing')
        previous.update(item['owners'])
    return found


def do_case(folder, config, sim, pc, jobs, case, retry):
    label = name(case)
    attempt = uid()
    root = sim / SWEEP / attempt
    dest = root / key(case)
    record = dict(study=hashed(config), pc=pc, jobs=jobs, case=label, attempt=attempt,
                  host=socket.gethostname(), python=platform.python_version(), started=time.time(), retry=retry)
    path = folder / 'events' / f'{label}.{attempt}'
    publish(Path(str(path) + '.start.json'), record)
    print('Running', label, attempt, flush=True)
    try:
        record['command'] = run(sim, dest, case, MINUTES, WARMUP)
        record['elapsed_s'] = round(time.time() - record['started'], 2)
        audit(dest, config, case, {})
        publish(dest / 'receipt.json', record)
        archive = root / 'cell.zip'
        pack(dest, archive)
        target = folder / 'results' / f'{label}.{digest(archive)}.zip'
        publish(target, archive)
        record['archive'] = target.name
        print('Published', label, flush=True)
    except Exception as exc:
        record['error'] = str(exc)
        raise
    finally:
        publish(Path(str(path) + '.end.json'), record)


def work(folder, pc, jobs, retry=''):
    config, stages, owners = state(folder)
    item = stages[-1]
    require(1 <= pc <= item['pcs'], 'This PC number is outside the current roster')
    found = inventory(folder, stages, owners, verify=True)
    todo = [case for stage, case in cases() if stage == item['stage']
            and owners[name(case)] == pc and name(case) not in found]
    if not todo:
        print(f'PC {pc} has no outstanding cases in stage {item["stage"]}')
        return
    for case in todo:
        if any((folder / 'events').glob(name(case) + '.*.start.json')):
            require(retry.strip(), f'{name(case)} already started. Check logs, sync and use --retry "reason"')
    sim = prepare(folder, config)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = [pool.submit(do_case, folder, config, sim, pc, jobs, case, retry)
                   for case in sorted(todo, key=lambda c: -COST[c[0]])]
        try:
            for task in pending:
                task.result()
        finally:
            for task in pending:
                task.cancel()


def write_csv(file, rows):
    with file.open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def merge(folder, next_pcs=None, review=''):
    config, stages, owners = state(folder)
    stage = stages[-1]['stage']
    found = inventory(folder, stages, owners)
    require(set(found) == set(owners), f'Missing {sorted(set(owners) - set(found))}')
    sim = checkout(config['id'])
    tag = 'audit-' + uid()
    root = sim / SWEEP / tag
    blocks, metrics, records = {}, {}, []
    print('Restoring and auditing into', root, flush=True)
    for batch, case in cases():
        if batch > stage:
            continue
        label = name(case)
        source = found[label]
        dest = root / key(case)
        unpack(source, source.name.split('.')[1], dest)
        receipt = read(dest / 'receipt.json')
        require(receipt['study'] == hashed(config) and receipt['pc'] == owners[label]
                and receipt['case'] == label, f'Wrong study, owner or case {label}')
        m = metrics[case] = audit(dest, config, case, blocks)
        records.append(dict(case=label, pc=receipt['pc'], jobs=receipt['jobs'], seconds=receipt['elapsed_s'],
                            placed=m['placed'], treated=m['treated'], first_fallbacks=m['fallbacks'],
                            later_fallbacks=m['later'], short_notice=m['short'], arrivals=m['count'],
                            sha256=source.name.split('.')[1]))
    report = folder / 'reports' / f'{stage:03}-{tag}'
    strict = execute(sim, root / 'strict.log', [RUNNER, 'check', '--tag', tag, '--strict'])
    collected = execute(sim, root / 'collect.log', [RUNNER, 'collect', '--tag', tag])
    integrity = execute(sim, root / 'integrity.log', [RUNNER, 'check', '--tag', tag]) if strict else 0
    write_csv(root / 'inventory.csv', records)
    write_csv(root / 'pairs.csv', list(contrasts(metrics)))
    for f in root.iterdir():
        if f.is_file():
            publish(report / f.name, f)
    require(not integrity and not collected and len(table(root / 'checks.csv')) == len(owners)
            and len(table(root / 'cells.csv')) == len(owners), f'Integrity or collection failed. See {report}')
    flags = [name(c) for c, m in metrics.items() if m['placed'] != c[0] or m['short'] or m['later']]
    snapshot = dict(inventory=hashed({k: f.name for k, f in found.items()}), report=report.name,
                    strict_exit=strict, review=review, extra_flags=flags)
    publish(report / 'review.json', snapshot)
    print(f'{len(owners)} restored. Strict exit {strict}. Additional flagged cases {len(flags)}. See {report}')
    if next_pcs is not None:
        require(review.strip(), 'Record the independent review and backup using --review')
        require(not strict and not flags, 'Hold expansion for incident review. Keep all flagged data.')
        index = STAGES.index(stage) + 1
        require(index < len(STAGES), 'Final stage already reached')
        release(folder, config, STAGES[index], next_pcs, snapshot)
        print('Released stage', STAGES[index])
    return report


def status(folder):
    config, stages, owners = state(folder)
    found = inventory(folder, stages, owners)
    print(f'Stage {stages[-1]["stage"]}. {len(found)}/{len(owners)} archives visible before audit.')
    for i in range(1, stages[-1]['pcs'] + 1):
        todo = [k for k in stages[-1]['owners'] if owners[k] == i and k not in found]
        print('PC', i, 'remaining', len(todo))
        for label in todo:
            events = sorted((folder / 'events').glob(label + '.*.end.json'))
            state_ = 'pending'
            if events:
                state_ = 'check failure or sync'
            elif any((folder / 'events').glob(label + '.*.start.json')):
                state_ = 'started or interrupted'
            print(' ', label, state_)


def main():
    require(Path.cwd().resolve() == ROOT, 'Run from the research checkout root')
    require(sys.version_info[:2] == (3, 11), 'Use the Python 3.11 traffic environment')
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for cmd in ('estimate', 'init', 'prepare', 'work', 'status', 'merge', 'advance'):
        p = sub.add_parser(cmd)
        if cmd != 'estimate':
            p.add_argument('folder', type=Path)
        if cmd in ('init', 'advance', 'estimate'):
            p.add_argument('--pcs', type=int, required=True, choices=range(1, 33))
        if cmd in ('work', 'estimate'):
            p.add_argument('--jobs', type=int, default=2, choices=range(1, 33))
        if cmd == 'work':
            p.add_argument('--pc', type=int, required=True)
            p.add_argument('--retry', default='')
        if cmd == 'advance':
            p.add_argument('--review', required=True)
    a = parser.parse_args()
    if a.action == 'estimate':
        return estimate(a.pcs, a.jobs)
    folder = a.folder.resolve()
    if a.action == 'init':
        init(folder, a.pcs)
    elif a.action == 'prepare':
        print('Qualified', prepare(folder, state(folder)[0]))
    elif a.action == 'work':
        work(folder, a.pc, a.jobs, a.retry)
    elif a.action == 'status':
        status(folder)
    elif a.action == 'merge':
        merge(folder)
    elif a.action == 'advance':
        merge(folder, a.pcs, a.review)


if __name__ == '__main__':
    main()
