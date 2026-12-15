# Sums of Three Cubes — V9

Find integer representations `x^3 + y^3 + z^3 = n` using largest-prime-factor enumeration, CRT, native C++ screening and exact Python verification. The default targets are the 7,000 admissible integers from 1001 to 10000 (excluding residues 4 and 5 modulo 9).

## Upgrade from V6 through V8

Stop the current search with Ctrl+C and wait for it to finish saving. Back up the results:

```bash
cd ~/cubes/data
zip ~/cubes-results.zip solutions.csv progress_bs_auto.json unresolved.txt
realpath ~/cubes-results.zip
```

Upload `sums_of_three_cubes_cloud_v9.zip` into your home directory using browser SSH. Install and rebuild:

```bash
cd ~/cubes
unzip -o ~/sums_of_three_cubes_cloud_v9.zip -d ~/cubes
source .venv/bin/activate
sudo apt install -y libboost-dev
python build_native.py
python main_bs_auto_hybrid.py --version
```

V9 requires native ABI 6. Rebuild the library even if V8 was already compiled. The archive contains no data directory or compiled library. It does not contain `known_bases.csv`; retain the seed file from your existing installation. No checkpoint conversion is required for version 3 checkpoints. Do not delete, reset, or alter saved cursors. Older checkpoint formats must first be upgraded using V6.

## Fresh installation on Linux

Install prerequisites (Debian/Ubuntu):

```bash
sudo apt update
sudo apt install -y python3 python3-venv g++ libboost-dev zip unzip tmux
mkdir -p ~/cubes
unzip ~/sums_of_three_cubes_cloud_v9.zip -d ~/cubes
cd ~/cubes
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python build_native.py
```

If available, copy your verified `known_bases.csv` into `~/cubes`. It is optional; omit `--known-solutions` if you do not have it. The native library is compiled for the current machine; use `python build_native.py --portable` for a generic build. The bundled complete C++ segmented sieve is the tested default. An optional libprimesieve backend can be enabled by installing `libprimesieve-dev` and `pkg-config`, then running `python build_native.py --libprimesieve`. This optional backend was not compiled or benchmarked in the release test environment.

## Run and resume

Start a tmux session:

```bash
tmux new -s cubes
cd ~/cubes
source .venv/bin/activate
python main_bs_auto_hybrid.py --directory data --workers 31 --known-solutions known_bases.csv
```

Use a worker count appropriate for your VM. The same command resumes the saved search. Keep the same target range while resuming an active stage.

Detach with Ctrl+B, then D. Reattach with `tmux attach -t cubes`. List sessions with `tmux ls`. Stop the search with Ctrl+C inside the session; wait for its final checkpoint before shutting down the VM, updating code, or copying results. Stop the VM through the Google Cloud console to stop compute charges; persistent disks and other resources may still incur charges. Restart the VM, reconnect, and launch the same command again. Never run two coordinators against the same data directory.

## Defaults and options

| Option | Default | Meaning |
|---|---:|---|
| `--n-min`, `--n-max` | 1001, 10000 | Target range |
| `--workers` | CPUs minus one, at most 31 | Worker processes |
| `--d-max` | 10000 | Initial/minimum D |
| `--z-over-d` | 5.5 | Target Z/D ratio |
| `--growth` | 2 | D growth factor |
| `--block` | 1048576 | Maximum prime-interval width (adaptive) |
| `--task-ms` | 250 | Target worker task duration in milliseconds |
| `--target-batch` | 8 | Maximum targets per task |
| `--checkpoint-blocks` | 10000 | Completed block checkpoint threshold |
| `--directory` | `data/` beside script | Research data location |

Checkpoints are also time-triggered (10-second threshold when the coordinator can service it); progress is reported approximately every 30 seconds. `--stages`, `--d-limit` and `--z-limit` are optional; an active stage exceeding new limits is not truncated. `--help` lists all options.

## Native limits and coverage

V9 supports native C++ search for D and Z up to 9,223,372,036,854,775,807 (2^63-1), with n up to 1,000,000,000,000. It uses signed 128-bit reconstruction up to |z| = 3e12, an unsigned 128-bit path up to |z| = 6.9e12 when the quotient fits, and fixed 256-bit reconstruction otherwise. Returned components are signed 128-bit and are decoded and verified exactly with Python integers. Modular quotient initialization and prime-power lifting avoid overflowing full cubes. The Python/Numba fallback remains for bounds outside the native domain; a fully arbitrary-precision native enumeration engine is not implemented.

The coordinator publishes a private run-scoped, complete prime table covering at least floor(sqrt(D)), stored as uint32 values. Workers map the same file read-only, and later stages replace it atomically if more primes are required. The table is not research data and is regenerated after a restart. The bundled native sieve enumerates prime intervals throughout the supported coordinate range. The cofactor and root caches remain process-local with the existing cutoffs. Large-stage progress uses bounded stratified integer factorization samples above D=1e12, with approximate prime-index weighting outside the signed-64-bit domain or for unusually heterogeneous checkpoints. These progress estimates do not affect search coverage.

