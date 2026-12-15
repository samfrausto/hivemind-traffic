"""Start the two-PC Windows pilot from a full research clone. Standard library only."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import string
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = '5d9992bc6bddd39d8811de59e173cc1aa47a67d1'
FOLDER = 'Hivemind-v7-pilot-20261215'


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def choose_study(path=None, drives=None):
    if not path:
        drives = drives if drives is not None else [Path(letter + ':/') for letter in string.ascii_uppercase]
        matches = [d / 'My Drive' / FOLDER for d in drives if (d / 'My Drive' / FOLDER).is_dir()]
        if len(matches) == 1:
            path = matches[0]
        else:
            print('Select the existing synced folder in File Explorer. Do not create a local lookalike.')
            path = input('Paste its full Windows path here and press Enter: ').strip().strip('"')
    folder = Path(path).resolve()
    check(folder.is_dir() and folder.name == FOLDER, f'Expected the existing synced {FOLDER} folder')
    print('Using shared folder', folder, flush=True)
    return folder


def research():
    root = ROOT / 'outputs' / 'pilot'

    def git(cwd, *args):
        return subprocess.check_output(['git', *args], cwd=cwd, text=True).strip()

    if not root.exists():
        root.parent.mkdir(exist_ok=True)
        git(ROOT, 'worktree', 'add', '--detach', str(root), RESEARCH)
    check(Path(git(root, 'rev-parse', '--show-toplevel')).resolve() == root.resolve()
          and git(root, 'rev-parse', 'HEAD') == RESEARCH and not git(root, 'status', '--porcelain'),
          f'Expected clean pinned research checkout at {root}. No files replaced.')
    return root


def load_module(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def join(fleet, folder, pc, expected=None):
    if not any(folder.iterdir()):
        check(pc == 1, 'PC 2 must wait for PC 1 to initialize and sync the study.')
        print('Initializing one two-PC study. Building the reference map.', flush=True)
        fleet.init(folder, 2)
    required = ['study.json', 'stage-007.json', 'coordinator.txt', 'map.zip']
    check(all((folder / file).is_file() for file in required),
          'Study is incomplete or still syncing. Inspect the folder. No second initialization attempted.')
    config, stages, owners = fleet.state(folder)
    study = config['id']
    check(study == (folder / 'coordinator.txt').read_text().strip(), 'Study ID mismatch')
    if pc == 2:
        if not expected:
            expected = input('Study ID supplied by PC 1: ').strip()
        check(study == expected, 'Study ID does not match PC 1. Stop and check the folder.')
    check(stages[0]['pcs'] == 2 and list(stages[0]['owners'].values()).count(1) == 4
          and list(stages[0]['owners'].values()).count(2) == 3, 'Expected a 4/3 first batch')
    check(pc <= stages[-1]['pcs'], 'No assignment on this roster')
    check(fleet.digest(folder / 'map.zip') == config['map_sha'], 'Map transfer incomplete or corrupt')
    fleet.inventory(folder, stages, owners)
    print('Study ID for Hudson:', study, flush=True)
    print('PC', pc, 'assignments for stage', stages[-1]['stage'], flush=True)
    for label, owner in stages[-1]['owners'].items():
        if owner == pc:
            print(' ', label, flush=True)
    return config


def preview(sim):
    # The GUI's own planning function, without submitting jobs through the GUI.
    launcher = load_module('pilot_launcher', sim / 'tools/sweep_launcher/launcher.py')
    plan = launcher.plan(dict(name='pilot-preview', cars=[1400], shares=[50, 100],
                              seeds=1, minutes=40, warmup=1200, jobs=2, drivers='baseline-v4',
                              hivemind=True, v7=True, follow=False, reroute=False))
    check(plan['ok'] and plan['arms'] == ['human', 'av-off', 'av-v7'] and plan['runs']['total'] == 5,
          f'Unexpected GUI preview {plan}')
    return json.loads(json.dumps(plan))


def parity(fleet, sim):
    plan = preview(sim)
    print('Launcher preview verified. Five GUI cases plus two navigation controls.', flush=True)
    saved = sim / 'outputs' / 'launcher-parity.json'
    if saved.exists():
        check(fleet.read(saved).get('plan') == plan, 'Launcher preview changed. Review the saved plan.')
        return
    # Compare an actual launcher self-test case with the official one-cell interface.
    case = (600, 1, 80, 'av-off')
    original = sim / fleet.SWEEP / 'launcher-selftest' / fleet.key(case)
    dest = sim / fleet.SWEEP / ('parity-' + fleet.uid()) / fleet.key(case)
    print('Checking the launcher result against one direct five-minute test.', flush=True)
    fleet.run(sim, dest, case, 5, 120)
    check(fleet.read(original / 'burden.json')['inputs_sha'] == fleet.read(dest / 'burden.json')['inputs_sha'],
          'Launcher and direct test inputs differ')
    for file in ('trips.csv', 'car_ledger.csv', 'leg_ledger.csv'):
        check(fleet.table(original / file) == fleet.table(dest / file), f'Launcher parity failed for {file}')
    fleet.publish(saved, dict(plan=plan, direct=str(dest), launcher=str(original)))


def start(pc, folder):
    root = research()
    print('Pinned research checkout', root, flush=True)
    # Each invocation uses the checkout's traffic venv, including the official setup checks.
    subprocess.run([str(root / 'fleet.cmd'), 'setup'], cwd=root, check=True)
    bindir = root / '.venv-traffic/Scripts'
    env = dict(os.environ, PATH=str(bindir) + os.pathsep + os.environ['PATH'])
    subprocess.run([str(bindir / 'python.exe'), '-I', '-u', str(Path(__file__).resolve()), str(pc),
                    '--study', str(folder), '--prepared'], cwd=root, env=env, check=True)


def run_worker(pc, folder):
    root = research()
    check(Path(sys.prefix).resolve() == (root / '.venv-traffic').resolve() and Path.cwd() == root,
          'Use the traffic environment in the pinned research checkout.')
    fleet = load_module('pinned_fleet', root / 'tools/v7_fleet.py')
    config = join(fleet, folder, pc)
    fleet.status(folder)
    sim = fleet.prepare(folder, config, 2)
    parity(fleet, sim)
    print('Checks passed. Starting the assigned worker. Keep this window open.', flush=True)
    fleet.follow(folder, pc, 2, '')


def main():
    check(os.name == 'nt' and sys.version_info[:2] == (3, 11), 'Use Windows and py -3.11')
    import msvcrt
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pc', type=int, choices=(1, 2), help='1 initializes, 2 joins the same study')
    p.add_argument('--study', type=Path, help='local path of the synced study folder')
    p.add_argument('--prepared', action='store_true', help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.prepared:
        return run_worker(a.pc, choose_study(a.study))
    # A per-user lock across clones prevents accidental double starts on this Windows account.
    with (Path(tempfile.gettempdir()) / 'hivemind-v7-pilot.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError('A local starter may already be running. Check the other window.') from exc
        start(a.pc, choose_study(a.study))


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'Stopped. {error}')
