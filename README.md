# Sums of Three Cubes — Cloud Edition V6.1

Production search for integer triples satisfying `x³ + y³ + z³ = n`. The default range is 1,001–10,000 (7,000 admissible targets; `n ≡ 4 or 5 mod 9` is impossible). The native C++17 engine performs the expensive enumeration and screening; Python coordinates the workers, validates results and saves progress. Search stops at the first verified representation for each target, not necessarily a minimum-height representation.

## 1. Fresh Ubuntu / Debian cloud VM

Choose a VM with enough CPU and RAM for the desired number of workers, and a persistent disk for the results. The following assumes Bash, Linux, and the project directory `~/cubes`.

On the VM, install the system packages once:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip build-essential tmux zip unzip
```

Upload `sums_of_three_cubes_cloud_v6_1_readme_updated.zip` into your home directory (see section 7). Extract only the production files:

```bash
mkdir -p ~/cubes
unzip -j ~/sums_of_three_cubes_cloud_v6_1_readme_updated.zip -d ~/cubes
cd ~/cubes
```

### Create and activate the Python environment

Use Python 3.10 or later with compatible NumPy, Numba and SymPy versions. Python 3.11 or 3.12 is a sensible choice when available. Create the environment once:

```bash
cd ~/cubes
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

After a new SSH login, activate the existing environment with `source ~/cubes/.venv/bin/activate`. Do not recreate it on every restart. Use `deactivate` to leave it.

### Build the C++ engine

Run this once on a fresh machine, again after installing a new source release, and again if the VM changes CPU architecture or supported instruction sets:

```bash
cd ~/cubes
source .venv/bin/activate
python build_native.py
```

The script compiles `native_engine.cpp` with GCC C++17, `-O3 -march=native -mtune=native` and creates `libcubes_native.so`. A successful build prints its path. No binary is shipped: compiling on the destination machine optimizes for its CPU. `python build_native.py --portable` builds without CPU-specific flags; `--cxx clang++` selects Clang if installed. If the library is missing, the program uses its exact Python/Numba fallback, which is much slower. For normal cloud production, always confirm that startup says `Native C++ enabled (bounded; exact fallback)`.

```bash
mkdir -p ~/cubes/data
```

For a completely new search, leave `data/` empty. To continue an existing search on the new machine, restore the saved `solutions.csv` and `progress_bs_auto.json` together (section 7) **before** launching. Never replace an active data directory with sample data. The release includes only a small optional `known_bases.csv` of verified seed triples, not a live results database.

## 2. Start the computation

Start a named tmux session on the VM so the search continues after disconnecting SSH:

```bash
tmux new -s cubes
```

Inside tmux, run:

```bash
cd ~/cubes
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
set -o pipefail
python -u main_bs_auto_hybrid.py --directory data --workers 31 --known-solutions known_bases.csv 2>&1 | tee -i -a search.log
```

The example assumes a 32-vCPU machine. On other machines set `--workers` appropriately; `nproc` shows the available logical CPUs. Omitting `--workers` selects logical CPUs minus one, capped at 31. The four thread-limit variables prevent libraries from creating unnecessary internal threads in every worker. `-u` keeps output unbuffered and `tee -i -a` preserves the log while also displaying it and ignores Ctrl+C itself so it can continue reading shutdown messages from Python. The program expands stages automatically until every admissible target has a solution or you stop it (unless explicit limits are supplied).

The normal command no longer needs `--z-over-d 5.5 --checkpoint-blocks 10000 --block 65536`: these are V6.1 defaults. All three remain configurable. The program resumes saved active D/Z bounds and cursors before applying new expansion settings.

Check the startup lines for the correct data path, version V6.1, worker count, native engine and expected active bounds. If the database unexpectedly shows zero or very few solved targets, stop and check the path rather than continuing.

## 3. tmux and stopping safely

| Action | Command / keys |
|---|---|
| Create named session | `tmux new -s cubes` |
| Detach, leave search running | Press Ctrl+B, release, then D |
| List sessions | `tmux ls` |
| Reconnect after SSH login | `tmux attach -t cubes` |
| Detach another client and attach | `tmux attach -d -t cubes` |
| Stop search, keep tmux shell | Attach, press Ctrl+C once, wait for the shell prompt |
| Close session after search stops | Type `exit` in its shell |

A stopped program prints `[STOP]`, saves committed work, shuts down workers, then prints `[FINISH]`. A heavy native task can take time to respond. Do not repeatedly press Ctrl+C or kill the process while it is saving. Work still in flight or waiting for an ordered commit can be repeated after restart, but committed search coverage is preserved. If the search is running through `tee`, Ctrl+C is sent to the foreground pipeline; the search itself saves independently of the log file.

