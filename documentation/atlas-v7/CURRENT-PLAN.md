# Hudson v7 traffic study and audit plan

**Current research protocol · December 16, 2026 · Independent pilot recovery**

**Current execution amendment** · Use the [independent recovery procedure](RESUME.md) for the existing two-worker pilot. The previous shared stage releases are suspended for this recovery. Preserve the original manifest, controller, 40-minute runs, cohort and scoring definitions. Keep complete population/seed comparisons on the same worker. Each operator may collect all assigned blocks independently. A hard integrity error stops that queue. Traffic incidents stay flagged for documented review. Both local reviews and a combined raw audit precede interpretation. The original staging instructions below are historical for this study.

[Timing budget](#time-and-compute-budget) · [Launch recipe](#windows-launch-recipe) · [Offline auditor](auditor.html) · [Pilot manifest](pilot-manifest.csv) · [Merge grid](merge-grid.csv) · [Previous evidence](README.md)

**When does Hudson’s v7 policy help the whole freeway, and what happens to people driving regular cars?** Compare the same traffic with and without v7. Give only the selected cars the cooperative policy. Track the remaining drivers separately so a fleet average cannot hide longer queues or more missed exits for them.

**First batch** · Run seven matched simulations at 1,400 cars after the machine checks. Verify the driver assignments, destination counts and runtime before spending compute on the rest. This is a proposed protocol for the I-10 and I-110 model. All new grid cells start unrun.

This supersedes the 0% and 80% development sweep for future data collection. Keep the prior records and the historical [pilot runner](atlas_sweep.py) for reproduction. The pre-existing 650 learned-driver simulations and the 80% scripted tests do not fill this grid.

## Two experiments with different traffic inputs

| Study | Vary independently | What a result means |
|---|---|---|
| Circulating freeway | 250, 500 and 1,400 cars × 0%, 10%, 25%, 50%, 75% and 100% assigned share | 18 settings. Does the fleet reach more destinations with a fixed number of cars on the road? |
| I-110 merge atlas | 3 requested inflows × 3 ramp fractions × the same 6 shares | 54 settings. How many seconds does v7 save per requested trip, including cars waiting to enter? |

Keep these datasets separate. In the [released simulator](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/experiments/sumo_sweep.py#L9-L24), cars keep receiving new destinations. A population of 1,400 circulating cars says nothing by itself about whether 1,400 vehicles request entry per hour. Add 2,000 cars as a separate stress test after the core works.

Use the original November 4 atlas design with one explicit amendment. Here, share means the fraction of **all requested vehicles assigned to scripted v7**, including waiting vehicles in the merge study. The original atlas assigned a learned policy. Leave unrun ML cells empty and label the amended series separately. Radio delivery, actual time spent linked and policy assignment are different quantities.

## Which drivers change

Draw one ordered list of vehicle slots for each traffic seed and population. At share p, take the first floor(p × N + 0.5) slots with p expressed as a fraction. At 1,400 cars and 25%, exactly 350 slots get the selected policy. The other 1,050 retain the same `baseline-v4` regular-driver settings. Increasing the share keeps the previously selected slots.

| Run | Policy for selected cars | Comparison with v7 |
|---|---|---|
| `none` at 0% | All cars follow the regular driver model | Whole effect of deploying v7 instead of all-regular traffic |
| `av-off` | Plain automated cars without cooperation | Benefit beyond automation at the same share |
| `av-tight-app` | Short following gaps plus navigation without the hive link | Benefit beyond a strong alternative that needs no hive link |
| `av-v7` | Hudson’s complete cooperative policy | Treatment at each positive share |

Preserve [the v7 layer order](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/experiments/sumo_sweep.py#L106-L162) exactly. `UniformAV` sets the automated driver, `TightFollow` allows a 0.4 s target behind a linked leader, `RerouteSolo` uses shared road speeds, `ChainFormEase` forms lines, `LinkBrakeEase` coordinates braking and eases its release, and `MergeRoom` makes space for blocked drivers. Leave the junction hold on for all runs. Do not tune these settings by share.

Interpret comparisons as policy effects. The [navigation control](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/traffic/sumo_reroute.py#L239-L247) uses a different traffic feed and allows short gaps behind any vehicle. V7 also uses simulator observations, including [leader speeds](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/traffic/sumo_link.py#L63-L88). A result against these controls cannot isolate the physical radio channel. A follow-up on messages alone would hold automation and the rest of the driving logic fixed and vary information availability in a separately validated version.

### Why keep both controls

In the [three previous four-way runs](https://github.com/samfrausto/hivemind-traffic/actions/runs/49639544130) at 1,400 cars and 80% assignment, v7 completed more route legs than plain AVs in every pair. It beat the navigation control in only one pair. The [5 m adjustment to destination selection](https://github.com/samfrausto/hivemind-traffic/blob/research-v7-atlas-20261215/documentation/atlas-v7/buffered_goals.py) changes the routes drawn. Keep those diagnostics outside the new grid.

| Route legs ending in minutes 20–40 | Seed 1 | Seed 2 | Seed 3 |
|---|---:|---:|---:|
| Plain AVs | 3,184 | 3,188 | 3,322 |
| Short gaps with navigation | 4,827 | 5,035 | 4,408 |
| Full v7 | 4,621 | 4,716 | 4,789 |

## Run the smallest informative batches first

Use one all-regular baseline per population and seed. Each positive share adds the three policies above. The first batches use development seeds 1–3 and the standard destination rule. Keep each completed comparison together. Counts below exclude machine checks, timing tests and retries. The [pilot manifest](pilot-manifest.csv) gives the exact cases. For a cumulative target, include every row with `first_stage` at or below that target. The optional 2,000-car stress test uses a separate tag and is outside this manifest.

| Stage | Add to the previous stage | New runs | Total |
|---|---|---:|---:|
| First check | 1,400 cars, seed 1, shares 0%, 50%, 100% | 7 | 7 |
| Check load sensitivity | Repeat those shares at 250 and 500 cars | 14 | 21 |
| Fill the first grid | Add 10%, 25%, 75% at all three populations, seed 1 | 27 | 48 |
| Check variability | Add seeds 2 and 3 at 1,400 cars, all shares | 32 | 80 |
| Full pilot target | Add seeds 2 and 3 at 250 and 500 for precision planning | 64 | 144 |

**If machine access is short**, protect the first seven and their backups. Aim for the first 48 before adding repeats. Use parallel effort to build the merge experiment. Resume on the other computers until all 144 cases have been reviewed. One complete grid with a single seed is descriptive. With four parallel jobs the first seven dense runs have an illustrative budget of about three hours after setup. Recalculate on the target machine.

### Run inventory and checks

Download [auditor.html](auditor.html) using **Download raw file** on GitHub, then open the saved file in a browser. It works offline. Select the planned stage and compare the cumulative `checks.csv` and `cells.csv` for that one study tag. The inventory counts each population, seed, share and policy separately. A complete inventory still requires the raw-file checks below. This screen operates on the selected CSVs and does not launch jobs or monitor a computer.

The CSV check expects the ten-character commit prefix `49bac2b259` for the simulator. It reports missing, duplicate and unexpected cases, dirty code, mismatched input hashes, missing or unexpected policy layers, event flags, incorrect counts and changes to regular drivers. A flagged placement warrants review even when every arm has the same shortfall. Do not rewrite exported hashes or discard flagged records.

To reproduce the synthetic checks, run `node documentation/atlas-v7/check-auditor.cjs` from this research checkout. [The test](check-auditor.cjs) checks the manifests, timing, valid inventories and deliberately corrupted cases. A new study still needs verification on real simulator exports.

## Using Hudson’s launcher

**Keep two versions distinct.** Keep this research branch for the plan and auditor. Launch all measured cases from a separate clean, detached checkout at the release below. This branch contains newer research documents, so its commit ID would fail the pinned simulator check even if its policy files match.

Start with a clean checkout of [Hudson’s v7 snapshot](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/documentation/handoff.md) at `49bac2b259b7ab024aa1ce4d98c9f8b0363e921c`. Use Python 3.11 in `.venv-traffic` with `requirements-ci.txt` and SUMO 1.27.1. Keep the original 0.1 s step, 2–8 km goals, 1,000 m plus 500 m per lane notice, one goal for the burden score and a 40-minute horizon. Score fleet behavior after 1,200 seconds.

Use [sweep-launcher.cmd](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/sweep-launcher.cmd) to check the first configuration. The [Atlas preset](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/tools/sweep_launcher/index.html#L193-L209) selects v3. In More options, enable Compare hivemind ON vs OFF and Eased let-off (v7). Clear the separate close-following and rerouting boxes, earlier versions and side tests. These boxes add comparison runs. The v7 policy keeps its own following and routing. Verify the [preview](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/tests/test_sweep_launcher.py#L113-L121) lists `human`, `av-off`, `av-v7`.

Use the same fresh name as `$tag` below and the same worker count. Keep the preview with the batch record. Choose 1,400 cars, 50% and 100%, one seed, 40 minutes, 1,200 seconds warm-up and `baseline-v4`. The launcher adds 0% and should show **five runs**. The terminal adds two `av-tight-app` runs and supports 250 and 500 cars. Use the same official runner and a single fresh tag. Do not start the same job in both places.

### Windows launch recipe

These commands are proposed for PowerShell. Run them from the clean repository root. Start with two workers for the benchmark. Set `$jobs` to four before preparing `$common` only if the machine can sustain four processes. For the four-worker timing table, preview the launcher configuration and run all seven together from the terminal. On a new machine run the smoke check and launcher self-test once. Stop to review any failures before proceeding. Keep tests outside the study tag.

```powershell
$py = '.\.venv-traffic\Scripts\python.exe'
$sw = 'experiments/sumo_sweep.py'
$env:PYTHONHASHSEED = '0'
$env:HIVEMIND_JUNCTION_HOLD = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
if ((git rev-parse HEAD) -ne '49bac2b259b7ab024aa1ce4d98c9f8b0363e921c') { throw 'Wrong simulator commit' }
if (git status --porcelain) { throw 'Use a clean simulator checkout' }
$jobs = 2
$tag = 'v7-loop-dev01'
& $py $sw smoke --jobs 1 --tag v7-machine01
if ($LASTEXITCODE -ne 0) { throw 'Inspect smoke logs before continuing' }
& $py tools/sweep_launcher/selftest.py
if ($LASTEXITCODE -ne 0) { throw 'Inspect the launcher self-test' }
```

Time a short run on the target host. `plan` estimates costs only. Save the preview, command, version and machine details outside the checkout. Keep a unique study tag if this example name already exists.

```powershell
& $py $sw bench --arm av-v7 --totals 1400 500 250 --minutes 6 --measure-from 60 --jobs $jobs --tag v7-bench01
if ($LASTEXITCODE -ne 0) { throw 'Check the benchmark logs' }
# Choose the validated worker count here before building the common options.
$common = @('--drivers','baseline-v4','--minutes','40','--measure-from','1200','--legs','1','--jobs',$jobs,'--tag',$tag)
& $py $sw plan --totals 1400 --shares 0 50 100 --seeds 1 --arms av-off av-tight-app av-v7 --cost-from v7-bench01 @common
```

If using the launcher, start it from this shell with `.\sweep-launcher.cmd` so it inherits the environment. Wait for its five runs, check their exact settings, then run only the missing no-link pair. Alternatively use the seven-run command below after previewing the GUI. Choose one route.

```powershell
# After the five GUI runs under the same tag
& $py $sw run --totals 1400 --shares 50 100 --seeds 1 --arms av-tight-app @common
```

```powershell
# All seven in the terminal if the GUI was preview only
& $py $sw run --totals 1400 --shares 0 50 100 --seeds 1 --arms av-off av-tight-app av-v7 @common
```

After every batch collect and check. Keep the exit code and all warnings. Run the next command only after the auditor releases the previous batch.

```powershell
& $py $sw collect --tag $tag
if ($LASTEXITCODE -ne 0) { throw 'Collection incomplete' }
& $py $sw check --tag $tag --strict
if ($LASTEXITCODE -ne 0) { throw 'Hold the next batch for review' }
```

To reach 21 runs, add 250 and 500 with the original shares. To reach 48, add the other three shares. For 80, expand the 1,400-car grid to three seeds. The runner skips existing `run.json` files, so verify every previously completed folder before resuming. Run each stage separately. Repeat `collect`, `check --strict`, the CSV check and the raw audit before continuing.

```powershell
$arms = @('--arms','av-off','av-tight-app','av-v7')

# Reach 21
& $py $sw run --totals 500 250 --shares 0 50 100 --seeds 1 @arms @common
```

```powershell
# Reach 48
& $py $sw run --totals 1400 500 250 --shares 10 25 75 --seeds 1 @arms @common
```

```powershell
# Reach 80
& $py $sw run --totals 1400 --shares 0 10 25 50 75 100 --seeds 3 @arms @common
```

```powershell
# Expansion to 144
& $py $sw run --totals 500 250 --shares 0 10 25 50 75 100 --seeds 3 @arms @common
```

## Time and compute budget

Use [SUMO without rendering](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/documentation/handoff.md#L15-L48) for the calculation. Keep Isaac Sim for a selected paired 3D replay after the evidence passes review. Rendering every car adds work and changing the motion engine would break comparability. Forty minutes is simulated time. Runtime depends on traffic, CPU and worker count.

**Budget about 10–12 hours of compute for the 48-run grid and 27–33 hours for all 144 pilot runs on one four-process host.** These figures include a scheduling allowance of up to 20% above the model. Add time for installation, machine checks, review, archiving and any incident investigation. A fresh machine may need a few additional hours, especially with the first smoke check serialized. No local benchmark has been recorded for this campaign.

| Cumulative pilot runs | Two processes, hours | Four processes, hours | First decision supported |
|---:|---:|---:|---|
| 7 | 5.7 | 2.8 | Do both endpoints and regular-driver checks work? |
| 21 | 8.5 | 4.4 | Is the density contrast visible? |
| 48 | 18.5 | 9.5 | What does each share look like on the first seed? |
| 80 | 41.2 | 20.8 | How variable are the dense results? |
| 144 | 53.7 | 27.1 | How many fresh seeds might be needed? |

**Timing evidence.** Each of the [three Windows jobs](https://github.com/samfrausto/hivemind-traffic/actions/runs/49639544130) ran four different 1,400-car simulations at once. Job elapsed times were 80.7, 86.4 and 89.3 minutes including setup. The [12 timing records](timing.csv) repeat the job duration for each member of a quartet. Count that duration once per job. The loop timing is 24,000 steps × milliseconds per step. The adjusted routes and 80% share make these reference timings only.

**Model.** Round the dense duration to 85 minutes for one worker. Assume roughly linear scaling for the two lighter loads, allowing about one minute for fixed costs, giving 16 minutes at 250 cars and 31 at 500. Neither lighter duration has been measured. Within each increment, put the largest load first and start each case on the next available worker. Wait for the entire increment before starting another. The table holds per-case durations fixed across worker counts. The [offline calculator](auditor.html) accepts measured replacements.

The seven-run terminal command needs two waves with four workers. Running the five GUI cases first and the two controls afterward takes three waves, about 4.25 hours in total at the same rate. Use the terminal queue after previewing the launcher to save one wave. Queue restarts, contention and a different CPU can move actual times outside these estimates.

**Open-merge budget.** The original 54 settings need a validated inflow implementation. With all controls and one ranking they require 144 simulations **per fresh seed**. If the new environment eventually averaged 40 minutes of wall time per simulation across four concurrent processes, that would be 24 hours per seed, or 10 days for ten seeds. At 85 minutes per simulation the arithmetic is 51 hours per seed, or about 21 days for ten. This is a scale illustration excluding development, pilot, validation and retries. The new environment’s timing and the final number of independent seeds are unknown.

Try two workers and then four if memory allows. Compare completed, checked runs per hour, reserve two CPU cores when available and keep one simulator process per case. Benchmark on a built map. Log wall time, queue delays, peak memory, failures and archive size. Time the full first batch before forecasting. Reprice remaining work by load using actual minutes per run at the chosen concurrency. Stop adding workers when throughput falls or memory pressure rises.

Run the slowest cases early and fill spare capacity with lighter cases. Give each worker exclusive output paths. Run collection once all writers in a batch have closed. Keep the 20-minute warm-up and 20-minute scoring window for comparability. A six-minute timing sample is never a scientific result. If time is limited, reduce the number of planned contrasts or postpone stress tests before shortening the window.

## What counts as an improvement

### Circulating freeway

**Primary outcome** · Count every destination reached in the last 20 minutes. In `leg_ledger.csv`, require `status=arrived` and `1200 < end_t ≤ 2400`, including legs underway at minute 20. Divide by N/3 for arrivals per requested vehicle-hour. A car that reaches no destination still contributes to the denominator. Also report raw counts. These are route legs in a circulating fleet, so check the mix of distances and common destinations before interpreting a difference.

Report time standing, mean fleet speed, bottleneck flow and queue exposure beside the arrival rate. More kilometres alone may reflect detours. For regular drivers, compare the same unassigned slots against their own all-regular outcomes. Show arrival rate, standing time, missed exits and the worst-off tail. Report whole-run missed splits per 100 regular legs started, including unfinished legs. Use a timestamped observer for any window-specific rate. At 100% mark regular-only metrics unavailable. At 0% mark v7-only metrics unavailable.

Keep the [first-goal time score](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/traffic/window_burden.py#L10-L26) separate. It includes time from startup even with a 1,200-second warm-up. At high loads, jointly finished legs omit slow drivers. Avoid using their average as the headline. Use existing fuel and braking fields for context. Skip separate braking experiments and preserve the v7 braking logic.

### How to decide

Pair within the same population, seed and share. Compare v7 with the shared all-regular baseline, then with both controls at the same share. Keep the direction positive for improvement. Use the seed as the independent unit and give each seed equal weight. Display all paired differences and sample counts. Keep repeated legs, vehicles and time steps inside their original seed.

Use development results to estimate paired variability. Before looking at fresh results, choose the smallest worthwhile benefit, maximum acceptable human harm, confidence interval width, comparison family and fixed seed budget. Size each block from the pilot standard deviation s and target half-width h, starting with (critical value × s / h)² rounded up. Recompute with a t critical value and the largest relevant variability. With few pilot seeds, test a larger variability assumption. Ten fresh seeds is a planning scenario, never a guarantee of precision.

Reserve a disjoint, recorded seed list for confirmation. The stock `--seeds K` starts at 1. Use the [cell command](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/experiments/sumo_sweep.py#L907-L917) with explicit fresh seed IDs and identical settings for confirmation. Preserve the standard folder structure and pin the same environment. Use simultaneous 95% paired intervals, for example Bonferroni across 15 adoption comparisons in the three-load grid or 45 in the full merge grid. Include additional confirmatory contrasts and human guardrails in the adjustment or label them exploratory. Do not stop because a curve looks favorable.

Report the lowest **tested** share with a benefit above the chosen margin and no unacceptable harm to regular drivers. Identify reversals at higher shares. If the human outcome is unavailable, restrict the claim to the fleet. If the fleet improves but human outcomes worsen, report a trade-off. If only the all-regular comparison improves, credit the combined deployment. If the interval against the navigation control includes zero, the additional value of coordination remains unresolved.

## Independent audit at every batch

Assign four separate roles. The **policy reviewer** freezes the controller definitions and preview. The **run operator** owns the queue and logs. The **auditor** independently constructs the expected run list, checks all raw evidence and can pause expansion. The **analyst** computes paired outcomes only after review. Give the auditor read-only access to results and its own append-only report. Recheck any disputed record against source files.

| Checkpoint | Required evidence | If it fails |
|---|---|---|
| Before launch | Signed-off protocol, full Git SHA, clean working tree, versions, settings, host, tag, exact run list and expected assignments | Hold the batch. Resolve differences against Hudson’s source. |
| Per run | Exit status, complete logs, settings, timestamps, placement, correct policy, input hashes, assignment and all ledgers | Preserve the failed attempt. Retry only an identified execution fault under a new attempt ID. |
| Per pair | Same population, seed, ranking, starts, driver traits, network, goals and time horizon across policies | Block that comparison and inspect the full seed block. |
| Per batch | Expected keys equal observed keys, no duplicates, strict checks, separate incident review, independent metric recomputation and verified backup | Keep the affected cells visible. Release only after documented review. |

Use a unique key for protocol version, phase, traffic condition, seed, assignment ranking, share, policy and attempt. Never let one share overwrite another. Record planned, running, failed, flagged, verified and archived counts separately. A batch report should show missing keys, retry reasons, tested settings, remaining time and the next decision. The [previous analysis wrapper](https://github.com/samfrausto/hivemind-traffic/blob/research-v7-atlas-20261215/documentation/atlas-v7/atlas_sweep.py#L85-L118) groups results without the share and assumes human legs exist. Use a share-aware analysis instead.

Check `run.json` for the full commit, `drivers`, `behaviour`, exact `layers`, junction hold, time settings and SUMO version. Verify zero regular-driver settings changes. Confirm the selected prefix in `assignment.json` matches `treated.json` and that the UniformAV count equals the treated cars actually placed. Record assigned and realized shares. Preserve unplaced cars in the request ledger. Check matching `inputs_sha`, `cohort_sha`, start data and common prefixes of each slot’s destination list. The default goal hash covers only the first goal.

Reconcile `burden.json`, `trips.csv`, `car_ledger.csv`, `leg_ledger.csv`, `goals.json`, `checks.csv` and `cells.csv`. Retain the complete output tree. As a separate launcher parity check, compare the launcher result against an identical direct run for one small test. Verify that the untreated A/A check reproduces the baseline. Spot-check a hand-counted window and a 100% case before automated scoring.

Keep collisions, teleports, reroute failures and short-notice events in the record. Flag them for review even when the process returned success. Log initial destination fallbacks separately. Never remove a bad traffic outcome to make a cell pass. If a configuration changes, give it a new protocol ID and rerun all affected comparisons. Do not mix the extra 5 m destination rule into standard cases.

After each batch archive the output directory, commands, manifest, full logs, source reference and audit report to private storage accessible after the lab computer is returned. Generate SHA-256 checksums, verify them on the second copy and restore one complete comparison. The [output directory](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/documentation/handoff.md#L80-L96) is outside Git tracking. A code backup alone cannot preserve these results.

## Filling the original 54 settings

Work on the I-110 merge implementation while the closed study runs. The [released sweep](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/documentation/sumo-sweep-v01.md) lacks independent entry-flow and ramp-share controls. The following steps are required before any original-grid cell can receive an amended v7 result. The [54-row planning grid](merge-grid.csv) intentionally leaves the numerical inflows, ramp fractions and initial packing blank until calibration. Each row starts unrun. No historical result is imported.

1. **Freeze the road and request list.** Use a fixed initial packing level and no closures. Generate timestamped mainline and ramp trip requests with fixed destinations, driver traits and assignment ranks. Use untreated traffic to choose light, onset and congested inflows in vehicles per hour. Select three supported ramp fractions and vary the origin mix while holding total inflow constant. Record actual values before comparisons.
2. **Support cars entering and leaving.** Assign v7 before any insertion decision. Apply [the automated driver settings](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/traffic/driver_traits.py#L228-L242) once at admission. Update membership consistently for following, routing, chain formation, braking and merge assistance as cars enter or leave. Preserve each active car’s history. Keep waiting, refused and unfinished requests in the ledger. Never substitute a different vehicle when one cannot enter.
3. **Qualify the implementation.** With new arrivals off, reproduce a pinned closed case using identical routes. Check zero and full assignment, one vehicle, simultaneous and delayed requests, mid-run entry and exit, and a queue that remains unserved at the horizon. Verify no unintended driver changes, no stale membership and hand-calculated total waiting and travel time. Choose the horizon and drain rule from untreated clearance before comparing policies.
4. **Pilot then confirm.** Start with nominal ramp share at each of three inflows and all six policy shares. This gives 18 settings and 48 runs per traffic seed with both controls. Use fresh traffic for the full 3 × 3 × 6 matrix. It requires 9 × (1 + 5 × 3) = 144 runs per seed for one ranking. With two rankings, the all-regular and all-assigned cases can be reused within each condition if identical, giving 252 runs per seed. Treat rankings as nested within traffic seeds. Schedule closures and packing sensitivity separately.
5. **Measure seconds saved per request.** At a fixed horizon H, sum the time each requested car spends waiting to enter or traveling until arrival or H. Charge unfinished or removed requests through H. For each seed compute (all-regular total seconds − v7 total seconds) / requested trips. Preserve raw totals and the atlas score using the same maximum exposure in each pair. Report ramp, mainline and regular-driver effects, tails, unfinished counts and sensitivity to the drain window.

Keep unsupported, unrun, failed, flagged and inconclusive settings distinct in the atlas. Publish the measured traffic inputs and independent seed count beside every estimate. No interpolation across untested shares, and no claim about real LA road capacity from this model.
