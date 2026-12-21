# Cubes 12

V12 retains V11's dynamic scheduler and changes the native B–S engine. The packed sieve tests 64 eligible z values per word for short and medium intervals. Very long intervals still use the existing wheel. The engine reuses cofactor tables deeper in the search and uses the faster prime-root routine for eligible primes. Exact solution checks, search bounds and the other engines are unchanged.

Each 30-second progress block ends with the cumulative list of newly solved integers in this invocation, in discovery order. For example, a test with three previously known solutions printed

```text
Discoveries this run (3)  1002, 8016, 1005
```

The list includes targets solved by scaling. Each full triple still prints immediately on a SOLUTION line. The final summary repeats the list. Restarting run.py starts a fresh list and keeps all saved solutions. The ZIP contains source and tests only.

## Move a running V11 campaign

Upload cubes12.zip into your VM home directory. Build in a fresh directory while V11 runs. Use the same Linux machine and Python environment as V11 with g++ and libgmp-dev installed. The commands assume V11 is in ~/cubes11 and uses bounds.json. If your running folder or configuration differs, use its actual path and pass --bounds to the backup command.

```bash
cd ~
unzip -t cubes12.zip
unzip cubes12.zip
cd ~/cubes12
python build.py
python test_v12.py
```

In the V11 terminal press Ctrl+C once and wait for SAVED. Use a fresh backup filename.

```bash
cd ~/cubes11
python manage.py backup --zip before12.zip
unzip -t before12.zip
realpath before12.zip
```

Download that backup and keep V11 stopped. Restore in the new installation. Copy the saved configuration over the new package defaults.

```bash
cd ~/cubes12
python manage.py restore --zip ~/cubes11/before12.zip
cp data/restored_bounds.json bounds.json
cmp ~/cubes11/data/state.v4 data/state.v4
python manage.py calibrate
python manage.py status --top 32
python run.py --workers 32
```

The cmp command should print nothing. Stop if it reports a difference. On first calibration or startup, V12 discards only the obsolete B–S timing samples and measures fresh costs for those targets and any other missing probes. Until calibration, the restored priority.csv can still show V11 estimates. V12 keeps all search cursors, completed coverage and solution data. Subsequent V12 restarts reuse the new timings. It does not advance coverage. An optional integration test runs four small stages in temporary storage using a copy of the imported campaign. Run it with CHECK_DATA=data python test_v12.py. It requires two or more pending targets.

## Operation

Use Ctrl+C once and wait for SAVED. Resume with the same run command. Each worker row shows estimated stage coverage. An unfinished stage keeps its original goal and remaining prime and z cursors even if a different target takes its worker after a restart. Higher-scoring targets may run first. There is no stage barrier or forced preemption. Keep only one live campaign.

```bash
cd ~/cubes12
python manage.py status --top 144
python manage.py backup --zip results12.zip
unzip -t results12.zip
realpath results12.zip
```

Use a new ZIP name every time. Backups can run during a search. To test restore into a fresh directory, use python manage.py restore --zip results12.zip --data restored12. To use its saved configuration, pass --bounds restored12/restored_bounds.json. Continue to run the separate website builder on backups. The website can still read the raw rho field.

## Reading the forecasts

The saved priority.csv includes rho_eff, probability, cpu_hours, per_hour, model, stage_cpu_s and completed_samples. The status command computes the same ranking from the last checkpoint. It includes running targets. The scheduler skips busy targets and those at their configured limits. A score of 0.01 means approximately one expected discovery per 100 CPU-hours across comparable attempts. It is not a guaranteed yield.

* For a full doubling, predicted count λ = rho_eff × ln(2). Otherwise use the log ratio of guaranteed heights as a proxy. If only a tail expands with no height gain, use the mean log growth of D and Z. For started stages multiply by the estimated remaining fraction from the progress display.
* P = 1 − exp(−λ). Assume a constant Poisson hazard per unit of modeled work. If the remaining search would take C CPU-hours without a hit, expected CPU-hours until success or exhaustion equal C × P / λ. Thus P / E[T] simplifies to λ / C. Under this assumption remaining fraction cancels from the score. It still changes both displayed forecasts.
* For 7368 and 7800 the all-even branch has local weight 4/7. The supplied no-solution height 897652241085754196 for 921 and 975 suppresses that branch up to twice that height. For 8160 the weight is 1/2 and the cutoff tracks twice the completed height of 1020 while it is pending. Partial overlap is weighted on the log-height scale. These are height-based approximations for a rectangular search that can also find solutions far above the guaranteed height. No candidate is excluded by a forecast.
* Calibration uses median process CPU seconds from three native runs per expansion box per integer, from D=100000 and Z=1000000 to twice each. Initial costs scale the two timings by the corresponding D and Z expansion widths. Uncalibrated status uses equal placeholder rates. Run calibration before interpreting forecasts.
* The stage clock counts worker CPU time for committed native scans, excluding downtime, startup and interrupted scans. For an imported partial stage, timing starts at its saved cursor. When at least 10% was left on first assignment, V11 learns the ratio of measured to projected cost for that portion. The first sample sets the target factor. Later updates weight the latest sample 70% and the previous factor 30%. Targets without samples use the median factor among pending targets with the same engine, or their own probe alone. A completed stage triggers a fresh ranking before refill.
* Small probes and area-based progress may poorly predict large runs. Treat early ranks as provisional. No speedup or improvement in discovery rate has been measured on the production VM.
