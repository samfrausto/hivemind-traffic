"""Two independent queues for recovering the existing v7 pilot. No cloud credentials."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

if __package__:
    from . import start_v7_pc as starter
    from . import v7_fleet as f
else:
    import start_v7_pc as starter
    import v7_fleet as f

HOME = f.ROOT / 'outputs' / 'independent'
ROLES = {'sam': 1, 'hudson': 2}
# A population and seed stay together, including all five positive shares and all controls.
BLOCKS = {'sam': [(1400, 3), (500, 2), (250, 2), (500, 3), (250, 3)],
          'hudson': [(1400, 1), (500, 1), (250, 1), (1400, 2)]}
INPUTS = ('study.json', 'coordinator.txt', 'map.zip', 'stage-007.json')
PLAN = 'v7-independent-v1'


def design():
    data = list(f.cases())
    grouped = {b: [case for _, case in data if case[:2] == b] for b in sum(BLOCKS.values(), [])}
    f.require(len(grouped) == 9 and all(len(rows) == 16 for rows in grouped.values()), 'Incomplete plan')
    return grouped


def owned(role):
    grid = design()
    return {f.name(c): c for b in BLOCKS[role] for c in grid[b]}


def previous():
    return {k for k, pc in f.assignments(7, 2).items() if pc == 2}


def version():
    return f.hashed([PLAN, BLOCKS, f.protocol(), Path(__file__).read_text(encoding='utf-8'),
                     Path(starter.__file__).read_text(encoding='utf-8')])


def plan():
    for role in ROLES:
        cases = owned(role)
        old = previous().intersection(cases)
        print(role, len(cases), 'cases,', len(old), 'preserved,', len(cases)-len(old), 'new', BLOCKS[role])


@contextlib.contextmanager
def lock():
    """Prevent a concurrent writer in one local checkout. Never lock through cloud sync."""
    HOME.parent.mkdir(exist_ok=True)
    with (HOME.parent / 'independent.lock').open('a+b') as fp:
        fp.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def read_inputs(folder, study):
    cfg, stages, _ = f.state(folder)
    f.require(re.fullmatch('[0-9a-f]{12}', study) and study == cfg['id'] ==
              (folder / 'coordinator.txt').read_text().strip(), 'Wrong study ID')
    f.require(len(stages) == 1 and stages[0]['pcs'] == 2 and stages[0]['previous'] is None,
              'Expected the original two-PC stage 7 snapshot')
    f.require(f.digest(folder / 'map.zip') == cfg['map_sha'], 'Corrupt reference map')
    return cfg


def copy_seed(source, dest, role):
    """Read only the four study inputs and the original PC 2 evidence, never arbitrary ZIP paths."""
    allowed = previous()
    files = set()

    def take(path, stream):
        if path in INPUTS:
            rel = path
        elif re.fullmatch(r'(results|events)/[A-Za-z0-9_.-]+', path):
            filename = path.split('/')[1]
            if filename.startswith('.') or filename.endswith('.part'):
                return
            key = filename.split('.')[0]
            f.require(key in allowed, 'Snapshot includes other work. Reconcile it first: ' + filename)
            if role == 'sam':
                return
            if path.startswith('results/'):
                f.require(re.fullmatch(re.escape(key) + r'\.[0-9a-f]{64}\.zip', filename), path)
            else:
                f.require(re.fullmatch(re.escape(key) + r'\.[0-9a-f]{12}\.(start|end)\.json', filename), path)
            rel = path
        else:
            f.require(not path.startswith(('stage-', 'results/', 'events/')), 'Unexpected file ' + path)
            return
        f.require(rel not in files, 'Duplicate entry ' + rel)
        files.add(rel)
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as out:
            shutil.copyfileobj(stream, out)
        f.require(target.stat().st_size > 0, 'Empty input ' + rel)

    if source.is_dir():
        for path in source.rglob('*'):
            if path.is_file():
                with path.open('rb') as stream:
                    take(path.relative_to(source).as_posix(), stream)
    else:
        with zipfile.ZipFile(source) as z:
            roots = [p[:-len('study.json')] for p in z.namelist()
                     if p.split('/')[-1] == 'study.json' and '__MACOSX' not in p.split('/')]
            f.require(len(roots) == 1, 'Expected exactly one study.json in the Drive download')
            f.require(sum(i.file_size for i in z.infolist()) < 512*1024**2, 'Use the small startup download')
            for i in z.infolist():
                if not i.is_dir() and i.filename.startswith(roots[0]):
                    with z.open(i) as stream:
                        take(i.filename[len(roots[0]):], stream)
    f.require(set(INPUTS) <= files, 'Missing startup files. Keep map.zip intact.')


def init(role, source, study):
    f.require(not HOME.exists(), 'Already initialized here. Run status, do not reinitialize.')
    HOME.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HOME.parent) as tmp:
        local = Path(tmp) / 'data'
        local.mkdir()
        copy_seed(source, local, role)
        cfg = read_inputs(local, study)
        found = f.inventory(local, [], owned(role), verify=True)
        required = previous() if role == 'hudson' else set()
        f.require(set(found) == required, 'Hudson must include all three original PC 2 archives')
        old = {k: path.name for k, path in found.items()}
        f.publish(local / 'worker.json', dict(role=role, study=study, config=f.hashed(cfg),
                                             plan=PLAN, version=version(), preserved=old))
        if found:
            inspect(local, list(old))
        local.rename(HOME)
    status()


def state(folder, verify=True):
    worker = f.read(folder / 'worker.json')
    role = worker['role']
    cfg = read_inputs(folder, worker['study'])
    f.require(worker['version'] == version() and worker['config'] == f.hashed(cfg)
              and worker['plan'] == PLAN, 'Plan, study or code changed')
    found = f.inventory(folder, [], owned(role), verify=verify)
    old = worker['preserved']
    f.require(set(old) == (previous() if role == 'hudson' else set())
              and all(k in found and old[k] == found[k].name for k in old),
              'Changed or missing original results')
    return role, cfg, found


def status():
    role, cfg, found = state(HOME, verify=False)
    rows = owned(role)
    print(PLAN, cfg['id'], role, len(found), '/', len(rows), 'archives visible,',
          len(rows)-len(found), 'remaining. Run audit for raw verification.')
    for block in BLOCKS[role]:
        todo = [k for k, case in rows.items() if case[:2] == block and k not in found]
        print(block, len(todo), 'remaining')
        for k in todo:
            if any((HOME / 'events').glob(k + '.*.start.json')):
                print('  started or interrupted:', k)
    for note in sorted((HOME / 'reports').glob('*/review.json')):
        r = f.read(note)
        print(note.parent.name, r['count'], 'cases,', len(r['flags']), 'flagged')


def qualify(cfg, jobs):
    # Keep the original probe, A/A, launcher self-test and direct comparison on both systems.
    if sys.platform.startswith('linux'):
        f.require(shutil.which('pgrep'), 'Install procps before qualification')
    os.environ.pop('SUMO_HOME', None)
    os.environ.pop('SUMO_BINARY', None)
    try:
        sim = f.prepare(HOME, cfg, jobs)
    except ValueError as err:
        if 'Parity check failed' in str(err):
            observed = f.probe(f.checkout(cfg['id']))
            different = [k for k in observed if observed[k] != cfg['probe'][k]]
            raise ValueError(f'Reference mismatch in {different}. Stop before production. Do not edit hashes.') from err
        raise
    starter.parity(f, sim)
    print('Qualified', sim, flush=True)
    return sim


def raw(folder, keys, target, blocks):
    role, cfg, found = state(folder, verify=False)
    rows = owned(role)
    records, metrics = [], {}
    for label in keys:
        case, path = rows[label], found[label]
        dest = target / f.key(case)
        f.unpack(path, path.name.split('.')[1], dest)
        r = f.read(dest / 'receipt.json')
        f.require(r['study'] == f.hashed(cfg) and r['case'] == label and r['pc'] == ROLES[role]
                  and re.fullmatch('[0-9a-f]{12}', r['attempt']), 'Receipt mismatch ' + label)
        m = metrics[case] = f.audit(dest, cfg, case, blocks)
        records.append(dict(case=label, owner=role, attempt=r['attempt'], host=r['host'],
                            jobs=r['jobs'], seconds=r['elapsed_s'], placed=m['placed'],
                            treated=m['treated'], arrivals=m['count'], first_fallbacks=m['fallbacks'],
                            later_fallbacks=m['later'], short_notice=m['short'], sha256=path.name.split('.')[1]))
    return records, metrics


def inspect(folder, keys):
    with tempfile.TemporaryDirectory(dir=HOME.parent) as tmp:
        raw(folder, keys, Path(tmp), {})


def audit(parts, output):
    """Audit complete population/seed blocks. Retain the CSVs and logs, restore raw files only temporarily."""
    cfg = state(parts[0][0], False)[1]
    sim = f.checkout(cfg['id'])
    tag = 'ind-' + f.uid()
    root = sim / f.SWEEP / tag
    report = output / 'reports' / tag
    print('Auditing', report, flush=True)
    metrics, records, blocks = {}, [], {}
    for folder, keys in parts:
        f.require(state(folder, False)[1] == cfg, 'Different studies')
        rows, data = raw(folder, keys, root, blocks)
        f.require(not set(data).intersection(metrics), 'Duplicate case in audit')
        records.extend(rows)
        metrics.update(data)
    expected = {c for block in blocks for c in design()[block]}
    f.require(expected and expected == set(metrics), 'Incomplete comparison block')
    strict = f.execute(sim, root / 'strict.log', [f.RUNNER, 'check', '--tag', tag, '--strict'])
    integrity = f.execute(sim, root / 'integrity.log', [f.RUNNER, 'check', '--tag', tag]) if strict else 0
    collect = f.execute(sim, root / 'collect.log', [f.RUNNER, 'collect', '--tag', tag])
    for file in root.iterdir():
        if file.is_file():
            f.publish(report / file.name, file)
    f.require(not collect and not integrity, f'Collection or integrity failure. See {report}')
    checks = f.table(report / 'checks.csv')
    for table in (checks, f.table(report / 'cells.csv')):
        observed = [(int(r['total']), int(r['seed']), int(r['share']), r['arm']) for r in table]
        f.require(len(observed) == len(expected) and set(observed) == expected, 'Wrong exported inventory')
    issues = [r['cell'] for r in checks if r['flags']]
    f.require(strict == 0 or (strict == 1 and issues), 'Unexpected strict check failure')
    flags = issues + [f.name(c) for c, m in metrics.items() if m['placed'] != c[0] or m['later'] or m['short']]
    pairs = list(f.contrasts(metrics))
    f.require(len(pairs) == 3 * sum(c[3] == 'av-v7' for c in expected), 'Missing contrasts')
    f.write_csv(report / 'inventory.csv', records)
    f.write_csv(report / 'pairs.csv', pairs)
    snapshot = dict(study=f.hashed(cfg), version=version(), count=len(metrics), contrasts=len(pairs),
                    inventory={row['case']: row['sha256'] for row in records}, flags=flags, strict_exit=strict,
                    files={p.name: f.digest(p) for p in report.iterdir() if p.is_file()})
    f.publish(report / 'review.json', snapshot)
    print(tag, len(records), 'cases,', len(pairs), 'contrasts,', len(flags), 'flags. Review required.')
    # Only a fresh, generated audit tree is removed. The authoritative ZIPs are never deleted.
    f.require(root.parent == sim / f.SWEEP and re.fullmatch('ind-[a-f0-9]{12}', root.name), 'Bad audit root')
    shutil.rmtree(root)
    return report


def check_available():
    role, cfg, found = state(HOME)
    rows = owned(role)
    complete = [b for b in BLOCKS[role] if all(k in found for k, c in rows.items() if c[:2] == b)]
    partial = [k for k in found if rows[k][:2] not in complete]
    if partial:
        inspect(HOME, partial)
        print('Raw files verified for', len(partial), 'cases awaiting their block. No partial comparisons.')
    if complete:
        return audit([(HOME, [k for k in found if rows[k][:2] in complete])], HOME)
    print('No complete blocks yet')


def work(jobs, limit, retry):
    role, cfg, found = state(HOME)
    rows = owned(role)
    if len(found) == len(rows):
        print('All assigned cases are present. Use audit.')
        return
    if found:
        inspect(HOME, list(found))
    sim = qualify(cfg, jobs)
    ran = 0
    for block in BLOCKS[role]:
        keys = [k for k, c in rows.items() if c[:2] == block]
        todo = [k for k in keys if k not in found]
        todo = [k for k in todo if not f.recover(HOME, cfg, sim, ROLES[role], k)]
        if not todo:
            _, _, found = state(HOME)
            fingerprints = {k: found[k].name.split('.')[1] for k in keys}
            if not any(f.read(p)['inventory'] == fingerprints for p in (HOME / 'reports').glob('*/review.json')):
                audit([(HOME, keys)], HOME)
            continue
        if limit:
            todo = todo[:limit-ran]
        for k in todo:
            if any((HOME / 'events').glob(k + '.*.start.json')):
                f.require(retry.strip(), f'Inspect the interrupted attempt {k} before --retry "reason"')
        # In-flight children finish into distinct paths. Cancel queued cases on an execution error.
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            pending = [pool.submit(f.do_case, HOME, cfg, sim, ROLES[role], jobs, rows[k], retry) for k in todo]
            try:
                for task in pending:
                    task.result()
            finally:
                for task in pending:
                    task.cancel()
        ran += len(todo)
        _, _, found = state(HOME)
        if set(keys) <= set(found):
            audit([(HOME, keys)], HOME)
        if limit and ran >= limit:
            break
    status()


def verify_report(folder, report_id):
    f.require(re.fullmatch('ind-[a-f0-9]{12}', report_id), 'Invalid report ID')
    report = folder / 'reports' / report_id
    snapshot = f.read(report / 'review.json')
    role, cfg, found = state(folder)
    f.require(set(found) == set(owned(role)) and snapshot['version'] == version() and
              snapshot['study'] == f.hashed(cfg) and snapshot['inventory'] ==
              {k: p.name.split('.')[1] for k, p in found.items()}, 'Run audit again on the full local queue')
    files = {p.name: f.digest(p) for p in report.iterdir() if p.is_file() and p.name != 'review.json'}
    f.require(snapshot['files'] == files, 'Report changed after audit')
    return snapshot, f.digest(report / 'review.json')


def sign(report_id, reviewer, note, retain):
    snapshot, sha = verify_report(HOME, report_id)
    f.require(reviewer.strip() and note.strip(), 'Supply reviewer and findings')
    f.require(not snapshot['flags'] or retain, 'Document the incidents before using --retain-flags')
    decision = dict(report=report_id, sha=sha, reviewer=reviewer, note=note,
                    time=time.time(), retained=retain)
    f.publish(HOME / 'reviews' / (report_id + '.json'), decision)
    print('Local sign-off recorded. Export with --report', report_id)


def verify_sign(folder, report_id):
    snapshot, sha = verify_report(folder, report_id)
    decision = f.read(folder / 'reviews' / (report_id + '.json'))
    f.require(decision['sha'] == sha and decision['report'] == report_id
              and decision['reviewer'].strip() and decision['note'].strip()
              and (not snapshot['flags'] or decision['retained']), 'Invalid review record')
    return decision


def export(report_id=None):
    role, cfg, found = state(HOME)
    kind = 'checkpoint'
    if report_id:
        verify_sign(HOME, report_id)
        kind = 'reviewed'
    dest = HOME.parent / 'exports'
    dest.mkdir(exist_ok=True)
    tmp = dest / (f.uid() + '.part')
    with zipfile.ZipFile(tmp, 'x', zipfile.ZIP_STORED) as z:
        z.writestr('bundle.json', json.dumps(dict(version=version(), role=role, report=report_id,
                                                  study=cfg['id'], count=len(found))))
        for path in sorted(HOME.rglob('*')):
            if path.is_file() and not path.name.endswith('.part'):
                z.write(path, path.relative_to(HOME).as_posix())
    with zipfile.ZipFile(tmp) as z:
        f.require(z.testzip() is None, 'Bundle copy failed')
    final = dest / f'{role}-{kind}-{f.uid()}.{f.digest(tmp)}.zip'
    tmp.rename(final)
    print('Copy this private file to another disk and verify SHA-256 before stopping a rented host:', final)
    return final


def restore(file, dest):
    f.require(re.fullmatch(r'(sam|hudson)-(reviewed|checkpoint)-[0-9a-f]{12}\.[a-f0-9]{64}\.zip', file.name),
              'Keep the original bundle name')
    with tempfile.TemporaryDirectory(dir=HOME.parent) as tmp:
        copy = Path(tmp) / 'copy'
        f.unpack(file, file.name.split('.')[1], copy)
        meta = f.read(copy / 'bundle.json')
        (copy / 'bundle.json').unlink()
        role, cfg, found = state(copy)
        f.require(meta['version'] == version() and role == meta['role'] and
                  cfg['id'] == meta['study'] and len(found) == meta['count'], 'Bundle mismatch')
        if meta['report']:
            verify_sign(copy, meta['report'])
        f.require(not dest.exists(), 'Restore only in a fresh working directory')
        copy.rename(dest)
    return meta


def combine(files):
    with tempfile.TemporaryDirectory(dir=HOME.parent) as tmp:
        parts, reviews = [], {}
        for i, file in enumerate(files):
            folder = Path(tmp) / str(i)
            meta = restore(file, folder)
            role = meta['role']
            f.require(meta['report'] and role not in reviews, 'Need one reviewed export from each role')
            reviews[role] = verify_sign(folder, meta['report'])
            parts.append((folder, list(owned(role))))
        f.require(set(reviews) == set(ROLES), 'Missing role')
        report = audit(parts, HOME.parent / 'combined')
        f.publish(report / 'reviewers.json', reviews)
        print('Combined audit complete. Review flags and verify private backups before analysis.', report)
        return report


def main():
    f.require(sys.version_info[:2] == (3, 11), 'Use Python 3.11')
    f.require(Path.cwd().resolve() == f.ROOT, 'Start in the research checkout root')
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for name in ('plan', 'status', 'audit'):
        sub.add_parser(name)
    p = sub.add_parser('setup')
    p.add_argument('role', choices=ROLES)
    p.add_argument('source', type=Path)
    p.add_argument('--id', required=True, help='original study ID from coordinator.txt')
    for name in ('qualify', 'run'):
        p = sub.add_parser(name)
        p.add_argument('--jobs', type=int, default=2, choices=range(1, 33))
    p.add_argument('--limit', type=int, help='cap the number of new cases in this invocation')
    p.add_argument('--retry', default='', help='reason for retrying an identified execution failure')
    p = sub.add_parser('review')
    p.add_argument('report')
    p.add_argument('--reviewer', required=True)
    p.add_argument('--note', required=True)
    p.add_argument('--retain-flags', action='store_true')
    sub.add_parser('export').add_argument('--report', help='signed report ID, omit for recovery checkpoint')
    sub.add_parser('restore').add_argument('file', type=Path)
    sub.add_parser('combine').add_argument('files', type=Path, nargs=2)
    args = parser.parse_args()
    if args.action == 'plan':
        return plan()
    if args.action == 'status':
        return status()
    with lock():
        if args.action == 'setup':
            init(args.role, args.source, args.id)
        elif args.action == 'qualify':
            qualify(state(HOME)[1], args.jobs)
        elif args.action == 'run':
            f.require(args.limit is None or args.limit > 0, 'Use a positive case limit')
            work(args.jobs, args.limit, args.retry)
        elif args.action == 'audit':
            check_available()
        elif args.action == 'review':
            sign(args.report, args.reviewer, args.note, args.retain_flags)
        elif args.action == 'export':
            export(args.report)
        elif args.action == 'restore':
            restore(args.file, HOME)
            status()
        elif args.action == 'combine':
            combine(args.files)


if __name__ == '__main__':
    main()
