# Sums of Three Cubes — Cloud Edition V5

Parallel search for integer representations `x^3 + y^3 + z^3 = n`, including negative and zero components. Integers congruent to 4 or 5 modulo 9 are excluded. Search stops at the first verified representation for each target; it does not certify minimality.

## Setup

Requires Python 3.10+ and compatible NumPy, Numba and SymPy. On Ubuntu:

```bash
sudo apt update
sudo apt install -y python3 python3-venv tmux
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p data
tmux new -s cubes
```

Inside tmux, from the project directory:

```bash
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
set -o pipefail
python -u main_bs_auto_hybrid.py --directory data --workers 15 --known-solutions known_bases.csv 2>&1 | tee -a search.log
```

The example assumes 16 vCPUs. Adjust workers to available memory and CPU resources. Detach with Ctrl+B, then D; reconnect with `tmux attach -t cubes`. Stop with Ctrl+C and allow checkpoint saving before shutting down the VM. Restart with the same command after a reboot.

## Search algorithm

The search geometry is `1 <= |x+y| <= D` and `|z| <= Z`. Perfect cubes are handled separately. V5 enumerates primes with a segmented sieve and constructs admissible prime-power products in descending prime order, composing cube roots incrementally with CRT. Modulus 1 is assigned to a dedicated sentinel work unit. Empty local root sets prune entire branches. Bounded reusable cofactor tables accelerate large-prime work units. Prime powers, singular roots, the prime 3 and cube-divisible targets are handled without restricting the search to primitive or canonically ordered triples.

Short progressions use compiled overflow-safe modular screening for D and Z up to 10^15 and |n| <= 10^12. Longer progressions use a bounded dynamic CRT wheel and exact integer arithmetic. For positive cube-free targets congruent to 3 or 6 modulo 9, all three Booker–Sutherland cubic-character conditions are checked on their applicable domain. Every representation is verified by exact Python integer arithmetic. Prime enumeration uses a bounded segmented sieve through 10^12 and SymPy's prime iterator above that bound; the extreme range above 2^64 has not been independently certified or benchmarked.

## Search settings

Defaults: targets 1001–10000, initial D=10,000, Z=240,000, D doubling each stage, discovery-oriented Z/D=24. The ratio is configurable, never reduces a saved bound, and does not change an active stage. It is an experimentally informed heuristic, not a proven universal optimum. For complete-height-oriented search, use `--z-over-d 97/20` (4.85), or `--stage-policy coverage` for the conservative coverage policy.

| Option | Purpose |
|---|---|
| `--directory PATH` | Data directory (default: script directory) |
| `--workers N` | Worker processes (default: logical CPUs minus one, capped at 16) |
| `--n-min N`, `--n-max N` | Inclusive target range |
| `--d-max D`, `--z-max Z` | Initial/minimum stage bounds (Z derived from ratio by default) |
| `--growth N` | D growth factor, default 2 |
| `--z-growth N` | Z growth factor for fixed/coverage policies |
| `--stage-policy ratio`, `fixed`, `coverage` | Default ratio policy, independent growth, or coverage-preserving reduction |
| `--z-over-d R` | Ratio-policy Z/D, default 24; accepts decimal or fraction |
| `--stages N` | Stop after N completed stages in this run |
| `--d-limit D`, `--z-limit Z` | Maximum search bounds |
| `--block N` | Maximum width of a prime-index work unit, default 4096 |
| `--target-batch N` | Maximum targets grouped per task, default 8 |
| `--checkpoint-blocks N` | Completed block results per checkpoint, default 20 |
| `--known-solutions PATH` | Verified seed CSV; repeatable |

Explicit `--z-growth` selects fixed growth when no policy is named. See `python main_bs_auto_hybrid.py --help` for all options. Changing traversal or expansion policy can change the first representation found.

## Data, migration and restart

- `solutions.csv`: verified representations (`n,x,y,z`). Existing rows are not overwritten.
- `progress_bs_auto.json`: version 3 checkpoint.
- `unresolved.txt`: regenerated from current search state.

Stop the old program cleanly and back up the live data directory before updating. Keep the existing CSV and JSON together, with the same target range for an active stage. On first V5 startup, a valid version 2 checkpoint is automatically backed up with the CSV and unresolved list in a new `v2-backup-*` subdirectory. V5 then migrates the checkpoint to version 3. Version 3 is not readable by V4; rollback requires the version 2 backup (and may repeat V5 work).

An active stage keeps its original D and Z. For each unresolved n, its completed rectangle `(d,z)` and original committed d-prefixes `a,b` are frozen. Only the two remaining strips are enumerated: A = `a+1 <= d_new <= D`, `|z_new| <= Z`; B = `b+1 <= d_new <= d`, `z+1 <= |z_new| <= Z`. Each strip gets its own largest-prime-factor cursor (`pa` or `pb`, absent means zero); p=1 represents d=1. A prime-index interval owns precisely the moduli with largest prime factor in that interval, additionally restricted to the strip's d bounds. The two cursors advance only after complete ordered block results. When both strips finish, the completed rectangle advances and cursors are cleared. This preserves committed coverage without re-screening completed pairs; root generation can still construct intermediate products outside the strip.

The active stage is always resumed before applying new expansion settings. Do not edit the checkpoint to change its ratio or cursors. The CSV is synchronized before atomic checkpoint replacement. A hard shutdown may repeat uncommitted blocks. Download regular consistent backups; never run multiple coordinators against the same directory. A missing CSV with an existing checkpoint is an error.

## Console output and coverage

Timestamps use UTC. `Solved` is cumulative for the configured admissible target range; `Found this run` resets on restart. Progress is printed approximately every 30 seconds. `Prime-index slots remaining` counts integers in uncommitted prime-index intervals across targets and strips; it is not the number of primes, moduli, candidates or a time estimate.

Coverage is based only on common completed rectangles. Guaranteed complete height means the search covers existence of representations up to that maximum absolute component. The separate component upper bound is not a completeness guarantee. Choosing Z/D above approximately 4.847 increases reach for skewed solutions but does not increase the complete-height guarantee at fixed D.

## Cube scaling

An existing or newly discovered representation of m supplies a verified representation of g^3*m for unresolved targets. `--known-solutions PATH` accepts a verified four-column CSV, including bases outside the configured range. The bundled `known_bases.csv` is a small optional collection of exact triples, not a complete database. Sources include Booker–Sutherland, archival Jahnel data and a public sums-of-three-cubes collection. Imported/scaled representations are identified in console logs; the four-column CSV does not retain provenance. The search does not create additional jobs outside the configured target range.

## Tests

```bash
python -m unittest -v
```

Reference: A. R. Booker and A. V. Sutherland, [On a question of Mordell](https://arxiv.org/abs/2007.01209), especially Sections 3.1 and 4. V5 adapts largest-prime-factor enumeration to a generalized rectangular search; it is not a complete port of the paper's native C implementation.
