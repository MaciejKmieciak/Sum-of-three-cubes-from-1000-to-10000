# Sums of three cubes · 1,001–10,000

[Explore the catalogue](https://maciejkmieciak.github.io/Sum-of-three-cubes-from-1000-to-10000/) · [Download solutions](https://maciejkmieciak.github.io/Sum-of-three-cubes-from-1000-to-10000/solutions.csv) · [Download search limits](https://maciejkmieciak.github.io/Sum-of-three-cubes-from-1000-to-10000/coverage.csv)

This project searches for integers $x$, $y$ and $z$, including negative values and zero, that satisfy

$$
x^3+y^3+z^3=n.
$$

The search engine covers $1{,}001 \le n \le 10{,}000$. The [interactive catalogue](https://maciejkmieciak.github.io/Sum-of-three-cubes-from-1000-to-10000/) also includes results for 1–1,000.

The project asks three questions about each integer. Does it have a representation? Can the coordinates be chosen with no common factor greater than one? How small can the largest absolute coordinate be?

## Progress

**V14.2 · 30 December 2026** · [6,876 of 7,000 admissible integers represented](https://maciejkmieciak.github.io/Sum-of-three-cubes-from-1000-to-10000/) **(98.23%)**

Every integer cube is congruent to 0, 1 or −1 modulo 9. A sum of three cubes therefore cannot be congruent to 4 or 5. This rules out 2,000 of the 9,000 integers in the search range.

| Project milestone | Integers |
|---|---:|
| Admissible | 7,000 |
| At least one verified representation | 6,876 |
| At least one primitive representation | 6,853 |
| Minimum height verified | 6,813 |
| Minimum primitive height verified | 6,698 |
| No representation in the project data | 124 |

These figures come from the supplied December 30 checkpoint. The categories overlap. The project stores 7,865 distinct triples in this range, counting permutations once. The catalogue may contain later results.

One example from this snapshot is a primitive representation of 6,540.

$$
6540 = (-20396613496003)^3 + 17682647909906^3 + 14352441555551^3
$$

Its height is 20,396,613,496,003. The search has excluded every representation through height 13,011,931,187,929. Whether a smaller triple exists between those heights remains open in the project data.

## Search modes

The **height** of a triple is $H=\max(|x|,|y|,|z|)$. A triple is **primitive** if $\gcd(|x|,|y|,|z|)=1$. A minimum is certified when a verified triple of height $H$ is known and every smaller height has been excluded in the relevant category.

| Mode | Goal | Targets in snapshot | When the queue empties |
|---|---|---:|---|
| `1` | Find a smaller representation or certify the best known overall height | 63 | Switch to mode 3 |
| `2` | Find a primitive triple where only nonprimitive triples are known | 23 | Switch to mode 3 |
| `3` | Find the first representation for an unresolved target | 124 | Stop |

Modes 1 and 2 share two targets in this snapshot. A nonprimitive triple can be the overall minimum. Mode 2 continues to seek a primitive triple in that case and stops searching that target once it finds one. It does not require the primitive triple to be minimal.

Mode 3 searches exactly those targets with no verified triple. After the first successful segment or calibration it records the discovery and leaves any unfinished stage available for mode 1 or 2. Mode 1 checks overall minimality. Mode 2 looks for a missing primitive representation. Spare workers can run mode 3 while mode 1 or 2 is active. After switching fully to mode 3, start mode 1 or 2 again to pick up newly eligible targets.

## Quick start

Use a little-endian Linux machine with Python 3.10 or later, a C++17 compiler and GMP. Python uses only the standard library. On Ubuntu or Debian, install the build dependencies and optional terminal multiplexer with

```bash
sudo apt update
sudo apt install -y python3 g++ libgmp-dev unzip tmux
```

Run the following commands in the directory containing `run.py`, `build.py` and `seed.gz`. The standalone search ZIP extracts to `cubes14/`. Build on the machine that will run the search because the compiler optimizes for its CPU.

```bash
python3 build.py
python3 manage.py status
```

If the directory already contains the campaign you want, try a short run. This performs real work and saves progress. For a fresh checkout without campaign data, [import or restore a backup](#backups-and-migration) first.

```bash
python3 run.py --mode 3 --workers 2 --seconds 60
```

For continuous operation choose **one** of the following commands.

```bash
# Certify overall minima
python3 run.py --mode 1 --workers 32

# Find missing primitive representations
python3 run.py --mode 2 --workers 32

# Continue unresolved targets
python3 run.py --mode 3 --workers 32
```

| Option | Default | Meaning |
|---|---|---|
| `--mode` | `3` | Starting queue |
| `--workers` | `1` | Maximum worker processes, one per active integer |
| `--seconds` | `0` | Runtime limit in seconds, with zero meaning no time limit |
| `--interval` | `30` | Seconds between progress reports and periodic checkpoints |
| `--data` | `data` | Campaign directory |

Run one search process per campaign directory. Press **Ctrl+C** and wait for `SAVED` before restarting. You can change the mode or worker count when resuming.

For a remote session, start `tmux new -s cubes` before launching the search. Detach with **Ctrl+B**, then **D**. Reconnect with `tmux attach -t cubes`.

## Reading the output

| Message | Meaning |
|---|---|
| `ASSIGN` | Target, stage type, estimated hit probability, CPU hours and scheduling score |
| `PROGRESS` | Elapsed time, mode, active workers, targets left and completed segments |
| `STAGE` | Completed rectangle and inclusive exclusions for overall and primitive solutions |
| `CERTIFIED MINIMUM` | The reported height is minimal. The run may have improved the previous best or confirmed it. |
| `PRIMITIVE` | A primitive representation was found in mode 2 |
| `DISCOVERY` | The search found a representation whose minimum remains unverified |
| `SAVED` | The checkpoint and CSV export have been written |

To check queue sizes while the search runs, use `python3 manage.py status`. After an orderly stop, inspect all recorded triples for a particular integer with

```bash
grep '^6540,' data/all_solutions.csv
```

The CSV includes height, primitive status, both minimum flags and a provisional flag. The provisional column is 1 while the overall minimum for that integer remains unverified. Every exported equation has been checked. To identify improvements, compare the lowest height per integer with an earlier export. Import coordinate columns as text in spreadsheets to preserve every digit.

## Backups and migration

Create a ZIP from the last saved checkpoint. For the most recent results, stop the search first. Use a new filename to retain earlier snapshots.

```bash
python3 manage.py backup --zip latest.zip
realpath latest.zip
```

**Restore a V14 or V14.1 backup** into an unused directory.

```bash
python3 manage.py restore --zip latest.zip --data restored
python3 manage.py status --data restored
python3 run.py --mode 3 --workers 32 --data restored
```

**Import a V13 backup** containing `data/state.v4` into an unused directory.

```bash
python3 manage.py import --zip older.zip --data live
python3 manage.py status --data live
python3 run.py --mode 3 --workers 32 --data live
```

Keep using the same `--data` argument for every command in that campaign, including backups. For example, use `python3 manage.py backup --data live --zip latest.zip` after the V13 import.

| File | Purpose |
|---|---|
| `data/campaign.v14` | Active checkpoint with triples, exclusions, timing samples and resumable search positions |
| `data/state.v4` | Immutable V13 base paired with the campaign |
| `data/all_solutions.csv` | Human-readable export, regenerated on shutdown or with `python3 manage.py export` while stopped |
| `seed.gz` | Numerical history required for imports and upgrades |

The backup contains both checkpoint files. Keep them together. Never run V13 against an active V14 data directory.

## How the search works

The Python scheduler distributes work across C++ search engines based on the Booker–Sutherland method. For a triple ordered by decreasing absolute coordinate, set $d=|x+y|$. Then $d$ divides $n-z^3$, so the engine can restrict the search to roots of

$$
z^3 \equiv n \pmod d.
$$

The engine enumerates moduli by largest prime factor, combines roots using the Chinese remainder theorem and applies modular filters before exact reconstruction. It uses specialized paths for several residue classes and for 9,847. Python verifies the resulting equations with arbitrary-precision integers.

### Scheduling

All modes prioritize estimated discoveries per CPU hour. The score combines conjectured solution density, remaining coverage, calibration measurements and observed stage costs. A higher score means a shorter estimated wait for a discovery. In mode 1 the score estimates the chance of finding a smaller triple. Certifying the existing one is also a successful outcome.

Calibration can take time on the first run. The program retains exact hits from calibration and saves timing samples. Only completed search work advances the coverage guarantee.

### Complete height and minimum verification

A rectangular stage bounds $d$ by $D$ and the smallest absolute coordinate by $Z$. The other two coordinates can exceed $Z$. A triple found early in a stage can also be taller than a triple found later.

For large fresh stages, the ratio approaches

$$
\frac{Z}{D} \approx \frac{1}{1-2^{-1/3}} \approx 4.847322.
$$

The engine chooses integer bounds using the exact coverage inequality. It records all distinct hits, finishes the required coverage and checks whether every height below the best triple has been excluded. Interrupted segments are retried. A progress percentage or a candidate's height alone cannot certify a minimum.

### Inherited V13 stages

Mode 3 gives unfinished V13 stages the first worker slots, ordered by discovery score. In the December 28 snapshot, 31 of 32 inherited stages already used an extended search region with $|z| \le \max(Z,195d)$. The primitive triple for 7,499 moves that target into mode 1. The outstanding extension and the original cursors are retained for resumption.

Once an inherited stage completes, subsequent stages use V14 geometry.

## Catalogue and website

The search runs independently of the website. To refresh the catalogue, transfer the backup ZIP to the machine with the **separate website builder**. Run these commands from the builder directory.

```bash
python3 build.py --backup latest.zip
python3 verify.py
```

Publish the generated `docs/` directory, including `.nojekyll`. The catalogue offers separate views for overall and primitive minima, remaining search intervals and [all recorded public triples](https://maciejkmieciak.github.io/Sum-of-three-cubes-from-1000-to-10000/triples.csv).

## Tests and limitations

After compiling the search engine, run

```bash
python3 test_discovery.py
```

These regression tests cover old discovery flags, native first hits, subsequent certification, calibration, spare workers and extension cursors. They use temporary data.

- An unresolved entry means the project has no verified triple for that integer. It may have a solution outside the searched region or in another source.
- Minimum certificates depend on the accuracy of the imported search records. The test suite does not independently replay historical searches.
- Native search bounds use signed 64-bit integers. The known representation for 4,632 exceeds this range in height. If the engine reaches its limit without finding a smaller triple, it stops without certifying that minimum.
- Modes 2 and 3 can run indefinitely if a required representation does not exist.

## Mathematical references

- Andrew R. Booker, [*Cracking the problem with 33*](https://arxiv.org/abs/1903.04284).
- Andrew R. Booker and Andrew V. Sutherland, [*On a question of Mordell*](https://arxiv.org/abs/2007.01209), especially Sections 2 and 4 on solution density and search geometry.
