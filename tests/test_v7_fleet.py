"""Inventory, transfer failures and two local PCs running short real SUMO cells."""
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import v7_fleet as fleet  # noqa: E402
import v7_independent as solo  # noqa: E402
import start_v7_pc as starter  # noqa: E402


@pytest.mark.parametrize('pcs', [1, 2, 3, 4, 5])
def test_all_assignments(pcs):
    tasks = list(fleet.cases())
    assert Counter(stage for stage, _ in tasks) == {7: 7, 21: 14, 48: 27, 80: 32, 144: 64}
    seen = set()
    for stage in fleet.STAGES:
        owners = fleet.assignments(stage, pcs)
        assert owners == fleet.assignments(stage, pcs)
        assert set(owners.values()) == set(range(1, pcs + 1))
        assert not seen.intersection(owners)
        seen.update(owners)
        assert len(seen) == stage
    assert seen == {fleet.name(case) for _, case in tasks}
    assert sum(case[3] == 'av-v7' for _, case in tasks) == 45
    fleet.estimate(pcs, 4)


def test_scoring_window_and_matched_regular_slots():
    legs = [dict(slot='a', status='arrived', start_t=0, end_t=t) for t in [1200, 1201, 2400, 2401]]
    legs.append(dict(slot='b', status='unfinished', end_t=2400))
    assert fleet.arrivals(legs, 1200, 2400) == {'a': 2}
    data = {}
    for arm in fleet.SPECS:
        counts = Counter(a=3, b=1) if arm == 'av-v7' else Counter(a=1, b=2)
        data[2, 1, 0 if arm == 'none' else 50, arm] = dict(
            count=sum(counts.values()), arrived=counts, human={'b'})
    rows = list(fleet.contrasts(data))
    assert len(rows) == 3
    assert all(r['gain_per_vehicle_hour'] == 1.5 and r['regular_gain_per_hour'] == -3 for r in rows)


def test_separate_open_merge_plan(monkeypatch, tmp_path):
    monkeypatch.setattr(fleet, 'ROOT', tmp_path)
    folder = fleet.preview(5)
    assert len(fleet.table(folder / 'pilot.csv')) == 144
    rows = fleet.table(folder / 'merge-planning-only.csv')
    assert len(rows) == 144
    assert all(r['status'].startswith('blocked') for r in rows)
    assert len({(r['inflow'], r['ramp'], r['share']) for r in rows}) == 54


def test_reject_partial_duplicate_corrupt_and_unsafe(tmp_path):
    folder = tmp_path / 'results'
    folder.mkdir()
    (folder / 'upload.part').touch()
    owners = {'abc': 1}
    assert not fleet.inventory(tmp_path, [], owners)
    file = folder / ('abc.' + '1'*64 + '.zip')
    with zipfile.ZipFile(file, 'w') as z:
        z.writestr('../escape', b'no')
    with pytest.raises(ValueError, match='Checksum'):
        fleet.unpack(file, '0'*64, tmp_path / 'bad')
    with pytest.raises(ValueError, match='Unsafe path'):
        fleet.unpack(file, fleet.digest(file), tmp_path / 'bad')
    with pytest.raises(ValueError, match='Corrupt'):
        fleet.inventory(tmp_path, [], owners, verify=True)
    shutil.copyfile(file, folder / ('abc.' + '2'*64 + '.zip'))
    with pytest.raises(ValueError, match='Duplicate'):
        fleet.inventory(tmp_path, [], owners)
    with pytest.raises(ValueError, match='Unexpected'):
        fleet.inventory(tmp_path, [], {})


