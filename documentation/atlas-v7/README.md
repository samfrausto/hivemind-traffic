# HiveMind traffic research • 15 December 2026

**[Current research plan and run budget](CURRENT-PLAN.md)** · [Pilot manifest](pilot-manifest.csv) · [Offline auditor](auditor.html) · [Open-merge grid](merge-grid.csv)

Use the current protocol for new data collection. The records and commands below reproduce previous experiments. The 0% and 80% pilot and the learned-driver runs remain separate from the new six-share grid.

## What the radio changed on 100 new seeds

**Across 100 new paired simulations, the trained driver triggered 89.1% fewer corrections when it received messages.** Its intervention rate fell from 28.82% to 3.14%. The difference held in every pair. The tests did not establish better fleet fuel economy or more distance travelled.

| 60-second outcome | Radio off | Radio on | Paired change, 99% interval |
| --- | ---: | ---: | ---: |
| Decisions flagged | 28.82% | 3.14% | −25.67 pp [−27.28, −24.07] |
| Fleet fuel, g/km | 68.560 | 68.518 | −0.041 [−0.130, +0.047] |
| Progress per controlled car, m | 1,447.19 | 1,454.16 | +6.97 [−9.04, +22.98] |
| Fleet distance, km | 76.690 | 76.729 | +0.040 [−0.099, +0.179] |

SUMO simulated 60 seconds of driving on a straight three-lane road. Four cars used the same frozen MAPPO v04r2 model in each run. The simulator or the driving rules flagged 7,544 of 240,000 decisions with the radio on and 69,162 with it off. Flags include speed limits, gaps, lane requests and small acceleration differences. They count individual decisions, so multiple flags can occur during one manoeuvre. No crash probability follows from this measure.

**What changed.** Hiding the 48 direct message inputs while leaving the cooperative driving rules active brought flags back to 27.76%. Removing speed-ceiling-only flags still left 3,757 flagged decisions with messages versus 38,626 without them. The number of decisions where actual acceleration differed from the request by over 0.5 m/s² fell from 11,747 to 195. These checks suggest the actor uses messages to issue commands closer to what the simulator allows.

**What got worse.** The four controlled cars had higher mean absolute jerk in every pair, 0.251 versus 0.104 m/s³. They made 153 passes with messages versus 163 without. The scripted comparison averaged 1,482.4 m per car and 0.28% flagged decisions. It outperformed the trained driver on both. No collisions, teleports or speed violations were recorded across these 400 runs.

**Fuel depends on whose driving is counted.** The four controlled cars used 1.40% fewer modeled grams per kilometre with messages (53.29 versus 54.04). This secondary result excludes surrounding traffic. Across the whole fleet, average modeled fuel mass changed from 5,258.06 to 5,257.54 g per episode. Fleet fuel intensity fell 0.06% and the interval includes zero. The 0.25% reduction seen on the original test set did not replicate clearly.