Detaching tmux, closing SSH, or closing a browser does not stop the search. Stopping, rebooting or deleting the VM does stop it. Before a planned shutdown, stop the search cleanly and back up the data; on restart, reconnect, create/attach tmux, and use the same launch command. A Spot/preemptible VM can be interrupted without warning; use persistent storage and regular off-machine backups. A hard interruption can repeat uncommitted blocks. Do not assume that a deleted VM retains its disk.

Never run two search coordinators on the same data directory. On POSIX systems V6.1 holds an advisory `.search.lock` while running. The empty lock file can remain after a normal exit; the OS releases the lock. Older versions do not participate in this lock, so stop them explicitly before upgrading. Separate searches must use separate data directories.

## 4. Read the console output

Example (illustrative values):

```text
2026-12-11 20:04:55 UTC [PROGRESS] Searching | D=327,680,000, Z=7,864,320,000 | Solved: 6,774/7,000 (226 left) | Found this run/stage: 0/0 | Stage progress: ~58.40% | Stage elapsed: 00:18:52 | Run elapsed: 12:34:56
```

- `D`, `Z`: active search bounds, not the last fully completed rectangle.
- `Solved`: verified targets in the selected range; `left` is the unresolved count. Impossible mod-9 targets are excluded from both.
- `Found this run/stage`: new verified targets during this process / during the active stage, including valid imported or scaled solutions. The run count resets on every launch; the stage count persists across V6.1 restarts.
- `Stage progress`: the share of the stage's modulus-target-strip workload completed or retired. `~` means estimated. At small intervals it is exact; at large intervals it uses reproducible, stratified largest-prime-factor sampling. It includes locally rejected moduli and counts solved targets' remaining work as retired. The previous completed rectangle is excluded from the denominator. This is **not** a percentage of CPU time, candidate positions, or an ETA. Dense expanded-Z work can take disproportionately longer. At extreme bounds (over 10^12) or unusual checkpoints with more than 64 distinct unfinished strip intervals, `(index)` identifies the less informative prime-index approximation. The display is capped at 99.99% while committed cursors are incomplete.
- `Stage elapsed`: accumulated active-process time for this stage, saved in the checkpoint (excluding time between launches). `Run elapsed` is elapsed time for this launch. After upgrading during an existing V6 stage, `*` marks stage discovery counts and time recorded only since V6.1 adoption; historical values are not available in a V6 checkpoint. The progress percentage still accounts for saved cursors, using the unresolved cohort at adoption. A newly started V6.1 stage has complete accounting and no asterisk.
- `Waiting`: the next ordered result is not yet ready. Other workers can be computing or awaiting the coordinator; a flat displayed percentage does not necessarily mean a stall. `Searching` is normal result collection. The progress line is printed approximately every 30 seconds; actual timing depends on result collection and checkpoint writes. It is one logical line (a narrow terminal may visually wrap it).
- `[SOLUTION]`: a newly verified triple, its origin and height. `[COMPLETED]`: the stage has finished (all remaining targets searched or solved); the next stage begins automatically. `[COVERAGE]`: conservative mathematical coverage based on completed rectangles only.

The old unweighted prime-index and native-throughput counters are no longer printed. Stage accounting does not change enumeration or verification. The percentage is deliberately a search-coverage estimate, not a prediction of stage end time.

For a second SSH terminal, monitor without disturbing the computation:

```bash
cd ~/cubes
tail -f search.log
# Or inspect the latest discoveries and system load:
grep '\[SOLUTION\]' search.log | tail -20
top
```

Press Ctrl+C to stop `tail`, not the search. Use `vmstat 1 10`, `free -h`, `df -h` and `lscpu` for CPU, RAM, disk and processor diagnostics. On a healthy CPU-bound stage the workers should usually be busy, but phase transitions, slow ordered tasks, and checkpoint writes can cause temporary idle periods. Persistently low CPU utilization deserves investigation. The 10,000-block checkpoint default avoids V6's frequent synchronous-write bottleneck; the approximately 10-second checkpoint trigger is retained during result collection. On long ordered waits, saves occur at the reporting interval; no uncommitted block can be checkpointed early.

## 5. Files and mathematical coverage

The data directory contains:

| File | Meaning |
|---|---|
| `solutions.csv` | Exact verified triples, header `n,x,y,z`; existing rows retained |
| `progress_bs_auto.json` | Version 3 checkpoint; completed rectangles, active bounds and committed cursors |
| `unresolved.txt` | Regenerated list of currently unresolved targets |
| `.search.lock` | POSIX advisory lock file, not research data |

The CSV is flushed and synchronized before checkpoint replacement. The JSON is written atomically, followed by regeneration of the unresolved list. Keep the CSV and JSON together. `unresolved.txt` is derived data, not the source of progress. Never manually edit the search cursors, lower saved bounds, or delete the checkpoint to change a setting. A missing CSV with a saved checkpoint is rejected. A CSV without a checkpoint can preserve solutions but starts search coverage over for unresolved targets. If a data file is damaged, restore a consistent backup. Do not combine snapshots taken at different times.

