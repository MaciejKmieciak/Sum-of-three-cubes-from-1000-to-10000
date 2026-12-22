# Sums of three cubes · V13

For the ongoing 1,001–10,000 campaign. Start with the latest verified VM checkpoint. The two ZIPs contain source code, tests, documentation and measurements. They include no live research state, executables or virtual environments.

The default keeps all three rectangular profiles at the supplied Z/D = 10. Restoring your own bounds takes precedence. Existing goals always keep their assigned shape. The optional wider search is described at the end. See VALIDATION.md for the coverage argument and BENCHMARKS.md for measured results.

## 1. Build beside the existing installation

The commands assume the old installation is ~/cubes12_1. Substitute its actual directory if different. Upload cubes13.zip and vm13.zip to your home directory with browser SSH. Use fresh extraction directories. Keep the old folder and its virtual environment intact.

The target is 64-bit little-endian Linux, Python 3.10+ and GCC with GMP. There are no pip packages. If dependencies are missing on Debian or Ubuntu, use the matching venv package for your Python.

```bash
sudo apt update
sudo apt install python3 python3-venv g++ libgmp-dev zip unzip tmux
```

You can build while the old search runs. Do not rebuild inside an active installation.

```bash
cd ~
unzip -t cubes13.zip
unzip cubes13.zip
cd ~/cubes13
python3 -m venv .venv
source .venv/bin/activate
python build.py
python -m unittest
```

One integration test skips until CHECK_DATA is supplied. Compile again when moving to a different CPU. If the VM uses Python 3.14 via a versioned command, create the environment with `python3.14 -m venv .venv`.

## 2. Stop V12.1 and make the migration backup

In its running terminal press Ctrl+C once. Wait for SAVED and the shell prompt. Keep V12.1 stopped after this point. Use a fresh backup name. For custom settings add the same `--bounds` path to the backup command.

```bash
cd ~/cubes12_1
source .venv/bin/activate
python manage.py backup --zip before13.zip
unzip -t before13.zip
realpath before13.zip
```

Download the printed path for safekeeping. The ZIP is the rollback point. A live backup is also consistent, but any later progress stays in the old installation.

## 3. Restore into V13 and compare

```bash
cd ~/cubes13
source .venv/bin/activate
python manage.py restore --zip ~/cubes12_1/before13.zip
cmp ~/cubes12_1/data/state.v4 data/state.v4
cp data/restored_bounds.json bounds.json
python manage.py status --top 10
```

The comparison should print nothing. Resolve any difference before calibrating or running. Restore also accepts a project ZIP with exactly one data/state.v4 and one bounds.json at those paths. When the old folder is unavailable, compare directly to the chosen ZIP with `unzip -p ~/before13.zip data/state.v4 | cmp - data/state.v4`. Restore refuses an existing data folder and ignores executables in the archive.

## 4. Check recovery and benchmark on the idle VM

These tests use disposable copies. They read your checkpoint and leave it unchanged. The recovery test deliberately kills only its own temporary test process group, checks Ctrl+C, backup and restoration, then completes small stages. It requires the existing large campaign. A skipped integration test in step 1 should now run.

```bash
cd ~/cubes13
source .venv/bin/activate
CHECK_DATA=data python -m unittest
python check_resume.py --workers 32
```

For the speed comparison, use the separate benchmark ZIP before starting production. The VM package README covers detailed timings, the known-solution replay and the optional wider domain.

```bash
cd ~
unzip -t vm13.zip
unzip vm13.zip
cd ~/vm13
python3 build.py
python3 verify.py
python3 compare.py --workers 32 --copies 80 --rounds 4 --output vm32
python3 campaign.py --data ~/cubes13/data --workers 32 --D 10000000 --output campaign32.json
```

The first timed command measures native throughput. The second runs the production schedulers on disposable smaller expansions. Use the same hardware and avoid competing workloads. If a correctness test fails, keep the production checkpoint untouched and investigate the first failed case.

## 5. Calibrate and start production

Use a fresh tmux session if desired. The calibration archives old timing data in timings_before_v13, measures the two separate boxes and a combined traversal, then refreshes priority.csv. It leaves all saved solutions, completed bounds, goals, job cursors and stage counts unchanged. The ordering may change. The first run automatically calibrates missing samples.

```bash
cd ~/cubes13
source .venv/bin/activate
python manage.py calibrate
python manage.py status --top 32
python run.py --workers 32 --seconds 60
python manage.py status --top 32
```

The 60-second run is real, resumable work. After SAVED, start the long run.

```bash
tmux new -s cubes13
cd ~/cubes13
source .venv/bin/activate
python run.py --workers 32
```

Inside tmux detach with Ctrl+B, then D. Reattach with `tmux attach -t cubes13`. To stop, press Ctrl+C once and wait for SAVED. Restart with the same cd, source and run commands. Keep one live campaign. The data lock protects one directory and cannot prevent two separate copies from diverging.

## 6. Monitor and back up

Every 30 seconds the display shows the next cursor and this run's discoveries. A smaller p after migration can belong to the second box. Both cursors remain saved. Percentages estimate the rectangular area, not CPU time. The estimated probability and cost only guide scheduling.

```bash
cd ~/cubes13
source .venv/bin/activate
python manage.py status --top 138
wc -l data/unresolved.txt
python manage.py backup --zip results13a.zip
unzip -t results13a.zip
realpath results13a.zip
```

Download the printed path. Use another filename each time. The backup regenerates exports from one checksummed checkpoint. If running with a custom bounds file, pass it to status and backup too. Never edit state.v4 by hand. The CSV and text files are derived. If they lag a crash, stop the search and run `python manage.py export`.

## 7. Recover or roll back

After an unexpected stop, run status first. A valid state.v4 can be resumed directly. Interrupted work after the last committed cursor may repeat. If validity checks fail, keep that directory untouched. Prefer the newest independent verified backup. A second option is the previous distinct checkpoint, retained locally after the first changed save. It can predate recent discoveries. The runner never silently rolls back.

```bash
cd ~/cubes13
source .venv/bin/activate
python manage.py backup --previous --zip previous13.zip
unzip -t previous13.zip
```

Restore your chosen ZIP to a fresh folder. Substitute its name below. Verify the counts, bounds and latest discoveries before continuing.

```bash
python manage.py restore --zip previous13.zip --data recovered13
python manage.py status --data recovered13 --bounds recovered13/restored_bounds.json
python run.py --data recovered13 --bounds recovered13/restored_bounds.json --workers 32
```

Use the same data and bounds arguments on subsequent commands. For rollback to V12.1, stop V13 and return to the preserved pre-upgrade installation or its backup. Returning to that point discards subsequent progress from the active run, so retain a V13 backup as well. Keep V13 checkpoints with V13, particularly if using extended coverage.

## 8. Optional wider search

The included cone195.json is an experiment for new stages. It uses the supplied standard profiles with an extra ceiling of 195 times the individual modulus wherever this exceeds Z. Keep the default for an equal-work comparison. To test the wider policy with your own limits, add the integer field `"cone": 195` only in the desired profiles of a separate copy of your bounds file. Respect any max_z ceiling. Existing goals will finish as originally assigned.

```bash
cd ~/cubes13
source .venv/bin/activate
python run.py --workers 32 --bounds cone195.json
```

Use `--bounds cone195.json` for backups and status as well. The extension adds work on entry. Its benefit depends on the target and stage. It never raises the published complete height above the conservative rectangular bound. Completed extension data can save work on later expansions. Reducing the setting may cause safe repetition of old extra coverage. Forecasts still use the rectangular approximation, so treat ranks and CPU forecasts during the transition as provisional.
