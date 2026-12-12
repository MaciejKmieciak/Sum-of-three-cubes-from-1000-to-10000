# Sums of Three Cubes — V6.2

Find integer representations `x^3 + y^3 + z^3 = n` using largest-prime-factor enumeration, CRT, native C++ screening and exact Python verification. The default targets are the 7,000 admissible integers from 1001 to 10000 (excluding residues 4 and 5 modulo 9).

## Upgrade from V6 or V6.1

Stop the current search with Ctrl+C and wait for it to finish saving. Back up the results:

```bash
cd ~/cubes/data
zip ~/cubes-results.zip solutions.csv progress_bs_auto.json unresolved.txt
realpath ~/cubes-results.zip
```

Upload `sums_of_three_cubes_cloud_v6_2.zip` into your home directory using browser SSH. Install and rebuild:

```bash
cd ~/cubes
unzip -o ~/sums_of_three_cubes_cloud_v6_2.zip -d ~/cubes
source .venv/bin/activate
python build_native.py
python main_bs_auto_hybrid.py --version
```

V6.2 requires native ABI 2. Rebuild the library even if V6.1 was already compiled. The archive contains no data directory or compiled library. It does not contain `known_bases.csv`; retain the seed file from your existing installation. No checkpoint conversion is required for version 3 checkpoints. Do not delete, reset, or alter saved cursors. Older checkpoint formats must first be upgraded using V6.

## Fresh installation on Linux

Install prerequisites (Debian/Ubuntu):

```bash
sudo apt update
sudo apt install -y python3 python3-venv g++ zip unzip tmux
mkdir -p ~/cubes
unzip ~/sums_of_three_cubes_cloud_v6_2.zip -d ~/cubes
cd ~/cubes
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python build_native.py
```

If available, copy your verified `known_bases.csv` into `~/cubes`. It is optional; omit `--known-solutions` if you do not have it. The native library is compiled for the current machine; use `python build_native.py --portable` for a generic build.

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
| `--block` | 65536 | Maximum prime-interval width (adaptive) |
| `--target-batch` | 8 | Maximum targets per task |
| `--checkpoint-blocks` | 10000 | Completed block checkpoint threshold |
| `--directory` | `data/` beside script | Research data location |

Checkpoints are also time-triggered (10-second threshold when the coordinator can service it); progress is reported approximately every 30 seconds. `--stages`, `--d-limit` and `--z-limit` are optional; an active stage exceeding new limits is not truncated. `--help` lists all options.

## Native limits and coverage

V6.2 supports the native C++ engine when D, Z and n are each at most 1,000,000,000,000. Its process-local prime table grows geometrically as needed to cover at least the exact floor square root of D (between 100,000 and 1,000,000); the cofactor table and root-cache cutoffs remain 100,000. Arithmetic remains bounded 128-bit, with exact Python verification. Outside these bounds the Python/Numba fallback remains available. The stage ENGINE line reports the selected engine for the remaining targets in each region and any fallback reason; native work may still call exact Python fallback routines for specific progressions.

D bounds `d = abs(x+y)` and Z bounds `abs(z)`. A new stage searches the new-D strip (Region A) and the expanded-Z strip (Region B). Both preserve previously completed rectangles and prime-factor cursors. Z does not decrease between stages. Guaranteed complete height is approximately `min(Z, 4.8473221*D)` at large bounds; it is not the maximum possible component height. A first-found solution is not necessarily minimal.

The progress percentage estimates completed or retired modulus/target work, not runtime or discovery probability. A tilde marks estimates; an asterisk marks incomplete historical stage statistics. A solved target is removed from further searching. Scheduler and dense-screening performance have not been redesigned in V6.2.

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