Version 3 is the only supported checkpoint schema. V6.1 adds optional `stage_stats` metadata (cohort, stage workload denominator, elapsed time and history marker); it does not change the mathematical meaning of existing state. The original `d,z,a,b,pa,pb` fields are retained because an existing V6 checkpoint may contain frozen partial d-prefixes from its original migration. They are essential to preserving coverage. There is no automatic conversion from version 2 or older. If you have older data, back it up and upgrade with V6 first, then use V6.1.

Mathematically, the searched rectangle is `1 ≤ |x+y| ≤ D`, `|z| ≤ Z`. For each unresolved n, region A searches new d values across the active Z range; region B searches the newly added |z| range for old d values. Each modulus belongs to its largest-prime-factor work unit (d=1 uses a sentinel). The C++ engine enumerates admissible products, combines modular cube roots via CRT and performs modular and exact discriminant screening. Perfect cubes and cube scaling are handled separately. Every found representation is checked using exact Python integers. The native path supports D ≤ 10^10, Z ≤ 10^12 and 1 ≤ n ≤ 10^12; the exact Python/Numba fallback remains necessary beyond these bounds or for exceptional cases. The fallback's extreme ranges are not independently certified at all magnitudes.

The `Guaranteed complete height` line gives a conservative existence-coverage bound from completed rectangles. The separate `Component upper bound` is an upper bound on the magnitude of components reconstructible inside the searched rectangle, not a completeness guarantee. Finding a triple does not certify minimality. The search stops for solved targets, so it does not enumerate every representation.

## 6. Upgrade from V6 to V6.1 (or install a later release)

1. Attach to the live tmux session, stop with Ctrl+C, and wait for `[FINISH]` and the shell prompt.
2. Make a backup of your complete `data/` directory, while the search is stopped:

```bash
cd ~/cubes
zip -r ~/cubes-backup.zip data
realpath ~/cubes-backup.zip
```

Use a new ZIP filename if `cubes-backup.zip` already exists, so you do not update a previous backup. Download the absolute path printed by `realpath` using the browser SSH download control.

