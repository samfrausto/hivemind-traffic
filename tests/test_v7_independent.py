"""Test the recovery plan without touching live data or requiring a cloud account."""
import sys
import zipfile
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import v7_fleet as f  # noqa: E402
import v7_independent as solo  # noqa: E402


def test_rosters_exhaust_original_manifest():
    sam, hudson = solo.owned('sam'), solo.owned('hudson')
    assert (len(sam), len(hudson)) == (80, 64)
    assert not set(sam) & set(hudson)
    assert set(sam) | set(hudson) == {f.name(c) for _, c in f.cases()}
    assert len(solo.previous()) == 3 and solo.previous() <= set(hudson)
    assert len(set(hudson) - solo.previous()) == 61
    assert set(f.assignments(7, 2)) <= set(hudson)
    for rows in (sam, hudson):
        for block in set(c[:2] for c in rows.values()):
            assert Counter(c[3] for c in rows.values() if c[:2] == block) == {
                'none': 1, 'av-v7': 5, 'av-off': 5, 'av-tight-app': 5}
    solo.plan()


def seed(tmp_path):
    folder = tmp_path / 'source'
    folder.mkdir()
    study = 'abcd1234abcd'
    (folder / 'coordinator.txt').write_text(study)
    (folder / 'map.zip').write_bytes(b'test only')
    cfg = dict(id=study, protocol=f.protocol(), map_sha=f.digest(folder / 'map.zip'))
    f.publish(folder / 'study.json', cfg)
    f.release(folder, cfg, 7, 2)
    return folder, study, cfg


def test_wrong_inputs_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(solo, 'HOME', tmp_path / 'home')
    source, study, cfg = seed(tmp_path)
    with pytest.raises(ValueError, match='Wrong study'):
        solo.init('sam', source, '0123456789ab')
    with pytest.raises(ValueError, match='all three'):
        solo.init('hudson', source, study)
    (source / 'map.zip').write_bytes(b'bad')
    with pytest.raises(ValueError, match='Corrupt'):
        solo.init('sam', source, study)
    assert not solo.HOME.exists()


def test_offline_restart_review_and_merge(monkeypatch, tmp_path):
    # Simulate runner outputs here. test_v7_fleet exercises real ledgers and the real collector.
    sam, hud = tmp_path / 'sam', tmp_path / 'hud'
    monkeypatch.setattr(solo, 'HOME', sam)
    source, study, cfg = seed(tmp_path)
    sim = tmp_path / 'sim'
    monkeypatch.setattr(solo, 'qualify', lambda *args: sim)
    monkeypatch.setattr(f, 'checkout', lambda study: sim)
    grid = solo.design()
    monkeypatch.setattr(solo, 'design', lambda: grid)
    monkeypatch.setattr(solo, 'BLOCKS', {'sam': [(1400, 3)], 'hudson': [(1400, 1)]})

    def cell(sim, dest, case, minutes, warmup):
        dest.mkdir(parents=True)
        f.publish(dest / 'run.json', dict(total=case[0], seed=case[1], share=case[2], arm=case[3]))
        return ['test']

    def validate(dest, cfg, case, blocks):
        assert f.read(dest / 'run.json')['arm'] == case[3]
        blocks[case[:2]] = True
        return dict(count=0, arrived=Counter(), human=set(), placed=case[0], treated=0,
                    fallbacks=0, later=0, short=0)

    def execute(sim, log, args):
        log.write_text('fixture')
        root = log.parent
        rows = [dict(f.read(file), flags='incident', cell=file.parent.name)
                for file in root.glob('n*/seed-*/p*/*/run.json')]
        output = root / ('checks.csv' if args[1] == 'check' else 'cells.csv')
        if not output.exists():
            f.write_csv(output, rows)
        return int('--strict' in args)

    monkeypatch.setattr(f, 'run', cell)
    monkeypatch.setattr(f, 'audit', validate)
    monkeypatch.setattr(f, 'execute', execute)
    for key in solo.previous():
        f.do_case(source, cfg, sim, 2, 2, solo.owned('hudson')[key], '')
    download = tmp_path / 'download.zip'
    with zipfile.ZipFile(download, 'w') as z:
        for file in source.rglob('*'):
            if file.is_file():
                z.write(file, 'folder/' + file.relative_to(source).as_posix())
    solo.init('sam', download, study)
    assert not solo.state(sam)[2]
    with pytest.raises(ValueError, match='Already initialized'):
        solo.init('hudson', download, study)
    solo.work(2, 1, '')
    assert len(solo.state(sam)[2]) == 1
    short = solo.export()
    with pytest.raises(ValueError, match='reviewed'):
        solo.combine([short])
    restored = tmp_path / 'other'
    solo.restore(short, restored)
    assert len(solo.state(restored)[2]) == 1
    bundles = []
    for home in (sam, hud):
        monkeypatch.setattr(solo, 'HOME', home)
        if home == hud:
            solo.init('hudson', source, study)
            assert len(solo.state(home)[2]) == 3
        solo.work(3, None, '')
        assert len(solo.state(home)[2]) == 16
        assert len(list((home / 'events').glob('*.start.json'))) == 16
        solo.work(3, None, '')
        report = solo.check_available()
        with pytest.raises(ValueError, match='incidents'):
            solo.sign(report.name, 'Test', 'checked', False)
        solo.sign(report.name, 'Test', 'kept flags', True)
        bundles.append(solo.export(report.name))
        (report / 'pairs.csv').write_text('tampered')
        with pytest.raises(ValueError, match='changed'):
            solo.verify_sign(home, report.name)
    with pytest.raises(ValueError, match='one reviewed'):
        solo.combine([bundles[0], bundles[0]])
    report = solo.combine(bundles)
    assert len(f.table(report / 'pairs.csv')) == 30
    assert len(f.table(report / 'inventory.csv')) == 32
    bundles[0].write_bytes(b'damaged')
    with pytest.raises(ValueError, match='Checksum'):
        solo.combine(bundles)
