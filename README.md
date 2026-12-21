# Cubes 12.1

Pair243 and Fast9847 now use the V12 B–S cofactor tables deeper in the descending-prime traversal, with a reusable buffer for CRT combinations. Each row has a smaller largest prime than the prefix's smallest prime, so the two factors are coprime. The fast path keeps powers of 3 for 9847 at every depth. Screening and exact reconstruction are unchanged. See BENCHMARKS.md for CPU timings and verification.

Each 30-second progress block ends with the cumulative list of newly solved integers in this invocation, in discovery order. For example, a test with three previously known solutions printed

The list includes targets solved by scaling. Each full triple still prints immediately on a SOLUTION line. The final summary repeats the list. Restarting run.py starts a fresh list and keeps all saved solutions. The ZIP contains source and tests only.

## Move from V12

The instructions assume your existing V12 folder is ~/cubes12 and contains .venv. Use fresh ZIP and folder names. Build in a separate directory while V12 runs. This package needs Linux, Python 3.10+, g++ and libgmp-dev. No pip dependencies are required.

```bash
cd ~
unzip -t cubes12_1.zip
unzip cubes12_1.zip
cd ~/cubes12_1
python3 -m venv .venv
source .venv/bin/activate
python build.py
python test_v12.py
```

In the old terminal press Ctrl+C once and wait for SAVED. Keep V12 stopped. If using a custom configuration pass the same --bounds path to the backup command.

```bash
cd ~/cubes12
source .venv/bin/activate
python manage.py backup --zip before121.zip
unzip -t before121.zip
realpath before121.zip
```

Download the printed path for safekeeping. Restore in the new folder.

```bash
cd ~/cubes12_1
source .venv/bin/activate
python manage.py restore --zip ~/cubes12/before121.zip
cp data/restored_bounds.json bounds.json
cmp ~/cubes12/data/state.v4 data/state.v4
```

The comparison should print nothing. Resolve any difference before continuing. On the first calibration or search, the scheduler resets obsolete Pair243 and Fast9847 timing samples and clocks once. B–S timings from V12, completed coverage, goals, remaining jobs, partial cursors and all solutions carry over. Calibration refreshes priority.csv and searches no new territory.

```bash
python manage.py calibrate
python manage.py status --top 32
python run.py --workers 32
```

## Resume or back up

Stop with Ctrl+C once and wait for SAVED. Only run one campaign. The worker display estimates area covered, and each pending stage can resume at its committed cursor.

```bash
cd ~/cubes12_1
source .venv/bin/activate
python run.py --workers 32
```

Backup from another terminal while the run is active. Use a fresh filename each time.

```bash
cd ~/cubes12_1
source .venv/bin/activate
python manage.py backup --zip results121.zip
unzip -t results121.zip
realpath results121.zip
```

The reference folder and benchmark scripts are optional and have no role in the live search. Keep the main folder's search.so, built locally with python build.py, separate from reference/search.so.

## Reading the forecasts

The saved priority.csv includes rho_eff, probability, cpu_hours, per_hour, model, stage_cpu_s and completed_samples. The status command computes the same ranking from the last checkpoint. It includes running targets. The scheduler skips busy targets and those at their configured limits. A score of 0.01 means approximately one expected discovery per 100 CPU-hours across comparable attempts. It is not a guaranteed yield.

* For a full doubling, predicted count λ = rho_eff × ln(2). Otherwise use the log ratio of guaranteed heights as a proxy. If only a tail expands with no height gain, use the mean log growth of D and Z. For started stages multiply by the estimated remaining fraction from the progress display.
* P = 1 − exp(−λ). Assume a constant Poisson hazard per unit of modeled work. If the remaining search would take C CPU-hours without a hit, expected CPU-hours until success or exhaustion equal C × P / λ. Thus P / E[T] simplifies to λ / C. Under this assumption remaining fraction cancels from the score. It still changes both displayed forecasts.
* For 7368 and 7800 the all-even branch has local weight 4/7. The supplied no-solution height 897652241085754196 for 921 and 975 suppresses that branch up to twice that height. For 8160 the weight is 1/2 and the cutoff tracks twice the completed height of 1020 while it is pending. Partial overlap is weighted on the log-height scale. These are height-based approximations for a rectangular search that can also find solutions far above the guaranteed height. No candidate is excluded by a forecast.
* Calibration uses median process CPU seconds from three native runs per expansion box per integer, from D=100000 and Z=1000000 to twice each. Initial costs scale the two timings by the corresponding D and Z expansion widths. Uncalibrated status uses equal placeholder rates. Run calibration before interpreting forecasts.
* The stage clock counts worker CPU time for committed native scans, excluding downtime, startup and interrupted scans. For an imported partial stage, timing starts at its saved cursor. When at least 10% was left on first assignment, the scheduler learns the ratio of measured to projected cost for that portion. The first sample sets the target factor. Later updates weight the latest sample 70% and the previous factor 30%. Targets without samples use the median factor among pending targets with the same engine, or their own probe alone. A completed stage triggers a fresh ranking before refill.
* Small probes and area-based progress may poorly predict large runs. Treat early ranks as provisional. No speedup or improvement in discovery rate has been measured on the production VM.
