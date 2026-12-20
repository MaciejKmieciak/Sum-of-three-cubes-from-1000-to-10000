# Cubes 10 • one integer per worker

This Linux CPU search merges the V9 project for 1001 through 10000 and the separate Fast9847 campaign. Install it alongside the two old folders. Keep the old folders and downloaded backups until the new run and an independent restore have both been verified. This source package contains no research state, compiled libraries or private keys.

## 1. Stop and back up the two original projects

In each running search terminal press Ctrl+C once and wait for FINISH. If Fast9847 is paused near 50% with many gaps, waiting until the gaps close before stopping can save replay time. Only committed intervals can transfer. An inactive old project needs no restart. Do not run V9 or Fast9847 again after switching to this campaign.

Pick a new ZIP name if this one already exists. Run in the VM home directory.

```bash
cd ~
zip -r before-v10.zip cubes/data fast9847/data9847
unzip -t before-v10.zip
realpath before-v10.zip
```

Download the printed path using browser SSH. If your main data folder differs, replace it in every relevant command. Do not point the importer at the older archive used for the development tests.

## 2. Install in a new folder

Upload cubes10.zip to the VM home directory through browser SSH. Use a new folder, not an existing installation. No pip dependencies are required. The V9 virtual environment is fine. Linux x86-64, Python 3.10+ and GCC with GMP development headers are recommended.

```bash
cd ~
unzip -t cubes10.zip
unzip cubes10.zip
cd ~/cubes10
source ~/cubes/.venv/bin/activate
sudo apt install -y g++ libgmp-dev
python build.py --control
python verify.py --solutions ~/cubes/data/solutions.csv
python test_state.py
```

The build produces search.so, density and control.so. Only compare.py requires control.so. Rebuild on the VM if its CPU changes. The test scripts use temporary test data. Synthetic test events, including mock source counts and known solutions, are expected. The optional undefined-behavior checks use python build.py --sanitize, followed by python verify.py and then python build.py --control to restore the normal build. Stop the search before rebuilding.

## 3. Merge once

```bash
cd ~/cubes10
source ~/cubes/.venv/bin/activate
python merge.py --main ~/cubes/data --fast ~/fast9847/data9847
python manage.py status --top 32
python manage.py backup --zip imported.zip
realpath imported.zip
```

The importer verifies every x³+y³+z³ with Python integers. It reads schema 3 progress_bs_auto.json and solutions.csv, taking shared locks where present. It fails on missing targets, invalid triples, wrong scopes or an existing destination. No legacy file is updated. The two sources must refer to the same V9/Fast9847 search conventions. Do not pass benchmark output. The special --main-only option is for installations without a Fast9847 campaign. It deliberately omits all dedicated work.

Verify in the output that 9847 has at least its latest completed Fast9847 bounds, and that its open stage and remaining prime indices agree with that checkpoint. Other n should match the main project independently. If Fast9847 solved 9847, the solution is imported and it is absent from priority.csv. Source hashes and both 9847 input records are recorded in data/provenance.json. A discrepancy should be investigated before running. For a second rehearsal use --data rehearsal on merge.py, status and any subsequent commands. Never overwrite an existing data folder to retry.

To preview the selected 16 use python manage.py status --top 16. The reported next p is an inclusive index into the prime ranges. For example a committed cursor of 4500 starts at index 4501, which need not itself be prime.

## 4. Benchmark separately from production

```bash
cd ~/cubes10
source ~/cubes/.venv/bin/activate
python benchmark.py --workers 16 24 32 --rounds 3 --scale 4 --output workers.csv
python compare.py --repeat 5 > pair-vm.csv
zip vm-results.zip workers.csv pair-vm.csv
realpath vm-results.zip
```

Use new output filenames for subsequent trials. The first command compares the same fixed amount of work with 16, 24 and 32 processes. It reads the top 96 unresolved targets by default and issues one job per distinct integer per trial, varying worker counts and rotating their order. Within a round every configuration gets the identical shuffle and sample ranges. It times wall seconds after startup, includes native prime enumeration and dispatch, checks identical per-target counters and reports median times. The control process itself consumes some CPU. It does not pin processes to particular physical cores. The fixed 96-job pool avoids comparing 16 easy targets with a different set of 32. For closer results run five rounds with --scale 8. If fewer than 96 targets remain the available set is used. At least as many unresolved targets as the largest worker count are required.

Use the shortest median wall time. If two counts are within about 3%, prefer the smaller count or run longer trials. These trials sample A, B and wide B at fixed representative bounds. They cannot establish exact full-stage wall time. The second command compares the nine ±2 cases to the V9 generic CPU path on the same host, with a warm-up and alternating order. Both use the same GMP fallback. A verified hit during either benchmark stops the test and prints the triple. Save it for independent verification. Benchmarks do not import discoveries or advance production data.

## 5. Start and resume

For example, if 24 wins, run the following. Substitute 16 or 32 as appropriate.

```bash
cd ~/cubes10
source ~/cubes/.venv/bin/activate
python run.py --workers 24
```

For a first short rehearsal on the imported data, use python run.py --workers 24 --seconds 120. This is a real search. It retains all finished work. Afterwards run the normal command above. The timer is checked by the parent and shutdown may take additional time.

If using tmux, create a session with tmux new -s cubes10 before entering the commands. Press Ctrl+B then D to detach. Reattach with tmux attach -t cubes10. Detaching leaves the VM running. Ctrl+C requests a clean stop. Wait for SAVED and the shell prompt. Stopping Python alone leaves VM charges running.

