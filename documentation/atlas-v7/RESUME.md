# Resume the v7 traffic study from any computer

**December 16 recovery.** Use this page if you have no previous chat. The [research plan](CURRENT-PLAN.md) explains the question. The [independent worker](../../tools/v7_independent.py) replaces the shared release queue for this recovery. Its [tests](../../tests/test_v7_independent.py) cover rosters, transfers, interrupted work, flags and final combination.

## What to tell a new Codex session

Copy this paragraph and give the session your role. Keep all Drive access, IDs and data private.

> Help me resume the existing circulating v7 pilot in samfrausto/hivemind-traffic, branch research-v7-atlas-20261215. Start with documentation/atlas-v7/RESUME.md. My role is sam on Linux via Brev, or hudson on Windows as I specify. Check whether a worker is already running and look for an existing outputs/independent/worker.json before setup. Preserve the same study, map and assignment. Use tools/v7_independent.py only. Never run the old starter, init, advance or GUI sweep. Never change checks, policy, references or data to make a case pass. Check the cost and get my approval before provisioning paid compute. Qualify first. Start with two cases, report measured time and remaining work, then help me run my own queue, audit the raw data and transfer verified backups. Keep the other operator's queue separate. Stop on integrity errors. Keep genuine adverse outcomes for review.

## Who runs what

Each block has 16 cases with one population, one seed and the complete six-share comparison. Every role holds all controls for its own comparisons. The original three Windows archives count toward the 144 after review. The four unavailable lab cases belong to the first Windows block. The new queue treats that old lab worker as retired. Do not reconnect its output or restart the old queue. Save late evidence separately for reconciliation.

| Role | 1,400 cars | 500 cars | 250 cars | Existing | New | Total |
|---|---|---|---|---:|---:|---:|
| `sam` on Brev | Seed 3 | Seeds 2, 3 | Seeds 2, 3 | 0 | 80 | 80 |
| `hudson` on Windows | Seeds 1, 2 | Seed 1 | Seed 1 | 3 | 61 | 64 |

The [144-row manifest](pilot-manifest.csv), pinned simulator, driver settings and output definitions stay fixed. The previous stage column records the original design. Independent queues no longer wait for the other computer after seven runs. Each audits a complete block before moving on. Integrity problems stop the local queue. Traffic flags stay in the data and require a decision before sign-off. Keep the [54 open-merge settings](merge-grid.csv) separate.

## Before either person starts

1. Stop any earlier worker that is waiting for stage release. Leave the original shared study unchanged. Only one active copy per role. The lock works locally within a clone. It cannot see a second cloud machine with your role.
2. Get the private original study ID from `coordinator.txt`. Both people use the same ID. Check it against the project owner's record. Obtain `study.json`, `coordinator.txt`, `map.zip` and `stage-007.json` from the original folder. Keep `map.zip` zipped. The Windows role also needs the original `results` folder with the three intact PC 2 archives and the `events` folder. If old lab results appeared, reconcile them before using the snapshot.
3. A downloaded Google Drive folder ZIP with those files is supported. An actual directory containing those files also works. On macOS Safari may extract the outer archive. Rename the outer ZIP or the extracted folder to `v7-input.zip` or `v7-input`. Do not rename the inner files. A ZIP containing just the four startup files is enough for `sam`. Keep new outputs and export ZIPs outside the original folder.
4. Use a new **full** clone in a short path on a local disk. Freeze both clones at the same commit. Record the full output of `git rev-parse HEAD` and compare it before starting. If the branch has moved, use the first operator's recorded commit in place of HEAD. The scheduler binds the queues and exports to the same code and original study. The `v7_independent.py` file in this release has Git blob `72b912c69e30a1cb57efa657163ce5c4e506190d`. The pinned simulator checkout is created automatically. No need to install Isaac Sim. Do not upload the study, keys or results to GitHub.

The public [compatibility test](../../.github/workflows/independent.yml) uses a disposable Windows reference and a Linux replay. It does not have access to private data. Use the real map only for the local checks below.

## Sam on a MacBook

