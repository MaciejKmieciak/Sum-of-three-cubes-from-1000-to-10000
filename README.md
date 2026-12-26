# Sums of three cubes

A parallel Python and C++ search for integer solutions of

$$x^3 + y^3 + z^3 = n, \qquad 1001 \le n \le 10000.$$

Integer cubes are congruent to 0, 1 or −1 modulo 9. This rules out targets congruent to 4 or 5 and leaves 7,000 targets in the campaign. The program verifies each solution with exact integer arithmetic, tracks the region searched for each remaining target and saves progress as it runs.

**Before you start, check for campaign data.** This release continues an existing search. You need either a compatible `data/state.v4` or a trusted campaign backup ZIP. If your download contains only source code, ask the project maintainer for a current backup. The program cannot initialize a new campaign from an empty directory or a CSV file.

## 1. Build on Linux

Use a 64-bit little-endian Linux machine with Python 3.10 or later, a C++17 compiler and GMP. The commands below assume Ubuntu or Debian and a project directory named `~/cubes`. Substitute your actual directory throughout. Run the commands from the directory containing `run.py` and `build.py`.

```bash
sudo apt update
sudo apt install python3 python3-venv g++ libgmp-dev unzip tmux
cd ~/cubes
python3 -m venv .venv
source .venv/bin/activate
python build.py
```

No pip packages are required. The build produces `search.so` and `density`. It optimizes for the local CPU, so rebuild on each new machine. Keep the source files for future builds.

**The standard configuration is already in `bounds.json`.** All three profiles use `"ratio": "10"` and `"cone": 195`. All commands below use this file automatically.

## 2. Load the campaign

If `data/state.v4` is already present, skip directly to the status check below.

Otherwise, place the backup in your home directory as `campaign.zip`. It must contain `data/state.v4` and `bounds.json` at those exact paths. Restore creates `data/` and refuses to overwrite an existing directory. Leave any existing data intact and use a fresh installation if necessary.

```bash
unzip -t ~/campaign.zip
python manage.py restore --zip ~/campaign.zip
unzip -p ~/campaign.zip data/state.v4 | cmp - data/state.v4
```

A successful comparison prints nothing. Stop if it reports a difference. Restore saves the archived settings in `data/restored_bounds.json` and leaves the project's `bounds.json` in place. If the backup came from a campaign with custom limits, review those settings before starting. Copying an older configuration over the project default can disable the cone for future stages.

Check the campaign and the ten highest-ranked targets.

```bash
python manage.py status --top 10
```

The solved and unresolved counts should add up to 7,000. The program checks the saved equations and checkpoint structure. The history of completed work depends on the source of the checkpoint, so use a trusted backup.

## 3. Run a short search

```bash
python run.py --workers 2 --seconds 60
```

This does real work. The runner calibrates missing timing samples automatically. Wait for `SAVED` and the shell prompt. The next run continues from the saved checkpoint. You can change the worker count between runs.

## 4. Run continuously

Choose a worker count appropriate for the machine. Start with one worker per available CPU on a dedicated machine, or fewer if you share it. Run `nproc` to check the available CPU count. The example uses 32 workers.

For a remote machine, start a persistent terminal session.

```bash
tmux new -s cubes
```

Inside that session, run the following commands.

```bash
cd ~/cubes
source .venv/bin/activate
python run.py --workers 32
```

- **Disconnect and leave the search running** — press Ctrl+B, release both keys, then press D.
- **Reconnect** — run `tmux attach -t cubes`.
- **Stop safely** — press Ctrl+C once in the search terminal. Wait for `SAVED` and the shell prompt before shutting down the machine.
- **Resume** — run the same three commands again. No resume flag is needed.

Keep one active copy of a campaign. The directory lock prevents two writers in the same directory. Separate copies on different machines can repeat the same work and diverge.

## 5. Read the console

Progress appears at startup and approximately every 30 seconds during the search. An example report might include these lines.

```text
W24 n=9847 ~11.25% (current prime class: 17,43% 195/1119) D=2,684,354,560,000 Z=26,843,545,600,000
Next in queue: n=3211 D=1,342,177,280,000 Z=13,421,772,800,000
Discoveries this run (2):
1002 = 10^3 + 1^3 + 1^3
8016 = 20^3 + 2^3 + 2^3
```

