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
            fleet.init(folder, 2)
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