The Mac controls a remote Linux machine. It may disconnect once the queue is running inside tmux. The machine must stay running. SUMO uses CPU cores and memory. Paying for a larger GPU alone will not help. If you already have a suitable instance, use its existing name. If you need one, open the [Brev console](https://brev.nvidia.com/), check the organization and billing balance, then choose **Create Instance**. Pick a standard x86-64 Linux development environment. Compare cost, vCPUs, RAM and disk. As an initial sizing estimate, try 4–8 vCPUs, 16 GB RAM and at least 30 GB free disk. Check actual free space after qualification and the first block. Use the name `traffic-v7` in these examples or substitute your own. No public port or tunnel is needed.

### A. Mac Terminal

Use [Homebrew](https://brew.sh/) if available. Skip installation if `brev --version` already works. Authenticate in the browser.

```bash
brew install brevdev/homebrew-brev/brev
brev login
brev refresh
brev list
```

Make sure the correct instance is running. The following uses the [default container workspace](https://docs.nvidia.com/brev/latest/guides/development-tools/file-transfer-scp). If your instance uses a different persistent directory, use the same actual location everywhere. Transfer the download from the Mac. For a folder instead use `brev copy -r "$HOME/Downloads/v7-input" traffic-v7:/home/ubuntu/workspace/` and omit `.zip` in the setup path.

```bash
brev copy "$HOME/Downloads/v7-input.zip" traffic-v7:/home/ubuntu/workspace/
brev shell traffic-v7
```

### B. Inside the Brev shell

These commands now run on the remote machine. Confirm the input arrived and the workspace is persistent. Use the same shell for the following steps.

```bash
cd /home/ubuntu/workspace
ls -lh v7-input*
uname -m
nproc
free -h
df -h .
command -v git pgrep tmux
```

Expect `x86_64`. You need Git, `pgrep` from procps, and tmux. On an Ubuntu instance where you administer packages, install missing tools with `sudo apt-get update && sudo apt-get install -y git procps tmux python3-venv`. If logged in as root, omit sudo. A custom image may require different package management. Use the [Brev CLI instructions](https://docs.nvidia.com/brev/latest/cli/getting-started) if the connection fails.

```bash
git clone --branch research-v7-atlas-20261215 https://github.com/samfrausto/hivemind-traffic.git traffic
cd traffic
git checkout --detach HEAD
git rev-parse HEAD
git rev-parse HEAD:tools/v7_independent.py
```

If `python3.11` is already installed, use `python3.11 -m venv .venv-traffic`. Otherwise, create an isolated [uv](https://docs.astral.sh/uv/guides/install-python/) environment under outputs to get Python 3.11.

```bash
mkdir -p outputs
python3 -m venv outputs/bootstrap
outputs/bootstrap/bin/python -m pip install uv
outputs/bootstrap/bin/uv venv --python 3.11 --seed .venv-traffic
```

Activate the traffic environment and install the release dependencies. Stop on any failure.

```bash
source .venv-traffic/bin/activate
python --version
python -m pip install -r requirements-ci.txt
python -m pip check
python tools/v7_independent.py plan
read -rp 'Study ID from coordinator.txt: ' STUDY
python tools/v7_independent.py setup sam ../v7-input.zip --id "$STUDY"
python tools/v7_independent.py status
```

Expect `sam` with 0/80 visible on a fresh queue. If another number appears, check the role and whether this is a resume. Start a persistent terminal and qualify.

```bash
tmux new -s traffic
```

Inside tmux, use the following. Detach with **Ctrl+B**, release, then press **D**. Reconnect from the Mac with `brev shell traffic-v7` and then `tmux attach -t traffic`. Do not start a second queue when reconnecting.

```bash
cd /home/ubuntu/workspace/traffic
source .venv-traffic/bin/activate
python -u tools/v7_independent.py qualify --jobs 2 && python -u tools/v7_independent.py run --jobs 2 --limit 2
```

Qualification verifies the shared map and short Windows reference, the smoke and A/A checks, the official launcher preview, launcher self-test and a direct comparison. It may take much longer than installation. An exact probe failure blocks production. Keep the diagnostic outputs. A probe on a public test fixture does not replace this step. The two measured cases count toward the 80.

## Hudson on Windows

Use PowerShell in a short, writable parent directory. Keep the original folder and environment for reference. Use the original folder ZIP or a private local copy containing its three raw archives. Confirm Git and Python 3.11. If the launcher `py` is absent, use the verified Python 3.11 executable directly for venv creation.

```powershell
git clone --branch research-v7-atlas-20261215 https://github.com/samfrausto/hivemind-traffic.git traffic
Set-Location .\traffic
git checkout --detach HEAD
git rev-parse HEAD
git rev-parse HEAD:tools/v7_independent.py
py -3.11 -m venv .venv-traffic
$env:Path = "$PWD\.venv-traffic\Scripts;$env:Path"
python --version
python -m pip install -r requirements-ci.txt
python -m pip check
$source = Read-Host 'Full path to original study folder or downloaded ZIP'
$study = Read-Host 'Study ID from coordinator.txt'
python tools/v7_independent.py setup hudson $source --id $study
python tools/v7_independent.py status
```

Expect `hudson` with 3/64 imported and 61 remaining. Stop if any of the three are missing. The import restores them and checks raw records. The comparison audit follows when the block is complete.

```powershell
python -u tools/v7_independent.py qualify --jobs 2
if ($LASTEXITCODE -eq 0) { python -u tools/v7_independent.py run --jobs 2 --limit 2 }
```

Keep PowerShell running and the computer awake. For a new window, return to the same traffic checkout and set the Path line again. On Linux return to the same clone and activate the venv again.

## Both operators independently

Check `status` after the first two new cases. The fast way to estimate your next bill is to multiply elapsed hours for the two-case trial by your instance’s hourly rate. Allow separately for setup, audit time, disk and transfers. The first two cases are dense and may run longer than lighter traffic. A two-case trial covers only part of one seed. Use the received timestamps and elapsed seconds under `outputs/independent/events` to estimate cost. Check free disk, memory and throughput. Each slot starts a separate CPU process. Start with two jobs and use four only if that host benefits. A higher `--jobs` never changes ownership. Take a checkpoint after the trial and at convenient boundaries. A limit is the number of additional cases per invocation. For an unattended run use the final command without a limit.

```sh
python tools/v7_independent.py status
python tools/v7_independent.py export
python -u tools/v7_independent.py run --jobs 2
```

You can check status in another terminal. Other commands wait for the worker to exit or refuse a concurrent writer. No operator needs the other person's latest files to continue. A role is bound on setup. Never call setup twice for the same queue. If interrupted, relaunch `run` in the same clone. Valid raw results are skipped. Verified local transfers can be recovered. If a start marker has no result, confirm the original process is stopped, inspect the logs under the pinned worktree, preserve local failures and use `--retry "actual execution fault"` only after diagnosis. Keep genuine adverse results.

### Local audit and review

```sh
python tools/v7_independent.py audit
```

An incomplete audit checks present raw cases and scores only complete blocks. After your queue finishes, use the **full local report** under `outputs/independent/reports/ind-…`. Expect 80 inventory rows and 75 contrasts for sam, 64 rows and 60 contrasts for hudson. Inspect `inventory.csv`, `checks.csv`, `strict.log`, `collect.log`, `cells.csv`, `pairs.csv` and `review.json`. The historical offline auditor expects the old cumulative stages. Use the new audit command for an individual queue.

Check assignments, consistent inputs, actual placements, collision and teleport flags, fallback destinations and regular-driver outcomes. Hand-count one example against the raw leg ledger. Positive gain means more arrivals per requested vehicle-hour in minutes 20–40. A control at 0% uses the same unassigned vehicle slots. A regular-only figure at 100% is unavailable. Report any harm to regular drivers. These pilot comparisons concern the full v7 policy and cannot isolate radio communication alone.

Record the actual reviewer and findings. Replace REPORT_ID with the full local report ID. Sign-off records an operator decision with checksums. It does not authenticate a person cryptographically. An incident requires investigation. Only for a documented decision to keep flagged outcomes, add `--retain-flags` to review. It cannot override broken inputs, missing cases or collection errors.

```sh
python tools/v7_independent.py review REPORT_ID --reviewer "your name" --note "actual findings and incident disposition"
python tools/v7_independent.py export --report REPORT_ID
```

### Back up, stop billing and combine

An export without a report is a resumable checkpoint. An export with a reviewed report is a final role bundle. Both include the study inputs, raw archives, logs inside each case, available event records and reports. Preserve machine qualification and failed execution logs separately under the pinned simulator worktree. Do not publish them. Keep the full ZIP filename including its checksum. Each export uses a new name. Check free disk and avoid saving needless copies.

On the **Mac** copy the exact printed filename from the remote exports directory, then check the SHA-256 matches the 64 hex characters immediately before `.zip`. Replace FILE.zip in both lines. On Windows use `Get-FileHash -Algorithm SHA256`.

```bash
brev copy traffic-v7:/home/ubuntu/workspace/traffic/outputs/exports/FILE.zip "$HOME/Downloads/"
shasum -a 256 "$HOME/Downloads/FILE.zip"
```

Keep a second verified copy on private storage, outside the original study folder. You can move a checkpoint onto a different machine by running `python tools/v7_independent.py restore PATH_TO_CHECKPOINT.zip` in a fresh clone of the same revision and environment, then `status`. Requalify before more simulation. Only one active worker per role. You can audit and review a completed checkpoint on another compatible host without paying for idle cloud time.

**Stop the instance** from Brev once you have verified a backup and you no longer need it. Closing Terminal only disconnects the Mac. [Brev storage can still cost money while stopped](https://docs.nvidia.com/brev/concepts/gpu-instances). Do not delete the environment until another copy has been restored and checked. A stop interrupts running jobs.

Either operator can combine both reviewed ZIPs locally in the same revision. This step needs disk for both exports plus the raw audit. It does not queue more simulations.

```sh
python tools/v7_independent.py combine SAM_REVIEWED.zip HUDSON_REVIEWED.zip
```

Inspect `outputs/combined/reports`. Require 144 unique cases, 135 paired contrasts, both reviewer records, documented incident dispositions and restored backups. Confirm any remaining flags independently before interpreting the results. No scientific conclusion or open-merge measurement follows from a completed transfer alone.
