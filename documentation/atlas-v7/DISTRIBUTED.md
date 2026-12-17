# Run the 144-case v7 pilot on multiple PCs

**For the December 16 recovery, follow [the new instructions](RESUME.md). Do not launch this queue alongside the independent workers.**

Start with Sam's PC as **1** and Hudson's as **2**. Choose one coordinator with continuing access to the shared folder. Hudson can coordinate even when Sam leaves the lab. Number additional PCs 3, 4 and 5. Keep each local checkout on its own disk. Exchange completed archives through a trusted private shared folder.

The [research question and methods](CURRENT-PLAN.md) stay fixed. Each row of the [manifest](pilot-manifest.csv) runs once. The pilot covers 18 circulating traffic settings, three traffic seeds and both no-link controls. The [54 open-merge settings](merge-grid.csv) remain a separate experiment. No amount of parallelism gives the released simulator independent mainline inflow and ramp entry controls.

## Quick start for two Windows PCs

Use Git, Python 3.11 with the Python launcher, and Google Drive for desktop. On PC 2, add a shortcut to the shared folder in My Drive. Make the folder available offline on both PCs. Its name is `Hivemind-v7-pilot-20261215`. Confirm both PCs are looking at the same Drive folder. Never create a second folder with that name. Keep the local clone outside Drive. Use a short writable directory.

**Choose this startup route or the manual instructions below.** Use one worker per machine. From PowerShell, clone once into a fresh folder, then use the [two-PC starter](../../tools/start_v7_pc.py). Stop if cloning fails.

```powershell
git clone --branch research-v7-atlas-20261215 https://github.com/samfrausto/hivemind-traffic.git v7start
```

PC 1 initializes the existing empty folder. Keep the window open and give PC 2 the study ID it prints. Do not start a second worker.

```powershell
py -3.11 .\v7start\tools\start_v7_pc.py 1
```

PC 2 joins after the ID and initial files have arrived. Enter the ID from PC 1 when prompted.

```powershell
py -3.11 .\v7start\tools\start_v7_pc.py 2
```

The starter looks for a single matching folder under a mounted My Drive and otherwise asks for a local path. An explicit `--study "full path"` also works. It prepares the pinned research revision `5d9992bc6bddd39d8811de59e173cc1aa47a67d1` under `outputs/pilot`, sets up the traffic environment there and uses that revision's unmodified worker. A Windows lock prevents a second starter in the same user session. On PC 2 the starter refuses an empty study or the wrong ID. The earlier manual PC 2 instructions remain compatible. Use only one route per machine.

Both starters run the machine checks. They save the GUI's own five-case preview, then compare a direct cell's inputs and three ledgers against the launcher's real automated self-test. This performs the launcher checks without opening another GUI sweep. The extra tests do not count toward the study. The two workers each use two concurrent cases and wait at every review boundary. The starter never advances or retries failed research cases automatically.