| Field | Meaning |
| --- | --- |
| `W24 n=9847` | Worker 24 is searching for a representation of 9847. |
| `~11.25%` | Estimated coverage of the current rectangular stage. |
| `17,43% 195/1119` | The worker has completed 195 of 1,119 slices, covering 17.43% of the current prime class's rectangular z interval in this part of the stage. |
| `D` and `Z` | The stage's base bounds. The cone can extend beyond Z. |
| `Next in queue` | Highest-ranked eligible waiting target. The order can change as workers finish. |
| `Discoveries this run` | Verified solutions found since this invocation started, including solutions obtained by scaling. |

Classes associated with small primes can take a long time. If the stage percentage barely moves, watch the slice count. The last slice also includes any remaining cone work. Neither percentage measures elapsed CPU time. Shorter rows may show a compact prime label or just the current cursor.

`ASSIGN` shows the actual cone for the assigned stage. `SOLUTION` announces a verified equation. `COMPLETED` marks a finished stage for one target. The scheduler uses estimated discovery probability and CPU cost to decide what to run next. These estimates do not determine whether a candidate is mathematically valid.

## 6. Understand the search bounds

The three profiles in `bounds.json` are `9847` for that specific target, `pair` for other targets congruent to ±2 modulo 9, and `classic` for the rest. Under the standard settings, D normally doubles between stages and Z grows to 10 times D.

For a modulus $d = |x+y|$ with $1 \le d \le D$, the search uses the ceiling

$$|z| \le \max(Z,195d).$$

For example, when D is 1,000 and Z is 10,000, the ceiling is 10,000 at d = 50 and 195,000 at d = 1,000. The value 195 multiplies the individual modulus.

The checkpoint records the completed cone and the active stage's cone separately. A stage already in progress keeps its original bounds. Seeing `cone 0` after restoring an older campaign is expected until that target starts a new eligible stage. As bounds grow, the search skips previously covered intervals. Lowering the cone later can cause some work to repeat.

The extra region can yield solutions beyond the base rectangle. The conservative complete height in `priority.csv` uses completed rectangles only. It describes coverage in terms of $H=\max(|x|,|y|,|z|)$. Do not interpret the cone ceiling, the current Z or partial progress as a guarantee of complete coverage to that height.

## 7. Inspect results and back up

In a second terminal, you can inspect the live campaign and create a verified snapshot.

```bash
cd ~/cubes
source .venv/bin/activate
python manage.py status --top 20
python manage.py backup --zip results.zip
unzip -t results.zip
realpath results.zip
```

Use a new ZIP name for each backup. Download the file at the printed path and keep a copy off the machine. A live backup captures the latest saved checkpoint. For a final transfer, stop the search first and wait for `SAVED` before making the backup.

| File | Contents |
| --- | --- |
| `data/state.v4` | Authoritative checkpoint, including solutions, completed bounds and unfinished work. |
| `data/state.previous` | Previous distinct local checkpoint, available after a changed save. |
| `data/solutions.csv` | Verified triples sorted by target number. The last rows are the largest targets. |
| `data/unresolved.txt` | Remaining targets in scheduler order. |
| `data/priority.csv` | Bounds, cone settings, progress cursors, complete heights and forecasts. |
| `data/provenance.json` | Recorded campaign sources. |

The runner normally saves about every 10 seconds and after discoveries and stage completions. Leave checkpoint files untouched. To regenerate reports from a valid checkpoint while the runner is stopped, use `python manage.py export`.

## 8. Recover or move to another machine

After an unexpected interruption, first run `python manage.py status --top 10`. If the checkpoint validates, resume normally. Work after the last saved cursor may repeat.

If validation fails, preserve the directory. Restore the newest verified backup into a fresh directory. If no suitable backup is available and `data/state.previous` exists, try creating a recovery ZIP from it.

```bash
python manage.py backup --previous --zip previous.zip
```

To inspect that recovery ZIP without overwriting the original data, use a directory that does not already exist.

```bash
python manage.py restore --zip previous.zip --data recovered
python manage.py status --data recovered --top 10
```

Check the counts, bounds and latest discoveries before continuing. A previous checkpoint may predate recent solutions. If you choose the recovered campaign, use `--data recovered` on every subsequent command, including backups.

```bash
python run.py --data recovered --workers 32
```

To move machines, transfer the source and verified backup ZIP, build on the destination, then follow the restore and status steps above. Keep the original machine stopped and retain its data until you verify the new installation. A backup ZIP contains campaign data and settings. You also need the program source to rebuild.