Use exactly the same run command to resume. Never rerun merge.py for a normal restart. A different worker count takes effect at restart. Reducing the count pauses lower-ranked targets with their individual positions preserved. A second writer on the same folder is refused. Use another terminal for read-only inspection.

```bash
cd ~/cubes10
source ~/cubes/.venv/bin/activate
python manage.py status --top 32
head -33 data/priority.csv
tail data/solutions.csv
```

ASSIGN logs the target, process ID, active rectangle and next segment. PROGRESS reports counts for current assignments, which reset upon stage or target changes. COMPLETED reports the new fully searched rectangle for one integer. SOLUTION reports a verified triple. Active bounds, next prime index and next magnitude appear in priority.csv. A large individual segment can take longer than the report interval. The cursor moves only after a segment completes. There is deliberately no shared global stage percentage.

## 6. Profiles, priority and continuity

The three entries in bounds.json are independent. Defaults apply to the next unopened stage for each target.

| Profile | Engine | Z/D |
|---|---|---:|
| 9847 | Dedicated signed sieve | 10.75 |
| pair | Signed mod-243 sieve for 2 and 7 mod 9 | 10 |
| classic | V9 Booker–Sutherland for eligible 3 and 6 mod 9, V9 generic fallback elsewhere | 10 |

The pair ratio is an initial engineering choice. It has not been calibrated for those nine targets. The other defaults reflect earlier project planning. The active 9847 stage retains its exact saved ratio, even if it is 10. No stage is re-shaped during resume.

Edit bounds.json while stopped. Use integers for min_d, min_z, max_d and max_z. Use null for no ceiling. A ratio is a string such as "10.75" or "43/4". New D is the larger of min_d and twice that integer's own completed D, capped by max_d. New Z is the largest of the old Z, min_z and rounded-up D times ratio, capped by max_z. A ceiling below existing coverage or an active goal is rejected. To stop each integer at a particular pair, set both ceilings for its profile no lower than all active and completed bounds in that profile. Reaching both limits releases the worker to the next eligible integer. Remove limits to continue. Signed 64-bit search parameters are required.

A worker owns one integer. With the default unlimited profiles it continues doubling that integer until a verified hit, including through stage transitions. A new process may be launched for the same integer after a stage. Other integers never help search that integer. New hits also propagate checked cube multiples. A freed slot goes to the next eligible ranked n. Long-unsolved high-priority cases can occupy slots indefinitely. That is an intentional consequence of strict priority.

The tier order is {0,1,8}, {2,7}, {3,6} modulo 9. The supplied unresolved list has no 8. Within each combined tier sort descending by the estimated conjectural density, then ascending by n. The default prime cutoff is 10,000,000. merge.py also compares the first 32 with a half-cutoff ranking. The Euler product is an estimate, so near ties can move. This affects priority only. The assigned densities are frozen across restarts.

Each target has its own completed D,Z, optional goal and list of unfinished boxes. When merging overlapping records the importer cuts at every d and |z| boundary. Within each cell it keeps the largest certified largest-prime-factor cursor, and schedules the remaining indices. This preserves partial A and B progress, completed prefixes and any previously searched rectangle from either source. It never credits a missing corner of two incomparable rectangles. Uncheckpointed out-of-order work from older versions can be repeated.

New stages search A with old D < d ≤ D and 0 ≤ |z| ≤ Z, then B with 1 ≤ d ≤ old D and old Z < |z| ≤ Z. The d=1 class uses p=1. Expensive small-prime jobs may be sliced into disjoint |z| intervals. Each process advances in order, so no queue of hundreds of completed intervals waits behind a slow worker. A slow integer can still take a long time. Other workers continue on their own targets.

The authoritative state is data/state.v4, a checksum line followed by JSON. Only the parent commits it with fsync and atomic replacement. Workers report about every three seconds after completed segments. Normal commits are approximately every ten seconds and also occur on solutions, stage transitions and clean stop. Abrupt termination can replay work since the last durable checkpoint or an unfinished segment. A stop never credits an incomplete native call. The CSV and text files are derived exports. If interrupted during export, use python manage.py export while stopped. Do not edit the checkpoint, copy cursors into V9 or mix version 3 and version 4 files. The old website builder may need an adapter for target-specific bounds. Use completed_D, completed_Z and complete_height from priority.csv for unresolved entries. Do not publish active bounds as proven coverage.

## 7. Back up, download and restore

A consistent backup can be taken from another terminal while the search runs. For the very latest committed state stop cleanly first. Use a new name each time. The tool refuses to overwrite an existing ZIP.

```bash
cd ~/cubes10
source ~/cubes/.venv/bin/activate
python manage.py backup --zip results01.zip
unzip -t results01.zip
realpath results01.zip
```

Download that path using browser SSH. Keep the original source ZIP and the latest two results ZIPs off the VM. Backups reconstruct exports from a single verified checkpoint and include bounds.json. If using a custom settings file pass the same --bounds option to backup. Test restore without touching production.

```bash
python manage.py restore --zip results01.zip --data restored01
python manage.py status --data restored01 --bounds restored01/restored_bounds.json --top 16
```

On a replacement VM install and build the source again. Upload results01.zip to the VM home directory and run the following inside a fresh installation with no data folder.

```bash
cd ~/cubes10
python manage.py restore --zip ~/results01.zip --data data
cp data/restored_bounds.json bounds.json
python manage.py status --top 32
python run.py --workers 24
```

Choose the appropriate worker count again. No legacy import is needed on restore. Keep the previous live run stopped to avoid two separate campaigns drifting apart.