[Frozen analysis plan](https://github.com/samfrausto/hivemind-traffic/blob/0417667b84e0e131e327edc15ff27eae52ac6aff/documentation/atlas-v7/README.md#fresh-seed-test-plan-fixed-before-observation) · [All 400 runs and comparisons](actor-fresh.json) · [Execution log](https://github.com/samfrausto/hivemind-traffic/actions/runs/49626633004). Results are radio on minus radio off, rounded after subtraction. The four intervals use 100 paired seed differences and the 99% t critical value for 99 degrees of freedom. The test reuses the training scenario with new seeds and one actor. Silence also disables cooperative headway eligibility. A driver trained under radio silence remains an open comparison.

Run `python documentation/atlas-v7/check_actor_results.py` to [recompute the four comparisons](check_actor_results.py) from the preserved rows. Pass the folder containing complete.json from a fresh-seed rerun as an argument to compare each case. The independent rerun and the original 250 runs use the same 60-second fixture. The total is 650 episodes with 150 distinct seeds.

## How the 50 original seeds compare

[250 runs and paired analysis](actor-benchmark.json) · [First-seed animation data](actor-positions.json) · [Five-arm job](https://github.com/samfrausto/hivemind-traffic/actions/runs/49624773702)

| Condition | Progress per controlled car | Flagged decisions | Fleet fuel, g/km | Passes |
| --- | ---: | ---: | ---: | ---: |
| Learned with radio | 1,446.9 m | 3.175% | 68.247 | 74 |
| Learned without radio | 1,456.2 m | 29.835% | 68.419 | 86 |
| Learned with message inputs hidden | 1,455.5 m | 29.446% | 68.399 | 87 |
| Scripted | 1,487.6 m | 0.237% | 68.693 | 84 |
| Fixed lanes | 1,110.4 m | — | 66.633 | 0 |

On the 50 original seeds, all 150 benchmark rows matched on progress (within 0.00001 m), passes, interventions and collision vehicles. There were no recorded collisions, teleports or overspeed steps across 250 runs. Each row in this table averages 50 runs of 600 steps. Passes are totals. The native condition does not submit policy actions. For the other conditions the denominator is 120,000 agent decisions. Interventions include tiny command changes, speed clipping and rejected manoeuvres. They cannot be converted to crashes avoided.

Compared with the same frozen policy in radio silence, the local radio lowered intervention counts in 50 of 50 seeds. Progress changed by −9.33 m per car (exploratory paired 95% t interval −26.89 to +8.23). Modeled fuel intensity fell by 0.172 g/km (−0.300 to −0.044). Mean absolute jerk for controlled cars rose from 0.105 to 0.246 m/s³. The radio-on driver made fewer passes. All-fleet distance fell by 0.17%. A stronger scripted driver also traveled farther with fewer interventions. A model trained in silence could behave differently.

The animation shows seed 3,210,001, chosen before evaluation. In each frame the first four [x in metres, lane index] entries are the agents in identifier order. The last entry is the slow leader. Frames run from 0 to 60 s in 0.5 s increments. The animation interpolates positions and omits other background vehicles. The metrics include all recorded vehicles where indicated.

## First LA result

[LA-traffic-video.zip](https://github.com/samfrausto/hivemind-traffic/actions/runs/49619460903/artifacts/16918113477) · [LA-traffic-replay.zip](https://github.com/samfrausto/hivemind-traffic/actions/runs/49619460903/artifacts/16919595748) · [Capture job](https://github.com/samfrausto/hivemind-traffic/actions/runs/49619460903) · [Measurements and archive hashes](LA-buildup.json)

The 20-second movie shows one section of the road. The fleet table uses the full network in nominal seconds 60–360 of the same six-minute run. The two GitHub archives expire on January 14, 2027 at about 19:05 UTC and require sign-in. The code below can regenerate both.

| Network metric | Plain AVs | v7 | Difference |
| --- | ---: | ---: | ---: |
| Fleet distance, km | 6,433.92 | 7,933.51 | +23.31% |
| Modeled fuel, kg | 361.82 | 449.15 | +24.14% |
| Modeled L/100 km | 7.579 | 7.630 | +0.67% |
| Standing steps | 2.41% | 3.83% | +1.42 pp |
| Hard-braking steps per 1,000 | 0.072 | 0.546 | +0.474 |
| High-jerk steps per 1,000 | 4.685 | 7.908 | +3.224 |

One matched seed establishes a trade-off during buildup. More vehicle-kilometres in a closed circulating network can include detours. They do not measure trip completion. Both arms logged emergency braking and 707 fallbacks when selecting first destinations. There were no recorded collisions, teleports or reroute failures. The calculation uses SUMO 1.27.1 HBEFA4/PC_petrol_Euro-4 and 0.742 kg/L. Neither controller uses the MAPPO actor. The [longer pilot](https://github.com/samfrausto/hivemind-traffic/actions/runs/49618317097) measures minutes 20–40.

The movie draws 201 position samples per arm. The scene passed OpenUSD composition and sampled coordinate checks in an independent directory. The [browser test](https://github.com/samfrausto/hivemind-traffic/actions/runs/49621282273) and [clean clone](https://github.com/samfrausto/hivemind-traffic/actions/runs/49621282262) verified the initial offline edition, and the [Python check](https://github.com/samfrausto/hivemind-traffic/actions/runs/49618317097) passed on the archived ML data and braking results.

## Three distinct questions

**Passing and following.** On 50 matched 60-second three-lane tests the selected MAPPO actor moved the four controlled cars 336.5 m farther per car than the fixed-lane reference, on average. A scripted controller went 40.7 m farther than the learned one. The fixed-lane reference cannot independently change lanes. These figures describe controlled vehicles in one fixture. They do not measure whole-network throughput or isolate messaging.

| Reference | Learned minus reference, m per car | 95% paired t interval, m | Seeds with more progress |
| --- | ---: | ---: | ---: |
| Native fixed lane | +336.51 | +319.54 to +353.47 | 50 / 50 |
| Scripted | −40.69 | −56.97 to −24.41 | 6 / 50 |

The intervals use seed-level differences and 49 degrees of freedom. They exclude training and domain uncertainty. See the [150 evaluation rows](https://github.com/hudsonkaneko/hivemind-traffic/blob/17ea4e41b6aad759786de3617f153ae2446515cb/documentation/evidence/sumo-mappo-v4-stability/held-out-metrics.csv) and [actor manifest](https://github.com/hudsonkaneko/hivemind-traffic/blob/17ea4e41b6aad759786de3617f153ae2446515cb/policies/versions/mappo-v04r2/manifest.json). All four manifest sizes and SHA-256 hashes matched. Update 175 completed 74 passes with 3,810 interventions in 120,000 agent decisions. Scripted control completed 84 with 284 interventions. The [separate v05 candidate](https://github.com/hudsonkaneko/hivemind-traffic/blob/17ea4e41b6aad759786de3617f153ae2446515cb/documentation/highway-environment-v05-results.md) improved stable merges from 2 to 8 of 9, but its pooled intervention rate increased from 13.37% to 19.83%. It failed 19 of 24 validation cases.

**Shared braking.** A numerical reproduction of the [one-lane experiment](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/experiments/shared_brake_test.py) found at least one contact in 18 of 96 sensor-only settings and 4 of 96 with sharing. Fourteen pairs improved, four still had contact and 78 had none under either condition. All four remaining failures involved weaker followers. The frequency of selected stress conditions cannot estimate a real-world collision probability. The eight-car replay uses a one-second lag to expose the mechanism. At a half-second lag with matched brakes the same example has zero contacts in either condition.

The radio sweep covers 90 conditions and 8,448 trials including repeated seeds and deterministic controls. With equal brakes, 1 s perception lag, 50% loss and 300 ms latency, 3 of 200 trials had contact. This agrees with the archived table and corrects its accompanying prose. The perfect-link path refreshes at 100 Hz. Loss and outage use 10 Hz. The 10 Hz loss-free control increases the residual closing speed from 0.70 to 4.88 m/s in the unequal-braking example at 1 s lag.

The source starts at the IDM desired gap with almost no free-speed reserve. It yields an initial follower command of about −1.4994 m/s². At zero packet loss and 10 Hz delivery, the original, steady-start fixed-gap and steady-start fixed-target variants produced 18/4, 27/4 and 19/0 configurations with contact for sensing/sharing out of 96 each. Halving the step to 5 ms gave 18/4, 26/4, 19/0. The two steady-start variants use a desired speed of 1.25 times initial speed and adjust either the IDM time target or the initial gap using [equation 8](https://arxiv.org/pdf/cond-mat/0002177#page=6). All these checks overlap.

**LA freeway.** The [v7 guide](https://github.com/hudsonkaneko/hivemind-traffic/blob/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c/documentation/release-v7.md) describes development aggregates only. Compared with v6 at 2,000 requested cars and 80% assignment, fleet hard-braking steps fell 13.6%, high jerk fell 32.8%, distance fell 1.4%, and modeled fuel per km rose 0.4%. Both arms are scripted. The scratch probe and the regular ledger have different scopes. The new pilot is a test plan until completed outputs pass review.

## Reproduce and inspect

Run from the repository root with full Git history and Python 3.11. The archived ML check uses Git objects from 17ea4e4. ZIP downloads omit Git history.

```sh
python -m pip install -r requirements-ci.txt
python -m pip check
sumo --version
python tools/repo_audit.py
python documentation/atlas-v7/verify_ml.py
python documentation/atlas-v7/verify_braking.py
node documentation/atlas-v7/reproduce.cjs
python documentation/atlas-v7/atlas_sweep.py plan --jobs 3
python documentation/atlas-v7/atlas_sweep.py pilot --jobs 3
```

- [ML analysis](verify_ml.py) recomputes the archived paired comparisons. [Direct Python parity](verify_braking.py) checks grid rows and radio summaries.
- [Reproduction program](reproduce.cjs) recomputes the numerical tests. Use the optional `--save` flag once to keep the six initialization grids in the outputs directory. The [evidence](evidence.json) includes one pair of trajectories, all 192 base runs, radio summaries, 288 timing sensitivity rows and 36 idealized two-car release pairs. In the radio rows, n counts runs, crash counts runs with any contact, hits counts individual followers and worst is in m/s. Time is in seconds. Loss is an independent probability per packet.
- [Diagnostic OpenUSD scene](comparison.usda) is a standalone kinematic test fixture generated by the reproduction program. Select /World/Cameras/Comparison. Top is sensing, bottom is sharing. Vehicle indices 00–07 are leader to rear. Time codes use 100 per second. Samples occur every 0.05 s plus the terminal state. World units are metres, Z up, travel along +X. The two groups are offset by ±7 m. Each index subtracts 4.8 m of display length from point-model positions. No physical vehicle dynamics, LA road or Omniverse render is implied.
- [Pilot runner](atlas_sweep.py) checks the tracked simulator against [the pinned release implementation](https://github.com/hudsonkaneko/hivemind-traffic/commit/49bac2b259b7ab024aa1ce4d98c9f8b0363e921c) and records the actual study commit. It first runs 27 smoke cells, then 1,400 cars, 3 seeds, humans and 4 arms at 80% assignment, 40 simulated minutes with a 20-minute warmup. Extension mode reuses verified pilot cells for 200 development runs covering 250, 500, 1,400 and 2,000 cars with ten seeds each. Reserve new seeds for confirmation.

The usual counted-leg score excludes unfinished legs. The observer records missed-route detections in (1,200, 2,400] seconds and uses all human legs exposed to that window. It also reports start-cohort and whole-run rates. Detection location can differ from the fork. Check both total fuel mass and modeled litres per 100 km. The car ledger includes the warmup boundary step. Vehicle-km per nominal clock hour measures movement, not completed trips. Inspect every strict flag and preserve failures. Do not infer an ML, messaging or fuel benefit from v7 versus v6.

## LA trajectory replay

[Capture, video and scene exporter](replay.py) runs the original sweep engine twice at seed 1 with 1,400 requested cars, 80% assignment, plain AVs versus v7, and a six-minute horizon. The movie uses the same west approach at seconds 300–320 in each run. The numerical overlay uses all cars over seconds 60–360. This period is still in congestion buildup. Keep this one pair separate from the 20-minute warmup study. Only the motion comes from the traffic engine. The overhead movie uses lane geometry with illustrative vehicle shapes.

```sh
python documentation/atlas-v7/replay.py run
python -m pip install --only-binary=:all: imageio-ffmpeg==0.6.0 usd-core==25.11
python documentation/atlas-v7/replay.py movie
python documentation/atlas-v7/replay.py scene
python documentation/atlas-v7/replay.py validate
python documentation/atlas-v7/replay.py manifest
```

Use a fresh outputs/atlas-replay directory. The program preserves prior results by refusing to start inside an existing capture. In the output package, keep world.usda, motion.usdc, layout.usda, model.usda and map together. Select /World/Cameras/Comparison or the Plain and Cooperative cameras, then play frames 0–200 at 10 ticks per second. Pose records give the SUMO front bumper and angle. Drawing uses the project's road-height correction, centers vehicles 2.3 m behind their bumper, and applies yaw of 90° minus the SUMO angle. Instancer IDs index slot-ids.json. Plain and cooperative positions are offset by −2,300 m and +2,300 m. There is no physics or sensor simulation in the replay.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Open Database License. See [map provenance](../../highway_usd/la_10_110/PROVENANCE.md).

## Presentation

Download [the self-contained atlas](atlas.html) and open it in a current browser. It embeds the measured ML endpoint comparison, the one-lane model, the radio grid and an overhead lane diagram. The positions in the braking display belong to the eight-car model. The LA capture is separate. [Offline browser checks](check_browser.py) exercise the controls, four viewport sizes and five data downloads. The [upstream reference inventory](upstream-refs.json) identifies 100 branch tips, seven releases and release-only assets. Identifiers are not an archive of divergent histories.

## Frozen actor communication experiment

[actor_study.py](actor_study.py) pairs the 50 published test seeds across five conditions for 60 seconds each. Run `python documentation/atlas-v7/actor_study.py` once under the pinned environment in a fresh full clone. It creates a detached worktree of the training commit under outputs/atlas-actor. All four archived files are checked against their SHA-256 hashes, with Windows line endings used to compare the training environment source to its original digest. No weights are updated.

**Primary comparison.** The same learned driver with the normal local radio versus communication mode none. This changes the received messages and any eligibility for cooperative headways. The primary outcome is mean metres per controlled car. Check the cost in interventions, hard braking and modeled grams per fleet-km. Summarize paired differences across seeds, retaining negative and null effects. These are the original test seeds, so this is a new intervention on a known benchmark.

**Mechanism check.** Masked zeroes only features 33–80 when calling the actor. The channel and the rest of the driving system stay active. Differences can persist through headway and related inputs. Scripted and fixed-lane native controls provide context. Compare the three unmodified conditions against the published 150 rows for progress, passes, overrides and collision counts.

Fuel is integrated from [SUMO vehicle subscriptions](https://sumo.dlr.de/docs/TraCI/Vehicle_Value_Retrieval.html) in mg/s at 0.1 s per step. Distance uses successive odometer values. Skip the insertion step for both. Measure the full active fleet and the four controlled cars separately. The scene is a straight 5 km road with arriving traffic, four controlled cars and a slow leader. Differences here cannot predict LA savings.

## LA leader-braking comparison

[leader_term.py](leader_term.py) tests just the negative acceleration term in [LinkBrake](../../traffic/sumo_link.py) at 1,400 cars and 80% assignment, with minutes 20–40 scored. Run `python documentation/atlas-v7/leader_term.py 1` and repeat for 2 and 3. These are the same development seeds as the pilot. One process repeats standard v7. The other retains all eligibility checks and replaces the previous leader speed with its current speed for the braking term only. The preceding speed keys, closing speed correction, spacing, cap, gradual release, navigation and merge assistance remain active. The term uses consecutive simulator speeds. This intervention tests its contribution, not the necessity of a specific radio technology.

Both raw run records name the base stack av-v7. Use condition.json, mask.json and the condition field to distinguish the variant. Compare v7 minus masked acceleration within seed. Primary measure is the rate of hard-braking steps. Inspect jerk, movement, fuel, legs arriving in (1200, 2400] seconds, human outcomes and all flags. Mass per arrival combines all fuel used in the window with the number of legs ending there. Vehicles cross the time boundaries and leg lengths vary. This measure is distinct from matched origin-destination trip costs. The seed 1 west approach sample covers seconds 1200–1220 at 2 Hz. The motion capture is a diagnostic, independent of the six-minute movie.

## Fresh-seed test plan fixed before observation

The [five-arm test](https://github.com/samfrausto/hivemind-traffic/actions/runs/49624773702) matched all 150 archived control rows on progress, passes, interventions and collisions. In the added radio comparison (50 original seeds) messages reduced interventions from 35,802 to 3,810 per 120,000 decisions and modeled fleet fuel by 0.172 g/km. Mean progress fell 9.33 m per controlled car. These observations motivate an independent check.

Run `python documentation/atlas-v7/actor_study.py --fresh` on exactly seeds 4,210,001 through 4,210,100. These are outside the actor’s training, validation, preflight and published test ranges. Fix policy, channel, spacing rules, three-lane road and 60-second horizon. Include all cases, with incomplete runs or integrity violations blocking the corresponding conclusions. Retain the masked-input and scripted arms as secondary checks. Treat the paired seed as the unit. No retraining or selection.

**Four planned tests.** Local radio minus silent with the same policy. Compare the per-episode override count (2,400 decisions), modeled fleet g/km, mean progress per controlled car in metres and total fleet km. Use two-sided 99% paired t intervals with 99 degrees of freedom for each, controlling familywise error at most 4% under the test assumptions. Require the full interval below zero for a reduction or above zero for an increase. Joint fleet mobility and efficiency improvement requires both greater fleet distance and lower fuel intensity. No real-world extrapolation. Report collisions, teleports, speed violations, jerk, braking and total fuel as context.

**Interpretation.** The override count includes speed-ceiling clips and small discrepancies. Separate speed-only flags, other interventions and realized versus commanded acceleration changes above 0.1 and 0.5 m/s². These diagnostics do not constitute safety endpoints. The no-radio comparison tests loss of messages in the trained system. It cannot establish superiority over a driver trained without messages.

## Route notice diagnostics

[notice_audit.py](notice_audit.py) cross-checks all raw leg, goal and car ledgers against the simulator’s short-notice count. Run `python documentation/atlas-v7/notice_audit.py PATH 6` after extracting each leader-study archive into a separate subdirectory of PATH. For a fresh path containing the pilot artifact use 15. The script requires the full 40-minute runs. It also measures destinations reached, human-only outcomes and how far each flagged car had already travelled past its previous goal when it started its new route. A completed audit attests to the accounting only. It preserves every simulation warning.

## Destination overshoot sensitivity

The [three original paired runs](https://github.com/samfrausto/hivemind-traffic/actions/runs/49625594794) completed all six cells. All three jobs intentionally exited with a warning failure. The [ledger review](https://github.com/samfrausto/hivemind-traffic/actions/runs/49639267498) traced 12 insufficient-notice legs among 64,887. At 0.1 s resolution, a car starts its new leg after reaching or passing its goal. The discrepancy between actual and planned starts was at least as large as each 1.1–2.5 m notice shortfall. Nine flagged legs overlapped the scoring window. All warnings remain in the evidence.

[buffered_goals.py](buffered_goals.py) repeats the three matched seeds with **5 m extra required when drawing destinations only**. The draw rule uses 1,005 m plus 500 m per lane crossed. The original runtime threshold of 1,000 m plus 500 m per lane crossed, tolerance, horizon, scoring, checks, controllers and assignment are unchanged. This is a sensitivity analysis with a new destination stream. Do not pool it with the old runs. Run `python documentation/atlas-v7/buffered_goals.py 1` from a full clone, then repeat for seeds 2 and 3. It runs four processes at once.

Compare v7 with its leader acceleration term removed for braking, then with plain AVs and tight following plus navigation for movement, arrivals, fuel per distance, total fuel and impacts on human-driven vehicles. Retain braking above both thresholds, high jerk and all safety checks. Goal arrival counts include legs starting before the window. The same three development seeds cannot support a population claim. If any flag persists, report it without retuning.

## Original six-run diagnostic

**The braking result changes with the threshold.** On three paired seeds, enabling the leader acceleration term reduced the frequency of braking above 3 m/s² by 55.7%, but braking above 4.5 m/s² rose 21.5% and high jerk rose 45.7%. All three changes had the same sign in every seed. The term uses consecutive simulator speeds. This tests one controller input. It cannot establish that a vehicle needs a radio to obtain it.

| Outcome in minutes 20–40 | Leader term removed | Standard v7 |
| --- | ---: | ---: |
| Braking above 3 m/s² per 1,000 steps | 1.338 | 0.593 |
| Braking above 4.5 m/s² per 1,000 steps | 0.062 | 0.076 |
| High jerk per 1,000 steps | 4.882 | 7.114 |
| Fleet km | 26,298.1 | 26,035.4 |
| Fuel, kg | 1,687.99 | 1,674.58 |
| Fuel, L/100 km | 8.651 | 8.671 |
| Legs arriving | 4,659.7 | 4,682.3 |
| Miss detections per 100 exposed human legs | 4.34 | 3.63 |

The [six LA runs](https://github.com/samfrausto/hivemind-traffic/actions/runs/49625594794) placed 1,400 cars including 1,120 AVs and recorded no collisions or teleports. All six failed strict route notice checks. The [ledger audit](https://github.com/samfrausto/hivemind-traffic/actions/runs/49639267498) found 12 flags in 64,887 legs. Nine overlapped the scoring window. Each deficit was 1.1–2.5 m. Cars had passed the previous goal by 1.54–2.83 m before starting their new leg. This accounts for the deficits within the logged precision. All cases were retained. The results are descriptive.

The two flagged roads refer to where a missed route was detected. With the term removed, 1 detection was on w969805084 and 77 on w519326495, among 145 detections on 3,351 exposed human legs. With v7, the counts were 6 and 69 among 124 detections on 3,429 exposed legs. The table averages seed rates with equal weights. The counts pool seeds. A missed route can be detected downstream of the actual fork.

[Per-seed figures, flags, paired estimates and archive digests](leader-diagnostic.json) · [New draw with a five-metre allowance](https://github.com/samfrausto/hivemind-traffic/actions/runs/49639544130)
