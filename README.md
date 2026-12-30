# Sums of three cubes · V16.3

[Explore the catalogue](https://maciejkmieciak.github.io/Sum-of-three-cubes-from-1000-to-10000/) · [Project on GitHub](https://github.com/MaciejKmieciak/Sum-of-three-cubes-from-1000-to-10000/)

Which integers can be written as $x^3+y^3+z^3=n$? How small can the coordinates be, and what other triples exist?

This CPU search covers **1,001 through 10,000**. Cubes have residues 0, 1 or −1 modulo 9. That rules out sums congruent to 4 or 5 and leaves **7,000 targets**. Coordinates can be negative or zero. Permutations count once. The public website also covers 1 through 1,000.

The **height** of a triple is $H=\max(|x|,|y|,|z|)$. A triple is **primitive** if the greatest common divisor of its coordinates is 1. A verified equation establishes existence. To certify a minimum we must also exclude every smaller height in the relevant category.

## Start here

Use little-endian Linux, Python 3.10 or later, a C++17 compiler and GMP. Python uses only the standard library. On Debian or Ubuntu, install the dependencies and unpack the release in a new directory.

```bash
sudo apt update
sudo apt install -y python3 g++ libgmp-dev unzip tmux
unzip cubes16.3.zip
cd cubes16.3
python3 build.py
```

Build on the machine that will run the search. V16 requires the new native library. Choose **one** of the following ways to initialize the campaign.

### Continue a V14, V15 or V16 search

Stop the old runner with **Ctrl+C** and wait for `SAVED`. In the old directory, create a final backup with a new filename.

```bash
python3 manage.py backup --zip "$HOME/before-v16.3.zip"
```

If you used a custom data directory, include its `--data` option in that command. Back in the new `cubes16.3` directory, restore the backup.

```bash
python3 manage.py restore --zip "$HOME/before-v16.3.zip"
python3 manage.py status
```

Keep the old directory and backup. Restore refuses to replace an existing campaign. The included snapshot is for new users. Restoring it in place of a newer backup would lose later work.

### Start from the included snapshot

```bash
python3 manage.py restore --zip snapshot.zip
python3 manage.py status
```

The bundled 30 December 2026 checkpoint contains 334,429,416 completed segments. Standard totals include 84,165 representations in the search range and 17,013 below it, for a combined 101,178. A further 19 minimum witnesses are stored separately in the same ledger for the 11 perfect cubes. There are 124 unresolved search targets.

### Twice a cube

For $n=2k^3$ from 1 to 10,000, check all three unordered coordinate pairs. If a pair sums to $2k$, retain only positive integer multiples of $(1,1,0)$, $(7,-6,1)$ and $(11,7,-6)$, representing 2, 128 and 1458 respectively. This leaves 22 rows across the whole catalogue. The rule includes rational parameters giving integral coordinates. All other representations of these targets remain eligible.

V16.1 and later apply this rule on load before propagation, during native search, and when merging or scaling hits. Restore writes the cleaned ledger and regenerated CSV files to a fresh directory. Status is read-only. Backups include the cleaned ledger. Search bounds and unfinished jobs are preserved. Keep your original backup for access to omitted triples. Use the updated website builder to filter historical sources as well.

## How solutions travel between integers

V16 checks the entire ledger when it opens a checkpoint. During a run, the coordinator processes each new triple as soon as its worker returns a result. It divides the coordinates by their full gcd $g$ and divides the target by $g^3$. It then generates every positive integer multiple of that primitive triple whose target is at most 10,000. Each candidate passes an exact equation and exclusion check before storage.

For example, $(12,-6,0)$ solves 1,512. Its primitive form $(2,-1,0)$ solves 7. The program also records $(6,-3,0)$ for 189, $(8,-4,0)$ for 448 and $(22,-11,0)$ for 9,317, among others. This includes scale factors that do not divide the original gcd.

- Only 1,001–10,000 receive worker assignments. All 7,778 admissible targets from 1 through 10,000 can supply or receive triples.
- Queued work is reconsidered immediately. A busy target keeps its cursor and merges arrivals at the end of its worker slice. A first hit can remove mode 3 work, a primitive hit can satisfy mode 2, and a shorter witness can reduce a future mode 1 goal.
- Scaling supplies witnesses only. It never advances an exclusion, completes a rectangle or skips a mode 4 stage. A witness can certify a minimum if existing exclusions already cover every smaller height.
- The coordinator labels propagated discoveries with the source integer. It reports separate counts for the main range, the smaller archive and their combined total.
- The separate website builder checks V16 backups for missing reductions and multiples. It continues to merge independent website sources. Those external files do not feed the running search.

## Choose a search

| Start | First priority | Fallback order |
|---|---|---|
| 1 | Certify the smallest overall height for represented targets | 3 → 4 |
| 2 | Find a primitive triple where only nonprimitive ones are known | 3 → 4 |
| 3 (default) | Find a first triple for each unresolved target | 4 |
| 4 | Catalogue representations for 6,989 targets outside the 11 perfect cubes | Continue to increasing heights |

For a short run that saves real progress, use

```bash
python3 run.py --mode 4 --workers 2 --seconds 60
```

For continuous operation choose one command. Adjust the worker count to your CPU allocation.

```bash
python3 run.py --mode 1 --workers 32
python3 run.py --mode 2 --workers 32
python3 run.py --mode 3 --workers 32
python3 run.py --mode 4 --workers 32
```

Each worker owns one integer at a time. With 32 workers, 23 mode 2 targets and at least nine unresolved targets, the initial split is 23 in mode 2 and nine in mode 3. With only two unresolved targets, the remaining seven workers start mode 4 immediately. An integer can qualify for several modes but has a single owner and a shared search cursor. Counts by mode overlap.

Workers reconsider priorities between slices. A discovery in mode 3 can return to a higher queue while that queue remains active. After a full transition the runner moves forward only. Restart in the earlier mode to prioritize it again. A target with no solution may keep a worker in mode 2 or 3 indefinitely. Start directly in mode 4 for the entire catalogue.

### How mode 4 advances

Fresh targets start at height 100,000. Subsequent milestones double. V16 gives priority to the lowest outstanding milestone, then to unfinished stages and estimated yield per CPU time. A worker resumes an existing stage at its original bounds even if those bounds exceed the current milestone. Free workers may advance other targets while slower searches finish. The scheduler uses a heap and skips a separate calibration pass over the 6,989 catalogue targets.

Every completed segment retains its distinct verified hits, including primitive, nonprimitive, taller and tied solutions. Finding a triple never ends a mode 4 stage. Exhaustiveness applies through each target’s completed height. There is no finite claim of completeness over unbounded integers.

### Perfect cubes

The 11 cubes from 11³ through 21³ retain only triples attaining the overall minimum or the primitive minimum. Each eligible tie counts once. Among cancelling pairs only (k,0,0) and (k,1,−1) are eligible, and each must qualify by height. The ten smaller cubes remain in the ordinary archive.

On load, exact enumeration through height k settles both minima because these two witnesses have height k. Migration first preserves eligible reductions to the small archive. The runner writes the cleaned ledger and regenerated CSV files under the campaign lock before dispatching workers. Restore and backup also apply this rule. Status leaves files untouched. Propagation cannot restore discarded triples. The immutable state.v4 base is preserved for compatibility. The active campaign.v14 ledger is authoritative.

Mode 4 skips the 11 cubes, including fallback assignments. Existing rectangle bounds and pending cursors stay intact. The separate count shows the 19 retained witnesses. CSV files mark these targets with minima_only = 1.

### In-place update from V16.2

Stop the runner and wait for SAVED. Keep a backup made with V16.2 to preserve the old triples. In the V16.2 directory with the release ZIP present, run the following commands. The native engine is unchanged.

```bash
python3 manage.py backup --zip before-cleanup.zip
unzip -jo cubes16.3.zip cubes16.3/campaign.py cubes16.3/run.py cubes16.3/README.md
python3 run.py --mode 4 --workers 32
```

## Monitor and resume

Every 30 seconds the coordinator reports the worker split, outstanding targets, completed segments, both representation totals and the five latest new triples. Times are UTC and reflect receipt by the coordinator. Recent history survives restarts. V15 history is preserved. Backfilling older results does not create fictitious discovery timestamps. A batch can contain several triples for one integer.

Each worker line shows the target, mode, stage goal $(D,Z)$, next prime cursor and estimated percentage of stage time. Small primes can dominate the runtime. The estimate combines a smooth-number approximation, prime range, small-divisor costs, partial slices, extension work and measured timings. Short stages can finish in one call, so their live estimates use comparable dispatch times when available. Estimates can change and never establish coverage. Calibration is reported separately. Mode 4 omits individual assignment and completion lines to keep the log readable.

| Option | Default | Purpose |
|---|---|---|
| `--workers` | 1 | Maximum worker processes |
| `--seconds` | 0 | Run until stopped, or set a positive time limit in seconds |
| `--interval` | 30 | Seconds between reports and checkpoint writes |
| `--data` | `data` | Campaign directory for the runner and management commands |

Press **Ctrl+C** once and wait for `SAVED`. A partial native segment can be retried. After a crash, work since the last durable checkpoint may need repeating. Restart with any mode or worker count. Use one runner per directory. The lock file is created automatically. For remote runs, start `tmux new -s cubes`, detach with **Ctrl+B**, then **D**, and reconnect with `tmux attach -t cubes`.

## Backups and exports

```bash
python3 manage.py status
python3 manage.py backup --zip latest.zip
python3 manage.py restore --zip latest.zip --data restored
python3 manage.py export --data restored
```

Backup reads the latest committed checkpoint and can run during a search. Stop the runner for a final backup or to export its active directory. For a V13-only backup use `python3 manage.py import --zip old.zip --data imported`. Keep using the selected `--data` path on subsequent commands.

| File | Contents |
|---|---|
| `data/campaign.v14` | Active checksummed ledger, cursors, timing history and recent events. The filename and schema are retained for compatibility. |
| `data/state.v4` | Immutable base paired with the ledger by its digest |
| `data/all_solutions.csv` | Exact signed coordinates, heights, primitive and minimum flags, and cube-family labels |
| `data/small_solutions.csv` | Historical and propagated triples for 1–1,000, in the same format as the main export |
| `data/catalogue.csv` | Completed rectangle, guaranteed height and stored count for each target |
| `seed.gz` | Historical data for imports |

Restore, export and clean shutdown regenerate the CSV files. Keep large coordinates as text when opening CSVs in a spreadsheet. The two checkpoint files belong together. Avoid older writers on upgraded data because they can reintroduce cancelling pairs. The website builder runs separately. Apply the V16 builder patch before merging newer backups with historical sources.

## Mathematics and limits

Order coordinates by decreasing absolute value. With $d=|x+y|>0$, the equation implies $z^3\equiv n\pmod d$. Generic targets now use the shared cofactor tables and packed residue masks, including a separate stride-one path for multiples of three. The engine enumerates moduli by largest prime factor, combines roots by the Chinese remainder theorem, filters impossible residues and reconstructs candidates exactly. Python independently checks each returned equation with arbitrary-precision integers.

A rectangle bounds $d\le D$ and $|z|\le Z$. The other two coordinates can be much larger. The program uses an integer coverage inequality to compute the guaranteed complete height. For large fresh stages, $Z/D$ approaches 4.847322. Existing V13 cone extensions and backfill positions are resumed. Only the rectangular core contributes to the conservative height guarantee. Reports may contain verified triples far above it.

Coverage relies on the imported search history. Stored coordinates have arbitrary precision, while native search bounds are limited to signed 64-bit integers. Large known triples can exceed those bounds. A mode 1 search cannot certify such a height by exceeding the native limit.

### Further reading

- Andrew R. Booker, [*Cracking the problem with 33*](https://arxiv.org/abs/1903.04284).
- Andrew R. Booker and Andrew V. Sutherland, [*On a question of Mordell*](https://arxiv.org/abs/2007.01209).
