# Independent v7 pilot recovery

This is the December 16 execution amendment to the [plan](CURRENT-PLAN.md). The [worker](../../tools/v7_independent.py) and [tests](../../tests/test_v7_independent.py) run with the Python 3.11 traffic environment. Use a fresh full clone for each role and a private local snapshot of the original two-PC study. Never initialize a replacement study. Stop the previous queue, keep the previous folder untouched and exclude late lab evidence pending reconciliation.

Sam owns 80 new cases on Brev. Hudson owns 64 on Windows including the three existing archives. Each population and seed stays together. Use the same research revision on both machines.

Run from the checkout root after installing requirements-ci.txt in a Python 3.11 virtual environment. Replace the path and study ID with private values. Hudson uses the hudson role in place of sam.

```sh
python tools/v7_independent.py plan
python tools/v7_independent.py setup sam /path/to/download.zip --id STUDY_ID
python tools/v7_independent.py qualify --jobs 2
python tools/v7_independent.py run --jobs 2
python tools/v7_independent.py audit
```

Review the generated reports and retain the logs, archive hashes and raw results. Use the review and export commands only after checking the evidence. Both signed exports go to combine for a fresh audit of the complete 144 cases. The first three archives are inputs, still subject to review.