3. Upload the new release ZIP to your home directory, then replace production source files only (`-j` removes the archive's `production/` directory prefix; `-o` overwrites existing source files). The release contains no `data/` files:

```bash
cd ~/cubes
unzip -o -j ~/sums_of_three_cubes_cloud_v6_1_readme_updated.zip -d ~/cubes
source .venv/bin/activate
python -m pip install -r requirements.txt
python build_native.py
```

4. Optionally clean up the old V6 test files from the live project (they are not used in V6.1):

```bash
cd ~/cubes
rm -f test_enumeration.py test_native.py test_search.py
```

Old experiment archives, calibration folders, nested extraction directories, old logs and `data/v2-backup-*` folders are not required by V6.1. Archive them off the VM first if you want to free space. Do **not** remove `data/solutions.csv`, `data/progress_bs_auto.json`, or the `.venv/` environment. Nothing in the update automatically deletes your live data or historical backups. Keep the complete backup separately until the upgrade is verified.

5. Restart using section 2. Check that the solved count, active bounds and coverage match your previous saved state. No checkpoint conversion is required for V6. If reverting to V6, use the original V6 source and existing version-3 checkpoint; V6 ignores the added statistics, so V6.1 stage timing can become incomplete after a rollback. Use the same target range and do not restore an older checkpoint over newer work unless recovery actually requires it.

## 7. Upload, download and restore data

### Upload a new release

Use the upload control in your browser SSH session to upload the release ZIP to your home directory. Follow section 1 for a fresh machine or section 6 for an upgrade. If the uploaded ZIP has a different filename, use that filename in the `unzip` command.

### Download results

Stop the search with Ctrl+C and wait for it to finish saving. Create a ZIP containing the current solutions, checkpoint and unresolved list:

```bash
cd ~/cubes/data
zip ~/cubes-results.zip solutions.csv progress_bs_auto.json unresolved.txt
realpath ~/cubes-results.zip
```

Copy the absolute path printed by `realpath` into the browser SSH download control. Use a new ZIP filename if `cubes-results.zip` already exists, to keep previous snapshots separate. You can restart the search after creating the ZIP; the saved archive can be downloaded while the search runs.

For a complete backup of `data/`, use the ZIP command in section 6 instead.

### Restore results on a new machine

Install V6.1 first (section 1), then upload `cubes-results.zip` to your home directory using the browser SSH upload control. With the search stopped and the destination `data/` directory empty:

```bash
cd ~/cubes
mkdir -p data
unzip -n ~/cubes-results.zip -d data
ls -lh data/solutions.csv data/progress_bs_auto.json data/unresolved.txt
```

If restoring the complete `cubes-backup.zip` from section 6 instead, extract it into the project directory (it already contains the `data/` directory):

```bash
cd ~/cubes
unzip -n ~/cubes-backup.zip
```

Always restore into an empty data directory. The `-n` option prevents overwriting existing files, but restoring into a nonempty directory could mix files from different snapshots. If data already exists, back it up and move it aside first. Restart only after confirming the matching CSV and JSON files are present. Keep downloaded backups off the VM, especially before changing versions, changing VM type or deleting an instance.

## 8. Configuration reference

| Option | V6.1 default / purpose |
|---|---|
| `--directory PATH` | `data/` beside the script; path is printed on startup |
| `--workers N` | Logical CPUs minus one, capped at 31 |
| `--n-min N`, `--n-max N` | 1001, 10000; keep the same scope during an active stage |
| `--d-max D`, `--z-max Z` | Initial/minimum D=10,000; initial/minimum Z derives from ratio (55,000 initially) |
| `--growth N` | D multiplier, default 2 |
| `--z-over-d R` | 5.5 (also accepts exact fraction `11/2`) |
| `--block N` | 65,536 maximum prime-index work-unit width; actual blocks adapt to prime index |
| `--target-batch N` | At most 8 targets per submitted task |
| `--checkpoint-blocks N` | 10,000 completed blocks; also time-triggered. `--checkpoints-blocks` is an alias |
| `--stages N` | Stop after N completed stages in this launch; default unlimited |
| `--d-limit D`, `--z-limit Z` | Optional coordinate limits; saved active stages exceeding limits are not shortened |
| `--known-solutions PATH` | Optional verified seed CSV, repeatable; use `known_bases.csv` |

`python main_bs_auto_hybrid.py --help` prints the available options. The old fixed-growth and coverage expansion policies (`--stage-policy`, `--z-growth`) and version-2 migration have been removed. To use a near-complete-height geometry, select `--z-over-d 97/20` (4.85); this is not the same as the removed coverage policy.

The ratio policy is monotone: D normally doubles; Z becomes at least its prior bound and at least `ceil(D * ratio)`, subject to explicit compatible limits. For example, an active stage with D=327,680,000 and Z=7,864,320,000 will retain those bounds. The next stages (without limits) are:

| D | Z | Actual Z/D |
|---:|---:|---:|
| 655,360,000 | 7,864,320,000 | 12 |
| 1,310,720,000 | 7,864,320,000 | 6 |
| 2,621,440,000 | 14,417,920,000 | 5.5 |

The 5.5 setting is based on sampled V6 experiments at D=10^8 on the user's VM. It is not a proven optimal ratio for every scale or prior rectangle. Likewise, 65,536 is a practical provisional maximum block width, not a universally optimal value. Larger work units may reduce scheduling overhead or worsen load balance. Change settings only through command-line arguments, not by modifying the checkpoint.

## 9. Troubleshooting and maintenance

- **Native engine not enabled:** activate `.venv`, run `python build_native.py`, confirm `libcubes_native.so` exists and restart. An ABI/load error means rebuild or check the compiler/architecture. Unset `CUBES_DISABLE_NATIVE` if previously used for diagnostics.
- **No tmux session after reboot:** create a new one and run the usual command; data on persistent storage is what permits resumption, not tmux itself.
- **Checkpoint error:** keep the failed files and restore a matching backup. Do not delete the checkpoint as a routine fix.
- **Low CPU use:** confirm the checkpoint default is 10,000 and no competing search is active. Observe `top` / `vmstat`, check disk space, and distinguish slow ordered blocks from persistent scheduler starvation. V6.1 retains ordered scheduling; it does not introduce asynchronous checkpoint writes or a new search algorithm.
- **Disk space / long log:** stop the search, archive `search.log` if desired, then restart with a new log. Keep the data files and backup archive. Old Python/Numba cache files can be regenerated; there is no need to routinely clear them.
- **Fresh-machine package errors:** verify `python --version` inside `.venv`, use compatible package versions, and install the distribution's matching `python3-venv` package. Do not install dependencies into the system Python with sudo pip.

Production contains no test suite, benchmark runner, calibration data, generated binaries or saved checkpoints. Private validation of this release used the V6 regression suite adapted to the V6.1 defaults and schema policy, plus checks of stage-progress accounting and resumption. The mathematical engine is unchanged from V6.

Reference: A. R. Booker and A. V. Sutherland, [On a question of Mordell](https://arxiv.org/abs/2007.01209), Sections 3.1 and 4. This implementation adapts largest-prime-factor enumeration to a generalized rectangular search; it is not a complete port of the paper's C implementation.
