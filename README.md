# Sums of Three Cubes

Finds integer representations `x^3 + y^3 + z^3 = n` using a parallel, simplified Booker–Sutherland search. Negative and zero components are allowed. Integers congruent to 4 or 5 modulo 9 are excluded. The search stops at the first verified representation for each target; it does not certify minimality.

## Setup

Requires Python 3.10+ and compatible versions of NumPy, Numba and SymPy. On Ubuntu:

```bash
sudo apt update
sudo apt install -y python3 python3-venv tmux
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Run from the project directory. Example for an eight-vCPU cloud VM:

```bash
mkdir -p data
tmux new -s cubes
```

Inside tmux:

```bash
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
set -o pipefail
python -u main_bs_auto_hybrid.py --directory data --workers 7 2>&1 | tee -a search.log
```

Detach with Ctrl+B, then D. Reconnect with `tmux attach -t cubes`. Stop the search with Ctrl+C and allow it to save before stopping the VM. After a VM restart, launch the same command again. tmux does not survive a reboot.

## Search settings

Defaults: targets 1001–10000, initial D=10,000 and Z=100,000, both doubling each stage. The program searches `1 <= |x+y| <= D` and `|z| <= Z`, handles perfect cubes separately, and does not repeat fully checkpointed regions. It uses segmented factorization, specialized modular cube roots, CRT, exact congruence filters, batched workers and compiled Numba screening with arbitrary-precision arithmetic where needed.

| Option | Purpose |
|---|---|
| `--directory PATH` | Data directory (default: script directory) |
| `--workers N` | Worker processes (default: logical CPUs minus one, capped at 16) |
| `--n-min N`, `--n-max N` | Inclusive target range |
| `--d-max D`, `--z-max Z` | Initial/minimum stage bounds |
| `--growth N`, `--z-growth N` | Growth factors (default: 2; Z follows D unless specified) |
| `--stages N` | Stop after N completed stages in this run |
| `--d-limit D`, `--z-limit Z` | Maximum search bounds |
| `--stage-policy coverage` | Optional smaller Z preserving the complete-height bound; fixed growth is default |

See `python main_bs_auto_hybrid.py --help` for advanced scheduling and checkpoint settings. Changing the expansion policy can change which representations are found first.

## Data and resuming

- `solutions.csv`: verified representations (`n,x,y,z`).
- `progress_bs_auto.json`: version 2 checkpoint, including partially completed stages.
- `unresolved.txt`: current unresolved targets; regenerated from the search state.

To transfer existing progress, stop the original program, back up the files, and copy the CSV and JSON together into `data/` before launching. Use the same target range for an active stage. Only these English filenames and version 2 checkpoints are supported. Do not run multiple instances against the same directory.

The CSV is synchronized before checkpoint replacement. A hard shutdown may repeat uncommitted blocks. Download regular backups of both files; stop the program before copying them for a consistent backup. A missing CSV with an existing checkpoint is an error, not a fresh search.

## Console output

All timestamps use UTC. `Solved` is cumulative for the configured admissible target range, including loaded results. `Found this run` resets only on process restart, not on each stage. Progress is printed approximately every 30 seconds during active searching, independently of checkpoint writes. `Stage pairs remaining` counts modulus-target pairs still needed in the current stage, not candidate values or estimated runtime; it can drop when a target is solved.

Coverage is based on completed common search rectangles only. Guaranteed complete height means every possible representation up to that maximum absolute component has been covered for the purpose of finding a solution. The separate component upper bound is not a completeness guarantee.

## Tests

```bash
python -m unittest -v test_search
```

Reference: A. R. Booker and A. V. Sutherland, [On a question of Mordell](https://arxiv.org/abs/2007.01209).
