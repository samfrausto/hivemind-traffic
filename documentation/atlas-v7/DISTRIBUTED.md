# Shared-folder v7 pilot

Run the [current plan](CURRENT-PLAN.md) with [fleet.cmd](../../fleet.cmd). Keep one full local Git clone per PC on the research branch and one private shared folder. Each computer runs SUMO locally. Only one coordinator initializes and advances the study. Give each active PC one number. Use a fresh folder and replace the example drive path everywhere.

```powershell
.\fleet.cmd setup
.\fleet.cmd estimate --pcs 2 --jobs 2
# Coordinator only
.\fleet.cmd init Z:\traffic\pilot01 --pcs 2
# Each PC, using its assigned number
.\fleet.cmd prepare Z:\traffic\pilot01
.\fleet.cmd work Z:\traffic\pilot01 --pc 1 --jobs 2
# Coordinator after all PCs finish
.\fleet.cmd status Z:\traffic\pilot01
.\fleet.cmd merge Z:\traffic\pilot01
```

Review the cumulative checks and raw evidence before advancing. Retain the full exchange and a verified backup. Run [the tests](../../tests/test_v7_fleet.py) with pytest. The [scheduler](../../tools/v7_fleet.py) uses the pinned simulator and covers the circulating pilot only. The open merge grid still needs independent inflow controls.