At the extreme native limits, generating the shared table requires substantial memory and setup time. The limits are mathematical/implementation bounds, not claims that a full stage is computationally feasible.

D bounds `d = abs(x+y)` and Z bounds `abs(z)`. For cube-free targets n = 3 or 6 (mod 9) up to 10000, V9 searches canonical pairs (z is a smallest-magnitude component), retaining small-coordinate exceptions and ties. Other targets use the generic V8 path. Previous V8 rectangle coverage is stronger than the new canonical coverage; the complete-height guarantee and discovery-oriented schema-3 cursors remain valid. Do not interpret post-upgrade checkpoints as exhaustive coverage of every noncanonical permutation. A new stage searches the new-D strip (Region A) and the expanded-Z strip (Region B). Both preserve previously completed rectangles and prime-factor cursors. Z does not decrease between stages. Guaranteed complete height is approximately `min(Z, 4.8473221*D)` at large bounds; it is not the maximum possible component height. A first-found solution is not necessarily minimal.

The progress percentage estimates completed or retired modulus/target work, not runtime or discovery probability. A tilde marks estimates; an asterisk marks incomplete historical stage statistics. A solved target is removed from further searching. The order of discoveries may differ from earlier versions, but every reported representation is verified exactly.

## Scheduling and cancellation

V9 uses a process-shared, lock-free 32-bit atomic stop word. Native workers poll it directly in C++. Native screening handles full cubic reciprocity and the auxiliary CRT wheel without Python callbacks. The build requires GCC/Clang lock-free 32-bit atomics (supported by the intended Linux x86-64 environment). Without a native library, the Python fallback uses a multiprocessing Event.

The scheduler learns separate block widths for Regions A and B from actual worker wall times. The 250 ms target is a heuristic, not a deadline. Up to four tasks per worker may be outstanding. Each target and strip independently limits uncommitted lookahead to 32 intervals. Small prime classes use single-target tasks; narrow small-prime intervals extend to the next prime if needed. Prime-free tasks do not influence timing adaptation. Results are collected as they finish. Only contiguous completed prime intervals for each target/region advance the persisted cursor. Uncommitted completed work is held in memory and may be repeated after an interruption. This does not change checkpoint schema 3. A single unusually expensive prime class can still cause imbalance, particularly if most remaining targets are blocked; individual prime classes are not subdivided.

The progress line includes completed tasks per second, recent median task duration, current proposed prime-block width (A/B if both have started), outstanding queue size and completed intervals behind gaps. These are diagnostics, not runtime estimates. The default task size and maximum width are initial tuning values; leave them unchanged for the first production run. If needed, adjust `--task-ms` or `--block` when restarting, without changing saved coverage. The 10-second checkpoint threshold is serviced even when no task finishes. To diagnose CPU utilization, use the independent profiling package's `watch_load.py` with the current coordinator PID; do not run CPU-intensive benchmarks simultaneously with production.

V9 retains V8's native arithmetic, prime table, cofactor caches, and scheduler. The specialized engine uses the full Definition 3.1 cubic character triples from Booker and Sutherland, [On a question of Mordell](https://arxiv.org/abs/2007.01209), factoring the modulus 27*n into 81 and prime powers of n/3. It builds 81-adic progressions directly, combines local character classes by CRT when economical, and checks any deferred conditions before exact reconstruction. Auxiliary primes below 256 are ranked by log(class count)/log(prime); selected classes are lifted by CRT and other selected rows are bitmap filters. Short and medium progressions retain cheaper native kernels. All pruning is necessary, not heuristic. The published d0/d1 compressed enumeration is not a verbatim replacement for our existing factor enumerator. Specialization is limited to the project range to bound per-target table sizes. Native bounds and fallback behavior are unchanged.

The default Z/D remains 5.5. V8's ratio estimates are not V9 calibrations; use your current intended ratio explicitly. An already active stage retains its saved geometry. A separate experimental archive provides same-region CPU timings, regression checks, and a benchmark you can run on your VM. It does not contain compiled libraries or production checkpoints.

## Data and backups

The data directory contains `solutions.csv`, `progress_bs_auto.json`, `unresolved.txt` and an advisory lock file. The CSV and checkpoint must be kept together; the unresolved list is derived. To export results, stop the search and run:

```bash
cd ~/cubes/data
zip ~/cubes-results.zip solutions.csv progress_bs_auto.json unresolved.txt
realpath ~/cubes-results.zip
```

Download the displayed path through browser SSH. To restore after upload, stop the search, back up any current data separately, and extract the matching results archive:

```bash
mkdir -p ~/cubes/data
unzip -o ~/cubes-results.zip -d ~/cubes/data
```

Resume with the normal launch command. Never mix a checkpoint from one run with a solutions file from another.