def test_real_cells_on_two_local_workers(monkeypatch):
    pytest.importorskip('libsumo')
    if not (ROOT / '.git').exists():
        pytest.skip('Needs a Git checkout')
    # CI has a shallow checkout. Test against its own revision only, in two
    # fresh detached worktrees. No generated case qualifies for research.
    monkeypatch.setattr(fleet, 'PIN', fleet.git(ROOT, 'rev-parse', 'HEAD'))
    monkeypatch.setattr(fleet, 'COST', {60: 1})
    monkeypatch.setattr(fleet, 'STAGES', (7, 10))
    monkeypatch.setattr(fleet, 'MINUTES', 0.5)
    monkeypatch.setattr(fleet, 'WARMUP', 5)
    grid = [(7 if p != 25 else 10, (60, 1, p, arm)) for p in (0, 50, 100, 25)
            for arm in fleet.SPECS if (p == 0) == (arm == 'none')]
    monkeypatch.setattr(fleet, 'cases', lambda: iter(grid))
    monkeypatch.setattr(fleet, 'qualify', lambda sim, jobs: None)  # exclude the long 27-cell machine check
    checkout = fleet.checkout
    roots = set()
    second = fleet.uid()
    pc = 1

    def host(study):
        path = checkout(study if pc == 1 else second)
        roots.add(path)
        return path

    monkeypatch.setattr(fleet, 'checkout', host)
    (ROOT / 'outputs').mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=ROOT / 'outputs') as tmp:
            folder = Path(tmp)
            with pytest.raises(RuntimeError, match='must wait'):
                starter.join(fleet, folder, 2, 'invalid')
            study = starter.join(fleet, folder, 1)['id']
            with pytest.raises(RuntimeError, match='does not match'):
                starter.join(fleet, folder, 2, 'invalid')
            assert starter.join(fleet, folder, 2, study)['id'] == study
            assert starter.join(fleet, folder, 1)['id'] == study
            fleet.work(folder, pc, 2)
            fleet.status(folder)
            # Simulate an interrupted transfer. Restore from PC 1 without a second simulation.
            archive = next((folder / 'results').glob('*.zip'))
            archive.unlink()
            fleet.work(folder, pc, 2)
            assert archive.is_file()
            with pytest.raises(ValueError, match='Missing'):
                fleet.merge(folder)
            pc = 2
            fleet.work(folder, pc, 2)
            fleet.work(folder, pc, 2)
            assert len(roots) == 2
            assert len(list((folder / 'events').glob('*.start.json'))) == 7
            pc = 1
            report = fleet.merge(folder)
            assert len(fleet.table(report / 'checks.csv')) == 7
            assert len(fleet.table(report / 'cells.csv')) == 7
            pairs = fleet.table(report / 'pairs.csv')
            assert len(pairs) == 6
            assert all((r['regular_gain_per_hour'] == 'NA') == (r['share'] == '100') for r in pairs)
            assert fleet.read(report / 'review.json')['strict_exit'] == 0
            # Feed the real PC 2 exports to the new importer, then replay the four
            # remaining real cells through its packaging and per-block audit code.
            snapshot = folder / 'snapshot'
            snapshot.mkdir()
            for file in solo.INPUTS:
                shutil.copyfile(folder / file, snapshot / file)
            (snapshot / 'results').mkdir()
            for label in solo.previous():
                shutil.copy(next((folder / 'results').glob(label + '.*.zip')), snapshot / 'results')
            with monkeypatch.context() as patch:
                patch.setattr(solo, 'HOME', folder / 'independent')
                patch.setattr(solo, 'BLOCKS', {'hudson': [(60, 1)]})
                patch.setattr(solo, 'design', lambda: {(60, 1): [c for stage, c in grid if stage == 7]})
                sim = host(study)
                patch.setattr(solo, 'qualify', lambda *a: sim)
                patch.setattr(fleet, 'recover', lambda *a: False)

                def replay(sim, dest, case, minutes, warmup):
                    src = sim / fleet.SWEEP / report.name.split('-', 1)[1] / fleet.key(case)
                    shutil.copytree(src, dest, ignore=shutil.ignore_patterns('receipt.json'))
                    return ['test replay']

                patch.setattr(fleet, 'run', replay)
                solo.init('hudson', snapshot, study)
                solo.work(2, None, '')
                local = next((solo.HOME / 'reports').iterdir())
                assert sorted(fleet.table(local / 'pairs.csv'), key=str) == sorted(pairs, key=str)
                assert len(solo.state(solo.HOME)[2]) == 7
            with pytest.raises(ValueError, match='Record the independent'):
                fleet.advance(folder, 3, report.name, '')
            extra = report / 'sync-conflict.csv'
            extra.touch()
            with pytest.raises(ValueError, match='Report changed'):
                fleet.advance(folder, 3, report.name, 'test audit')
            extra.unlink()
            fleet.advance(folder, 3, report.name, 'test audit')
            assert len(fleet.state(folder)[2]) == 10
            next((folder / 'results').glob('*.zip')).unlink()
            with pytest.raises(ValueError, match='Reviewed batch changed'):
                fleet.state(folder)
                fleet.status(folder)
    finally:
        for path in roots:
            assert path.parent == ROOT / 'outputs' and path.name.startswith('v7-')
            subprocess.run(['git', 'worktree', 'remove', '--force', str(path)], cwd=ROOT, check=True)


def test_starter_finds_only_existing_study_and_checks_preview(tmp_path):
    shared = tmp_path / 'My Drive' / starter.FOLDER
    shared.mkdir(parents=True)
    assert starter.choose_study(drives=[tmp_path]) == shared.resolve()
    with pytest.raises(RuntimeError, match='existing synced'):
        starter.choose_study(tmp_path)
    (shared / 'coordinator.txt').write_text('building')
    with pytest.raises(RuntimeError, match='incomplete'):
        starter.join(fleet, shared, 1)
    plan = starter.preview(ROOT)
    assert plan['runs']['total'] == 5 and plan['arms'] == ['human', 'av-off', 'av-v7']


def test_starter_rejects_ledger_drift_and_caches_parity(monkeypatch, tmp_path):
    monkeypatch.setattr(starter, 'preview', lambda path: starter_plan)
    starter_plan = {'runs': {'total': 5}}
    monkeypatch.setattr(fleet, 'uid', lambda: 'test')
    case = fleet.key((600, 1, 80, 'av-off'))
    src = tmp_path / fleet.SWEEP / 'launcher-selftest' / case
    dst = tmp_path / fleet.SWEEP / 'parity-test' / case
    src.mkdir(parents=True)
    (src / 'burden.json').write_text('{"inputs_sha":"known"}')
    for filename in ('trips.csv', 'car_ledger.csv', 'leg_ledger.csv'):
        (src / filename).write_text('example\n1\n')

    def direct(sim, out, params, minutes, warmup):
        assert sim == tmp_path and out == dst and fleet.key(params) == case
        assert (minutes, warmup) == (5, 120)
        shutil.copytree(src, out, dirs_exist_ok=True)

    monkeypatch.setattr(fleet, 'run', direct)

    def drift(*args):
        direct(*args)
        (dst / 'car_ledger.csv').write_text('example\n2\n')

    monkeypatch.setattr(fleet, 'run', drift)
    with pytest.raises(RuntimeError, match='parity failed'):
        starter.parity(fleet, tmp_path)
    monkeypatch.setattr(fleet, 'run', direct)
    starter.parity(fleet, tmp_path)
    monkeypatch.setattr(fleet, 'run', lambda *args: pytest.fail('replayed parity'))
    starter.parity(fleet, tmp_path)