**For monitoring and review**, open a second PowerShell window, change to `v7start\outputs\pilot`, set `$study` to the printed synced folder path and follow [section 4](#4-coordinator-and-independent-reviewer). On an error retain the full logs. To resume, rerun the starter command for your PC after the old worker is stopped and the folder has synced. For an interrupted attempt needing a documented retry, use the manual instructions from that same pinned pilot directory.

## 1. On each PC

Use Windows, Git and Python 3.11 with the Python launcher. Use a short writable path and a full clone. The simulator commit must be present in Git history. A downloaded source ZIP is insufficient. Start PowerShell in a writable local folder. Keep the clone outside any synced directory.

```powershell
git clone --branch research-v7-atlas-20261215 https://github.com/samfrausto/hivemind-traffic.git v7
Set-Location .\v7
git rev-parse HEAD
.\fleet.cmd setup
.\fleet.cmd estimate --pcs 2 --jobs 2
.\fleet.cmd preview --pcs 2
```

Preview writes two separate CSVs into a new local outputs folder. One shows all 144 assignments if the roster stays fixed. The other distributes all 54 proposed merge settings including controls per future seed for planning only. The worker cannot execute the blocked merge grid.

Use the same research revision everywhere. Keep it frozen during this campaign. [fleet.cmd](../../fleet.cmd) installs the pinned CPU traffic environment in `.venv-traffic`. It leaves Isaac Sim alone. The [scheduler](../../tools/v7_fleet.py) builds a second, detached, clean local Git worktree at `49bac2b259b7ab024aa1ce4d98c9f8b0363e921c` inside the clone's ignored outputs. Each case calls the release's own `experiments/sumo_sweep.py cell` in a separate process.

Choose a **new** folder on an existing shared drive. All PCs need read and write access. In every PowerShell window set `$study` to the same folder, using the drive letter or UNC path on that machine. The example path below is a placeholder. Never put data in a public GitHub repo. For a cloud sync provider, pin the study folder for offline use and wait for transfers to finish. A direct network share is preferable.

```powershell
$study = 'Z:\traffic\pilot01'
```

## 2. Coordinator only, once

```powershell
.\fleet.cmd init $study --pcs 2
.\fleet.cmd status $study
```

Initialization runs a short v7 reference case and publishes a checksummed map, study identity and first assignments. All computers use those exact network bytes. The coordinator also participates as a worker. The shared folder holds data only. Workers use their local code and reject a different manifest or scheduler.

Review [Hudson's launcher](../../sweep-launcher.cmd) once from the research checkout. Use More options, Compare ON vs OFF and Eased let-off v7. Clear the other comparisons. With 1,400 cars, one seed, 50% and 100%, 40 minutes, 1,200 seconds warm-up and baseline-v4, expect five preview cases including the human baseline. Save a screenshot for the auditor and close the preview. **Do not press Start.** The scheduler includes these five plus two `av-tight-app` controls. The Atlas preset selects v3. See the [flag rationale](CURRENT-PLAN.md#using-hudsons-launcher).

## 3. Run the workers in parallel

On every PC, after the initial files arrive, run the machine checks once. Run them concurrently across computers.

```powershell
.\fleet.cmd prepare $study --jobs 2
```

Each PC imports the map when needed, reproduces the short probe and compares vehicle and leg ledgers, environment, network and inputs. It then runs Hudson's release smoke check including the A/A comparison and the sweep launcher self-test. The self-test uses three processes briefly. These checks can take substantial time. They stay outside the study. Stop on any failure. Verify the logs under the printed simulator path. Complete the independent launcher parity check in the [plan](CURRENT-PLAN.md#independent-audit-at-every-batch) before recording scientific data.

Use one worker terminal per PC. Keep a second terminal for the coordinator. In each terminal use the local checkout as the current directory and define `$study`. Use **only the command for that PC**.

```powershell
# Sam
.\fleet.cmd work $study --pc 1 --jobs 2 --follow
```

```powershell
# Hudson
.\fleet.cmd work $study --pc 2 --jobs 2 --follow
```

The first batch has four cases on PC 1 and three on PC 2. Each starts two independent SUMO processes. Increase `--jobs` to four on an individual PC only if its measured throughput and memory support it. The reference check runs first even if you skip the separate prepare command. `--follow` waits for a reviewed release after the current assignments finish. Omit it to exit after one batch. Stop a waiting worker with Ctrl+C.

## 4. Coordinator and independent reviewer

Check progress in the shared folder. When all workers finish and results have synced, merge once.

```powershell
.\fleet.cmd status $study
.\fleet.cmd merge $study
```

Status counts visible archives and lists pending, started or interrupted cases. Merge verifies the complete inventory, hashes and study identity. It restores the raw case trees locally in a fresh audit folder, rechecks the policy, assignment, simulation window and common destinations by slot, and runs Hudson's `check --strict` and `collect`. Every report has a unique ID. A failed integrity check blocks release. Keep the console output and logs.

Open the new folder under `reports`. The auditor should check these files and the original archives.

| Evidence | Check |
|---|---|
| `checks.csv`, `cells.csv` | Load both into the [offline auditor](auditor.html). Select the cumulative target. Check all fields, flags and expected counts. |
| `inventory.csv` | Review realized counts, destination fallbacks, short-notice events, hashes and runtimes. |
| `pairs.csv` | Positive means more arrivals per requested vehicle-hour with v7. Check the raw counts and a hand-counted example. The same unassigned slots define regular drivers in each comparison. Their rate is unavailable at 100%. |
| `strict.log`, `collect.log`, `review.json` | Resolve incidents before expanding. A flag remains visible even after review. |
| `results`, `events` and local attempt folders | Retain compressed raw files, receipts, logs, assignments, errors and any retry explanation. |

Back up the complete study and failed attempts to independent private storage. Verify checksums there and restore a comparison. Record the reviewer, backup location and decision. After review use the report ID printed by merge. The example prompts for the real values.

```powershell
$report = Read-Host 'Report ID from merge'
$review = Read-Host 'Reviewer, findings, backup verification and release decision'
.\fleet.cmd advance $study --pcs 2 --report $report --review $review
```

Advance rechecks the reviewed files and all raw archive hashes. It releases one batch only. If a real traffic event or placement issue triggers a hold, investigate and retain it. Only after independent incident review authorizes continuing with unchanged settings, append `--retain-flags` and document the disposition in the review. This cannot bypass a missing case, wrong input, changed archive, failed collection or broken ledger. Never rerun a bad traffic outcome to replace it with a favorable one. Keep affected comparisons flagged.

Repeat through cumulative totals **7 → 21 → 48 → 80 → 144**. After 144, merge, verify, back up and record the final review. No further advance is needed. These are development seeds. Report the results as pilot evidence and size a separate confirmation study using fresh seeds.

## Adding computers or recovering from a failure

- **More PCs** can prepare in parallel at any time. At the next advance use `--pcs 4` or `--pcs 5`. Start each new worker with its unique number. Waiting workers see the new stage automatically. The scheduler assigns the expensive loads first, balancing estimated minutes across similar PCs.
- **Losing a PC** at a boundary is straightforward. Stop its worker and use a smaller contiguous roster at the next advance. If only Hudson remains, use `--pcs 1` and restart him as PC 1. Only one person should coordinate releases, even after a handoff.
- **Interrupted during a stage** means the current owner retains the assignment. Stop the old process, verify that the shared folder is fully synced and inspect the local logs. Once the original worker is offline, a qualified replacement can take the same number. Rerun the work command. Completed verified cases are skipped. For an unfinished previous attempt, add `--retry "reason for retry"` after confirming an execution fault. Log the actual cause. Never run the same PC number concurrently. Independent sync clients cannot safely arbitrate simultaneous owners.
- **Lost connection** can leave a complete ZIP on the originating PC. Rerun the same worker after sync. It restores a verified local ZIP before considering a new attempt. For an incomplete ZIP, check `outputs/sumo-sweep` in the detached simulator worktree for the attempt ID from `events`. Preserve local raw files until fully backed up. Files ending in `.part` do not count as results. Review conflicts or unexpected archives without deleting evidence. Resolve sync issues before merging.
- **Disk use** grows with raw ledgers. Check free space after seven cases. Allow room for the original attempts, compressed transfers and cumulative restored audits. Use the continuing computer for merges if the lab PC will be returned. Never sync the entire Git clone or a running SUMO output directory.

## Time budget

The scheduler models 16, 31 and 85 minutes per case at 250, 500 and 1,400 cars respectively. Only the dense duration has a historical basis. It includes the wait for the last case at each batch boundary. Setup, machine checks, manual reviews, backups, transfer, failures and contention are additional. See the [timing assumptions](CURRENT-PLAN.md#time-and-compute-budget).

| PCs | Concurrent cases per PC | First 48 | Full 144 |
|---:|---:|---:|---:|
| 2 | 2 | 9.4 h | 27.1 h |
| 2 | 4 | 5.0 h | 13.8 h |
| 4 | 2 | 5.0 h | 13.8 h |
| 4 | 4 | 3.4 h | 7.8 h |
| 5 | 4 | 3.4 h | 7.5 h |

Use `.\fleet.cmd estimate --pcs 4 --jobs 4` to compare rosters. Reprice with actual timings before committing more machines. Use `.\.venv-traffic\Scripts\python.exe -m pytest -q tests/test_v7_fleet.py` to run the [scheduler tests](../../tests/test_v7_fleet.py). The short two-worktree exercise uses a test revision, abbreviated windows and two local worker identities. It cannot validate your actual network, hardware or research outcomes.
