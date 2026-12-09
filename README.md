# Computational Number Theory Project: Sums of Three Cubes

## 1. Project overview

I am developing a high-performance computational number theory program for finding integer solutions to the Diophantine equation

\[
x^3+y^3+z^3=n,\qquad x,y,z\in\mathbb Z.
\]

The primary objective is to systematically investigate consecutive positive integers above 1000, initially in the range

\[
1001\leq n\leq10000.
\]

Negative and zero values of the variables are allowed.

Since every integer cube is congruent to −1, 0, or 1 modulo 9, numbers satisfying

\[
n\equiv4,5\pmod9
\]

are excluded automatically.

The Heath-Brown conjecture predicts infinitely many representations for every admissible integer, but no general proof is known.

The long-term objectives of this project are:

- Find representations for as many admissible integers as possible.
- Investigate previously unexplored or poorly documented cases above 1000.
- Build a reusable database of verified representations.
- Find multiple distinct representations of individual integers.
- Find and mathematically certify minimal representations.
- Investigate the distribution and computational difficulty of solutions.
- Eventually approach the performance of specialized research-grade implementations.

## 2. Current implementation

The latest version of the program is:

`main_bs_auto_hybrid.py`

It is written in Python and uses:

- NumPy
- Numba
- SymPy
- multiprocessing
- concurrent.futures.ProcessPoolExecutor
- Python arbitrary-precision integers

The program is intended to run continuously on a Windows computer. Previous versions were tested under Linux using the multiprocessing `spawn` mechanism, which is also used on Windows.

The program has evolved through several implementations:

| Version | Main improvement |
|---|---|
| `main.py` | Initial search using binary search over cubes |
| Multiprocessing version | Parallel CPU execution |
| `main_numba.py` | Numba compilation and two-pointer search |
| `main_booker_sutherland.py` | Modular Diophantine search |
| `main_bs_auto.py` | Automatic expansion without repeating completed search regions |
| `main_bs_auto_hybrid.py` (previous) | Hybrid arbitrary-precision arithmetic and mathematical coverage reporting |
| `main_bs_auto_hybrid.py` (previous) | Cached segmented factorization and reusable CRT plans |
| `main_bs_auto_hybrid.py` (current) | Specialized exact prime-power cube roots |

The latest version should be treated as the starting point for further development.

The current actual search progress and number of unresolved integers depend on the local CSV and JSON files. They are not specified in this summary.

## 3. Mathematical algorithm

The current implementation uses a simplified, generalized version of the Booker–Sutherland method.

Reference:

Andrew R. Booker and Andrew V. Sutherland, *On a question of Mordell* (2021).

https://arxiv.org/abs/2007.01209

Original research implementation:

https://github.com/AndrewVSutherland/SumsOfThreeCubes

Our Python implementation is inspired by the mathematical method, but it does not yet reproduce all optimizations of the original research code.

Starting from

\[
x^3+y^3+z^3=n,
\]

define

\[
s=x+y,\qquad d=|s|.
\]

Using the identity

\[
x^3+y^3=(x+y)(x^2-xy+y^2),
\]

we obtain

\[
z^3\equiv n\pmod d.
\]

For each positive integer \(d\), the program finds all modular cube roots

\[
r^3\equiv n\pmod d.
\]

Candidate values of \(z\) are then generated from arithmetic progressions

\[
z=r+kd,\qquad k\in\mathbb Z.
\]

Let

\[
A=n-z^3.
\]

For \(d>0\), define

\[
Q=\frac{4|A|-d^3}{3d}.
\]

A valid solution requires:

- \(A\neq0\);
- \(Q\) to be an integer;
- \(Q\geq0\);
- \(Q\) to be a perfect square;
- the reconstructed values of \(x\) and \(y\) to have integer parity.

If

\[
t=\sqrt Q
\]

and

\[
s=\operatorname{sgn}(A)d,
\]

then

\[
x=\frac{s+t}{2},
\qquad
y=\frac{s-t}{2}.
\]

Every reconstructed representation must be verified using exact integer arithmetic:

\[
x^3+y^3+z^3=n.
\]

The case \(d=0\) is handled separately, since it implies

\[
x=-y,\qquad z^3=n.
\]

The current program uses the trivial representation \((0,0,z)\) for such integers.

## 4. Search parameters and automatic expansion

The program searches rectangular regions in the parameter space

\[
1\leq d\leq D,\qquad |z|\leq Z.
\]

Default starting parameters:

| Parameter | Default value |
|---|---:|
| N_MIN | 1001 |
| N_MAX | 10000 |
| D_MAX | 10000 |
| Z_MAX | 100000 |
| D growth factor | 2 |
| Z growth factor | 2 |
| SPF_LIMIT | 100000000 (legacy limit; segmented prime-sieve ceiling capped at 1000000) |
| Factorization backend | segmented |
| Cube-root backend | specialized |
| Search engine | optimized |
| Target batch (maximum) | 8 |
| Stage policy | fixed |
| Factorization segment size | 1024 |
| Cached segments per worker | 16 |
| Block size | 250 |
| Checkpoint frequency | 20 blocks |
| Candidate batch size | 100000 |

The default number of worker processes is the number of logical CPU cores minus one, capped at 16.

The starting ratio is

\[
\frac ZD=10.
\]

The default search schedule is:

| Stage | D | Z |
|---:|---:|---:|
| 1 | 10000 | 100000 |
| 2 | 20000 | 200000 |
| 3 | 40000 | 400000 |
| 4 | 80000 | 800000 |
| 5 | 160000 | 1600000 |
| 6 | 320000 | 3200000 |
| 7 | 640000 | 6400000 |
| 8 | 1280000 | 12800000 |
| 9 | 2560000 | 25600000 |
| 10 | 5120000 | 51200000 |

The search continues automatically until all target integers have a representation, a configured limit is reached, or the user interrupts the program.

The ratio \(Z/D=10\) is an experimental default, not a proven optimal ratio. The original Booker–Sutherland research suggests that substantially larger ratios can be beneficial at large search bounds.

## 5. Avoiding repeated computations

One of the most important existing features is incremental search expansion.

Suppose that the rectangle

\[
1\leq d\leq D_0,\qquad |z|\leq Z_0
\]

has already been searched.

When expanding to \(D_1,Z_1\), the current implementation searches two disjoint regions.

Region A:

\[
D_0<d\leq D_1,\qquad |z|\leq Z_1.
\]

Region B:

\[
1\leq d\leq D_0,\qquad Z_0<|z|\leq Z_1.
\]

This covers the newly added region without repeating the previous rectangle.

Search progress is tracked individually for each unresolved integer.

Interrupted or completed-but-not-checkpointed blocks may need to be repeated, but fully checkpointed regions should not be searched again.

Preserving this property is a major requirement for future versions.

## 6. Current arithmetic optimizations

The program originally used signed 64-bit integers in compiled Numba functions.

However, expressions involving \(z^3\) and the discriminant eventually exceed the range

\[
-2^{63}\leq v\leq2^{63}-1.
\]

The conservative safety check used by the current implementation is

\[
4(|n|+Z^3)+D^2\leq2^{63}-1.
\]

For the usual search parameters, the direct int64 path becomes unavailable at approximately

\[
Z\approx1.32\times10^6.
\]

The latest implementation solves this problem using hybrid modular arithmetic.

### Hybrid arithmetic

Define

\[
w(k)=\frac{n-(z_0+kd)^3}{d}.
\]

For a valid modular cube-root progression, this is always an integer.

Instead of computing its full arbitrary-precision value for every candidate, the program evaluates its residues using finite differences of a cubic polynomial.

Numba checks quadratic residue conditions modulo

\[
11,\ 17,\ 19,\ 23,\ 31,\ 63,\ 64,\ 65.
\]

It also checks divisibility and parity conditions.

Only candidates surviving the modular filters are passed to exact Python integer arithmetic and `math.isqrt()`.

This allows the expensive candidate-screening loop to remain compiled even when the actual values of \(d,z,x,y\) exceed int64.

A previous isolated benchmark reported approximately 58× acceleration for the large-integer candidate-screening loop. This was not an end-to-end benchmark and should not be interpreted as a 58× acceleration of the entire application.

The hybrid approach removes the principal arithmetic overflow limitation, but it does not remove practical restrictions caused by computation time, memory, factorization, and the number of candidates.

## 7. Modular cube roots and factorization

The program factors each modulus into prime powers,

\[
d=\prod_i p_i^{e_i},
\]

then computes modular cube roots and combines them using the Chinese Remainder Theorem (CRT).

### Default backend: cached segmented factorization

The previous implementation decomposed the same modulus repeatedly for different target integers, and allocated a full SPF array in every worker. The new implementation exploits the existing scheduling order (blocks of d, then target integers):

1. Divide the positive moduli into aligned segments of 1,024 consecutive integers.
2. Generate primes lazily using the Numba-compiled smallest-prime-factor sieve, up to the square root of the segment endpoint or the configured ceiling.
3. For each small prime, strip all its powers from the multiples in the segment. If the sieve reached the square root of the endpoint, every remaining factor greater than one is prime. Otherwise, use SymPy factorization for residuals that cannot be certified prime by trial division.
4. Construct CRT plans containing the prime, prime power, preceding partial modulus, and modular inverse. These plans depend only on d, not on n.
5. Keep up to 16 segments (16,384 modulus plans) in a per-worker LRU cache. Reuse plans across target integers and compatible jobs, discarding the least-recently-used segments when necessary. Each worker has its own cache; no cross-process sharing is claimed.

For segments extending beyond 10^12, the implementation instead factors individual moduli on demand with SymPy and caches their CRT plans (up to 16,384). This avoids eagerly factoring 1,024 potentially difficult neighbors at extreme bounds. All segment and CRT arithmetic uses Python integers.

The `--spf-limit` parameter is retained. In segmented mode it sets the maximum prime-sieve index, subject to a hard ceiling of 1,000,000. Its default of 100,000,000 therefore does not allocate the old full SPF array. At that hard ceiling the temporary int32 SPF array is about 4 MB, excluding other temporary arrays, the prime list, cached CRT plans, root caches, and the Python runtime. In normal searches the prime sieve is much smaller and grows only as needed. For example, segments through D=10,000 require primes only through 101 (the last aligned segment ends at 10,240); the implementation may allocate a slightly larger sieve due to geometric growth.

This optimization does not change candidate enumeration or the mathematical search regions. Both candidate-screening paths, exact verification, and cached prime-power cube roots are retained.

### Default cube-root backend: specialized exact arithmetic

The specialized solver replaces the previous `nthroot_mod()` calls. For a prime power `q = p**e`, it returns all residues in ascending order, matching the previous local-root ordering. This preserves first-solution selection when the factorization order is unchanged.

- **Units, p = 2 mod 3:** cubing is bijective on the unit group. Compute the unique root by raising `a` to the inverse of 3 modulo Euler's totient `q - q//p`. Cache this modulus-dependent exponent.
- **Units, p = 1 mod 3:** reject cubic nonresidues using `pow(a, (p-1)//3, p)`. Write `p-1 = 3**s * t` with `gcd(t,3)=1`. Find a cubic nonresidue and raise it to `t` to obtain a generator `g` of the subgroup of order `3**s`. Cache the generator, its cube roots of unity and the inverse of 3 modulo `t`. With `u = 3**(-1) mod t`, the provisional root `r = a**u mod p` has a correction `b = a / r**3` in the 3-primary subgroup. For cubic residues `b = g**j` with `3 | j`. Recover `j` one ternary digit at a time by exponentiation and subgroup cancellation; multiply `r` by `g**(j//3)`. For `s=1` the correction is trivial. Multiply by the three cube roots of unity to get every root modulo `p`. Lift each root to `p**e` using ordinary Hensel lifting, since `3*r**2` is invertible modulo `p`.
- **Units, p = 3:** modulo 3 there is one root. For `e>=2`, a unit is a cube precisely when it is congruent to 1 or -1 modulo 9. Start with `r=1` or `2`; if `r**3 = a mod 3**k`, adjust `r` by `digit * 3**(k-1)` to satisfy the congruence modulo `3**(k+1)`, where `digit = ((a-r**3)//3**k) mod 3`. The final three roots differ by multiples of `3**(e-1)`.
- **Singular cases:** for `a=0`, all roots are multiples of `p**ceil(e/3)`. Otherwise, write `a = p**v * unit`. If `v` is not divisible by 3, there are no roots. If `v=3*k`, solve the unit congruence modulo `p**(e-v)`; each unit root yields `p**(2*k)` roots modulo the original modulus by scaling and lifting.

The specialized path uses exact Python integers throughout and requires no factorization of `p-1` beyond stripping powers of 3. It caches up to 32,768 prime subgroup plans and 32,768 inverse exponents per worker, in addition to the existing 100,000-entry root-result cache. These are entry-count limits, not strict byte limits; very large singular root sets may still consume considerable memory. Finding a cubic nonresidue uses deterministic trial of successive integers, with a cached result; pathological search costs are possible.

Use `--cube-roots reference` to select the previous SymPy-based solver independently of the factorization backend. SymPy remains installed for reference comparisons and residual modulus factorization. The specialized solver introduces no new mathematical magnitude limit, no probabilistic rejection, no floating-point arithmetic, and no new checkpoint fields.

### Original backend and memory comparison

Use `--factorization legacy` to select the original factorization algorithm, including the full per-worker SPF array and individual `factorint()` fallback beyond its limit. In legacy mode, `--spf-limit` retains its original meaning and default of 100 million.

| Workers | Legacy SPF arrays alone (default limit) |
|---:|---:|
| 1 | 400 MB |
| 3 | 1.2 GB |
| 8 | 3.2 GB |
| 16 | 6.4 GB |

These are theoretical decimal-byte estimates for the old int32 arrays, not total process memory. The segmented backend eliminates these large arrays but still uses memory for bounded caches and other data structures.

### Measured performance and limitations

See `BENCHMARKS.md` for both the current cube-root benchmarks and historical segmented-factorization comparisons. On 102,400 pairs per trial, the specialized solver with unchanged segmented factorization achieved median speedups of 2.61x near d=100,000 and 4.41x near d=10,000,000. These are modular-root benchmarks, not whole-search throughput estimates. A separate two-worker expansion to D=100,000 and Z=1,000,000 reduced wall time from 8.392 s to 6.971 s (1.20x); small runs showed little change. Run `python benchmark_cube_roots.py --profile` for the new comparison, `python benchmark_optimization.py --profile` for the historical factorization comparison (both backends use reference roots), and `python -m unittest -v test_cube_roots test_optimization test_advanced test_integration` for regression tests.

The new backend favors repeated processing of the same d values for many target integers. A sparse or single-target search may see less benefit, or incur extra segment preparation overhead. A full production search has not been benchmarked. Factorization and root calculation can still become expensive at large moduli. The ordering of modular roots can differ from the legacy SymPy factorization order beyond the old SPF limit, so a first representation may differ while remaining valid. Minimality certification is not introduced by this change.

## 8. Multiprocessing architecture

The program uses `ProcessPoolExecutor` with the multiprocessing `spawn` context.

Search jobs contain:

- Target integer \(n\).
- Search region identifier.
- Starting and ending values of \(d\).
- Minimum and maximum absolute values of \(z\).

Workers perform the mathematical calculations.

The main process is responsible for:

- Verifying and recording solutions.
- Managing pending jobs.
- Updating checkpoints.
- Printing progress.
- Writing CSV and JSON files.
- Handling graceful shutdown.

The number of outstanding jobs is bounded.

Results are consumed in submission order to preserve contiguous checkpoint coverage.

Future improvements should retain Windows compatibility and avoid concurrent writes to result files.

## 9. Mathematical search coverage

The program automatically distinguishes between two different measures of search progress.

### Guaranteed complete search bound

Define the height of a representation as

\[
H(x,y,z)=\max(|x|,|y|,|z|).
\]

The guaranteed complete search bound \(B_{\text{full}}\) means that, for an unresolved integer, every possible representation with

\[
H(x,y,z)\leq B_{\text{full}}
\]

has been covered by the search, up to permutation and the separately handled \(d=0\) case.

For sufficiently large \(D\) relative to \(n\),

\[
B_{\text{full}}\approx
\min\left(Z,\frac{D}{1-2^{-1/3}}\right).
\]

Since

\[
\frac1{1-2^{-1/3}}
\approx4.8473221,
\]

we have the useful approximation

\[
B_{\text{full}}\approx\min(Z,4.8473221D).
\]

The actual program computes a conservative, exact integer bound rather than relying on this approximation.

For a suitable sufficiently large \(D\), the calculation uses the inequality

\[
B^3-2(B-D-1)^3>|n|
\]

when \(B>D\), together with the necessary assumptions of the coverage argument.

The proof relies on permuting the variables so that

\[
|x|\geq|y|\geq|z|.
\]

For large solutions, the two largest variables have opposite signs. Consequently,

\[
d=|x|-|y|.
\]

Coverage reporting must always be based on completed search regions, not merely scheduled target bounds.

### Upper bound on reconstructed variables

The algorithm can find certain representations with much larger values of \(x,y\) than the guaranteed complete bound.

For \(d\geq1\), a useful upper bound is

\[
B_{xy}\leq
\left\lfloor
\frac{3+\sqrt{12(|n|+Z^3)-3}}6
\right\rfloor.
\]

Asymptotically,

\[
B_{xy}\approx\sqrt{\frac{Z^3}{3}}.
\]

This is an upper bound on the magnitude of reconstructed variables, not a guarantee of complete coverage.

For example, at

\[
D=1280000,\qquad Z=12800000,
\]

the approximate bounds are:

- Guaranteed complete search: 6.2 million.
- Upper bound on reconstructed variables: 26.4 billion.

The current program reports these quantities at startup, after completed stages, and at shutdown.

## 10. Persistent data and backward compatibility

The current program uses the following files:

| File | Purpose |
|---|---|
| `solutions.csv` | Verified representations |
| `progress_bs_auto.json` | Current search state |
| `unresolved.txt` | Unresolved integers |
| `progress_bs.json` | Legacy Booker–Sutherland search state |

The CSV format is:

```csv
n,x,y,z
```

The current JSON state format is version 2 and contains:

- `version`
- `last`
- `target`
- `scope`
- `numbers`

Individual number records contain:

- `d`: completed D bound.
- `z`: completed Z bound.
- `a`: progress through the first expansion region.
- `b`: progress through the second expansion region.

Legacy version 1 state can be imported.

### English filename migration

The English-language release automatically renames the following files in the selected data directory at startup:

| Previous filename | English filename |
|---|---|
| `rozwiazania.csv` | `solutions.csv` |
| `postep_bs_auto.json` | `progress_bs_auto.json` |
| `nierozwiazane.txt` | `unresolved.txt` |
| `postep_bs.json` | `progress_bs.json` |

Before upgrading, stop the previous program and back up the result and checkpoint files. Place the new script in the same directory, or use `--directory` to point to the existing data directory. Resume an active stage with its original target integer range.

The migration changes filenames only; CSV columns, JSON keys, checkpoint version 2, and version 1 import semantics remain unchanged. If both old and new names exist for any file, the program stops before renaming any files, rather than overwriting or merging them. Back up and reconcile the conflicting files before continuing. Do not run old and new versions concurrently against the same directory.

The old filenames appear only in the migration code and this compatibility table. All new output files use English names. Both optimizations retain the version 2 state schema and all numerical search defaults. No additional checkpoint migration is required, and either backend may be changed between runs, including during an active stage with the original target range.

Checkpoint writes use temporary files, atomic replacement, and retry handling for Windows `PermissionError` exceptions.

The CSV is flushed and synchronized before committing the checkpoint.

An active stage must currently be resumed with the same target integer range.

Existing valid results and checkpoints should be preserved whenever technically possible. Any necessary migration must be explicit, safe, and versioned.

## 11. Installation and execution

Install the dependencies:

```bash
python -m pip install numpy numba sympy
```

Standard execution:

```bash
python main_bs_auto_hybrid.py
```

Example with three worker processes using the default segmented backend:

```bash
python main_bs_auto_hybrid.py --workers 3
```

Run the original factorization backend for comparison (with a smaller per-worker SPF array):

```bash
python main_bs_auto_hybrid.py --workers 3 --factorization legacy --spf-limit 1000000
```

Use the previous cube-root solver with the default segmented factorization for a controlled comparison:

```bash
python main_bs_auto_hybrid.py --cube-roots reference
```

Both factorization and cube-root backends can be changed independently. To compare the latest search engine with its predecessor, use `--engine previous`. The default optimized engine retains the existing numerical search schedule and checkpoint format. To reproduce the benchmarks and run the complete regression suite:

```bash
python benchmark_cube_roots.py --profile
python benchmark_cube_roots.py --start 10000001
python benchmark_advanced.py --profile
python benchmark_stage.py
python -m unittest -v test_cube_roots test_optimization test_advanced test_integration
```

For controlled comparisons, use separate data directories or copies of the same starting checkpoint. Do not run two processes against the same directory.

Search for one specific integer:

```bash
python main_bs_auto_hybrid.py --n-min 114 --n-max 114
```

Run three additional stages:

```bash
python main_bs_auto_hybrid.py --stages 3
```

Increase Z faster than D:

```bash
python main_bs_auto_hybrid.py --growth 2 --z-growth 3
```

Apply hard search limits:

```bash
python main_bs_auto_hybrid.py --d-limit 1000000 --z-limit 10000000
```

Other available parameters include:

- `--d-max`
- `--z-max`
- `--block`
- `--checkpoint-blocks`
- `--directory`
- `--factorization {segmented,legacy}`
- `--spf-limit` (backend-dependent meaning, described in section 7)
- `--cube-roots {specialized,reference}`
- `--engine {optimized,previous}`
- `--target-batch` (maximum grouped targets, default 8; optimized engine only)
- `--stage-policy {fixed,coverage}` (default fixed)

The program can be interrupted with Ctrl+C and resumed later.

## 12. Major current limitation: only the first representation is stored

The current implementation is designed to find any representation of each admissible integer.

Once a representation is discovered:

1. The worker immediately returns it.
2. The main process records the representation.
3. The integer is removed from the unresolved set.
4. Its individual search checkpoint is deleted.
5. Subsequent runs exclude the integer from further searches.

Consequently, the program cannot currently search for additional representations of already solved integers.

More importantly, it does not guarantee that the first representation is minimal.

For example, consider

\[
1015=167^3+(-168)^3+44^3
\]

and

\[
1015=11^3+(-7)^3+3^3.
\]

The first representation has

\[
d=1,\qquad H=168.
\]

The second representation has

\[
d=4,\qquad H=11.
\]

A search ordered by increasing \(d\) can discover the much larger representation first.

Therefore, the current result database must not be interpreted as a database of minimal representations.

## 13. High-priority future feature: minimal representations

I want to extend the program to support finding and proving minimal representations.

Define

\[
B_{\min}(n)=
\min_{\substack{x,y,z\in\mathbb Z\\x^3+y^3+z^3=n}}
\max(|x|,|y|,|z|).
\]

The objective is to find a representation attaining this minimum and prove that no smaller representation exists.

### Proposed search modes

| Mode | Purpose |
|---|---|
| `--mode first` | Find any representation |
| `--mode minimal` | Find and certify a minimal representation |
| `--mode multiple --solutions K` | Find K distinct representations |
| `--mode k-minimal --solutions K` | Find and certify the K smallest representations |
| `--mode all` | Continue enumerating representations indefinitely |

These are proposed command-line options, not features of the current implementation.

### Minimal search algorithm

For each integer, maintain an incumbent solution and its height:

\[
B_{\text{best}}=\max(|x|,|y|,|z|).
\]

Whenever a smaller valid representation is discovered, update the incumbent.

Do not remove the integer from the active search set merely because a representation has been found.

Instead, continue searching until the completed search coverage proves that every possible representation of height strictly less than \(B_{\text{best}}\) has been examined.

Since heights are integers, a sufficient stopping criterion is

\[
B_{\text{full}}\geq B_{\text{best}}-1.
\]

At that point, the incumbent representation is provably minimal.

If all representations attaining the minimum are required, search exhaustively through height \(B_{\text{best}}\).

### Branch-and-bound optimization

Once an incumbent is known, there is no need to examine candidates that cannot improve it.

Useful necessary conditions include

\[
|z|<B_{\text{best}}
\]

and

\[
d\leq2(B_{\text{best}}-1).
\]

Tighter bounds should be derived using the same mathematical relationships employed by the coverage-reporting function.

The search should become adaptive for each integer.

However, pruning must not incorrectly mark an entire rectangle as searched. The checkpoint must distinguish exhaustive coverage from regions excluded by a proven height bound.

### Multiple representations

Representations should be canonicalized using

```python
xyz = tuple(sorted((x, y, z)))
```

This prevents permutations from being counted as distinct solutions.

The worker functions must be changed so that they can continue after finding a solution rather than returning immediately.

For finding the K smallest representations, maintain the best K distinct representations and use the height of the current K-th representation as the pruning threshold.

Tie handling should be deterministic and explicitly documented.

### Perfect cubes

Perfect cubes require special treatment because

\[
k^3=k^3+t^3+(-t)^3
\]

for every integer \(t\).

These form an infinite trivial family.

Multiple-representation modes should provide an option to include or exclude this family.

The minimal-search mode must still investigate whether a nontrivial representation with smaller height exists.

### Migration of old results

Previously discovered representations should be imported as incumbent candidates, not as certified minima.

Because the current implementation deletes search checkpoints for solved integers and may stop partway through a block, their historical search coverage cannot generally be recovered from existing result files.

Therefore, minimality certification for previously solved integers may require a new exhaustive search over the relevant smaller-height region.

Existing representations must not be discarded.

## 14. Proposed database improvements

The current CSV is sufficient for storing a single representation per integer, but more advanced modes require a better data model.

Consider storing:

- Target integer \(n\).
- Canonical values \(x,y,z\).
- Representation height.
- Search parameters \(d,z\).
- Discovery timestamp.
- Primitive/nonprimitive classification.
- Whether the representation is trivial.
- Whether minimality has been certified.
- Certified complete search bound.
- Algorithm version.
- Search provenance.

SQLite may be preferable to CSV for large databases and multiple search modes.

It would provide:

- Unique constraints to prevent duplicate representations.
- Indexed queries.
- Efficient storage of multiple solutions.
- Transactional updates.
- Improved checkpoint consistency.
- Easier mathematical and statistical analysis.

CSV export should remain available.

Arbitrary-precision integers must be stored losslessly. Standard SQLite signed INTEGER columns are insufficient for values exceeding int64, so large integers may require decimal text, binary encoding, or another explicitly designed representation.

## 15. Performance limitations and future optimization roadmap

The hybrid arithmetic has removed one major bottleneck, but the main computational limitations increasingly involve factorization, modular cube roots, CRT, scheduling, and the number of \((n,d)\) pairs.

The following thresholds are approximate engineering guidelines, not measured performance limits.

| D | Suggested development priority |
|---:|---|
| \(10^4-10^5\) | Current implementation should generally suffice |
| \(10^6\) | Profile factorization and consider segmented sieving |
| \(10^7\) | Optimize modular cube roots and CRT |
| \(10^8\) | Generate admissible d values more directly |
| \(10^9\) | Implement advanced congruence filters |
| \(10^{10}\) and beyond | Consider a specialized C/C++ implementation |
| Very large bounds | Consider GPU acceleration and distributed computing |

Optimization priorities should be determined by profiling, rather than by these thresholds alone.

### Priority 1: Profiling and benchmarking

Measure separately:

- Factorization time.
- Modular cube-root time.
- CRT time.
- Numba screening time.
- Exact arithmetic verification time.
- Interprocess communication.
- Worker initialization.
- Checkpoint overhead.
- Memory usage.
- Candidate rejection rates.
- New representations per CPU-hour.

Avoid relying on isolated microbenchmarks when evaluating total application performance.

### Priority 2: Segmented factorization sieve (implemented)

The default backend factors consecutive segments without allocating an array proportional to the maximum D. Residual factorization is retained for cases outside the small-prime sieve. Future work should profile segment sizing, cache sizing and factorization at higher bounds.

### Priority 3: Share calculations between target integers (implemented within each worker)

The new per-worker segment cache already reuses factorization and CRT coefficients across target integers without changing the existing job ordering or checkpoint semantics.

The optimized engine now groups up to eight targets per task and processes matching rectangles in d-major order. It loads a modulus plan at most once per group and preserves submission-order results and per-number contiguous checkpoint coverage. Sharing immutable plans across workers remains future work.

### Priority 4: Optimize modular cube roots and CRT (implemented)

Exact specialized unit and singular prime-power solvers, Hensel lifting, and cached subgroup/exponent plans are now implemented and tested against brute force and the previous reference solver. CRT coefficients are already cached by the segmented backend. Profiling after this change shows that CRT composition and repeated plan lookup now account for a larger share of the modular-root computation. The optimized search engine now delays CRT composition until every local root set is nonempty, avoids the initial singleton CRT product, and compiles large CRT products when their modulus is within a conservative int64 bound. It also consolidates short hybrid progressions into one compiled call per pair. Further replacements must be tested against a trusted reference implementation.

### Priority 5: Advanced Booker–Sutherland optimizations (partially implemented)

The optimized engine uses an exact local sieve modulo 27 and a stronger divisibility condition at powers of 3 before CRT. Full cubic-reciprocity sieving and specialized modulus enumeration remain research tasks; this is still the simplified rectangular algorithm.

Investigate the original research algorithm in more detail, including:

- Cubic reciprocity.
- Advanced congruence sieves.
- Enumeration by prime factors.
- Efficient arithmetic progression representations.
- Rejection of entire candidate classes.
- Better parameter-space restrictions.
- Specialized techniques for different congruence classes of n.

The objective is to move from a simplified modular search toward a research-grade implementation.

### Priority 6: Adaptive search boundaries (optional coverage policy implemented)

`--stage-policy coverage` reduces Z for future stages while preserving the previous fixed schedule’s reported complete-height bound at the same D and retaining all already-completed bounds. The default is still `fixed`. This policy is coverage-driven, not a measured discovery-rate optimizer; it searches a different rectangle and can delay discoveries beyond the complete-height bound.

Instead of always using the fixed ratio

\[
Z/D=10,
\]

develop a strategy that selects D and Z based on measured computational costs and mathematical heuristics.

Potential objectives include:

- Maximize new representations per CPU-hour.
- Maximize certified complete search coverage.
- Improve the best known representations.
- Reduce time required to certify minimality.

The strategy should depend on the selected search mode.

Any heuristic must preserve exhaustive coverage where mathematical guarantees are claimed.

### Priority 7: Native code and GPU acceleration

If Python and Numba eventually become the limiting factors, investigate:

- C or C++.
- GMP or FLINT for arbitrary-precision arithmetic.
- Native modular arithmetic kernels.
- SIMD vectorization.
- CUDA.
- Distributed computation across multiple machines.

Do not assume that GPU acceleration is automatically beneficial. Factorization, irregular modular-root calculations, memory access patterns, and variable-length workloads may reduce GPU efficiency.

## 16. Scientific objectives

Beyond finding individual solutions, the project should eventually support mathematical investigations such as:

- Distribution of minimal representation heights.
- Identification of unusually difficult admissible integers.
- Number of known representations per integer.
- Distribution of \(Z/D\) in actual solutions.
- Distribution of \(d=|x+y|\).
- Primitive versus nonprimitive representations.
- Computational effort required to certify minimality.
- Comparison with Heath-Brown-type heuristics.
- Systematic catalogs up to 10000, 100000, or beyond.

A useful identity for reducing redundant work is

\[
n=x^3+y^3+z^3
\]

implying

\[
k^3n=(kx)^3+(ky)^3+(kz)^3.
\]

Representations of cube multiples may therefore be generated from existing solutions.

However, a scaled representation is not necessarily minimal, and nonprimitive representations must not automatically replace independent minimality searches.

## 17. Testing and mathematical correctness requirements

Correctness is more important than raw speed.

Every future version should be tested for:

- Exact verification of every discovered representation.
- No false negatives introduced by modular filters.
- Correct modular cube roots for prime and composite moduli.
- Singular modular-root cases.
- Exact square-root and cube-root calculations.
- Safe handling of arbitrary-precision integers.
- Integer overflow prevention.
- Correct handling of negative values.
- Correct treatment of d=0.
- Exhaustive coverage of small search regions.
- Agreement with an independent brute-force implementation.
- Correct incremental expansion.
- Checkpoint consistency.
- Resume after interruption.
- Compatibility with existing result files.
- Elimination of permutation duplicates.
- Correct minimality certification.
- Windows-compatible multiprocessing.

Previous development tests reportedly included comparisons with brute-force searches, large-integer arithmetic tests, known large representations, checkpoint migration, and multiprocessing tests.

These tests should be independently repeated whenever core mathematical functions or checkpoint semantics change.

## 18. Instructions for further development

Please treat this as an ongoing computational mathematics research project, not a simple programming exercise.

When modifying the implementation:

1. Inspect the attached current source code before proposing architectural changes.
2. Preserve existing valid representations and completed search coverage.
3. Maintain mathematical completeness wherever claimed.
4. Use exact arithmetic for all final mathematical verification.
5. Never silently introduce approximate arithmetic that could eliminate valid solutions.
6. Maintain Windows compatibility.
7. Preserve multiprocessing and Numba where beneficial.
8. Avoid unnecessary recomputation.
9. Provide complete executable source files rather than isolated patches unless requested otherwise.
10. Test the implementation before claiming correctness.
11. Clearly distinguish measured benchmarks from theoretical estimates.
12. Document changes, limitations, and checkpoint migrations.
13. Prefer optimizations supported by mathematical reasoning and profiling.
14. Do not silently discard existing functionality.
15. Distinguish finding a representation from proving its minimality.

## 19. Immediate next steps

The highest-priority functional improvement is to implement configurable search modes, especially minimal representation search with rigorous mathematical certification.

Segmented factorization, specialized cube roots, delayed/compiled CRT, local rejection, target batching, compiled short-progression screening and optional coverage-driven stages are implemented. The next performance priority is to profile the actual unresolved targets and production stages, then investigate full Booker–Sutherland cubic-reciprocity sieving, improved modulus enumeration, and cross-worker sharing where warranted.

Ideally, the next major version should combine:

- First-solution search.
- Minimal-solution search.
- Multiple-solution search.
- Per-integer branch-and-bound optimization.
- Reliable minimality certificates.
- Persistent search coverage for solved and unresolved integers.
- Deduplication of representations.
- Backward-compatible import of existing results.
- Further improvements to segmented factorization and cross-worker reuse.
- Detailed performance reporting.

The long-term goal is a mathematically rigorous, scalable computational framework for systematically discovering, cataloging, and studying representations of integers as sums of three cubes.

## 20. Advanced search engine: upgrade, correctness and performance

### Upgrade

Stop the previous process, back up `solutions.csv`, `progress_bs_auto.json` and `unresolved.txt`, and replace the script. Run with the same `--directory` and target range as before. An active stage resumes at exactly its saved bounds and per-number checkpoint markers. The default `--engine optimized --stage-policy fixed` requires no migration, preserves state version 2 and does not restart completed regions. The `previous` engine uses the original specialized-root worker implementation for controlled comparisons and fallback. Both engines use exact Python integer verification before saving any solution.

```bash
python main_bs_auto_hybrid.py --workers 3
python main_bs_auto_hybrid.py --workers 3 --engine previous
python main_bs_auto_hybrid.py --workers 3 --target-batch 4
```

The effective batch size is limited by the target count and worker count to avoid over-batching a small remaining workload. Tasks group consecutive original jobs, and equal rectangles share a modulus plan. Results are returned in original job order. Checkpoint accounting remains in original blocks, not batches. In-flight incomplete/unreceived blocks may be repeated after interruption; larger batches can modestly increase this uncheckpointed work. The original process pool, spawn semantics, and single-writer architecture are retained.

### Exact congruence rejection

Precompute allowed residues `(n mod 27, d mod 27)` by enumerating x, y and z modulo 27 with `x+y = ±d (mod 27)`. If a pair is absent, it cannot contain a solution. In addition, if 3 divides d, then 3d divides `x^3+y^3` because `x^3+y^3 = s(s^2-3xy)` with `s=x+y=±d`. Consequently `z^3 = n (mod 3d)` is necessary. For the factor `q=3^e` of d, any lift of a residue modulo q has the same cube modulo 3q. Reject roots failing this stronger congruence before CRT. These are exact local obstructions, not heuristic rejection or the full cubic-reciprocity sieve from the original research code.

### Delayed and compiled CRT

Only combine local roots after every factor has a nonempty root set. Start directly from the first local root list and preserve the original ordered Cartesian products. For products with at least 128 entries and d <= 2^31-1, use a compiled int64 CRT kernel; the intermediate multiplication is bounded by d^2 < 2^62. Other cases use Python integers. The optional search-specific filter removes only impossible progressions; the standalone optimized root solver without this filter still returns the complete ordered modular root set.

### Compiled short-progression hybrid screening

For `z=r+kd`, write the exact quotient polynomial as

```
w(k) = (n-r^3)/d - 3*r^2*k - 3*r*d*k^2 - d^2*k^3.
```

Evaluate the starting quotient residue using safe modular multiplication and advance it with finite differences in the same Numba call. Screen all roots, signs and requested z intervals for a pair in original order. This removes repeated Python cube-root calculations and most per-progression calls to Numba. No approximate rejection is introduced. Python verifies every surviving candidate using `math.isqrt` and the original exact equation.

The compiled path is used when the hybrid mode is needed, d and |z| are at most 100 million, |n| <= 10^12, the estimated candidate count per root is <= 2,048 and the total estimate is <= 100,000. For d <= 2 million the initial canonical residue cube fits in int64; otherwise Python computes its quotient residue first. Products in the polynomial differences are bounded under these limits. Dense progressions and larger bounds use the previous exact hybrid path; the existing direct int64 search is retained for safe small bounds. These are dispatch thresholds, not mathematical search limits. Large singular root lists can still consume significant memory.

### Optional coverage-driven growth

```bash
python main_bs_auto_hybrid.py --workers 3 --stage-policy coverage
```

The coverage policy calculates the usual fixed-growth target first, then reduces its Z when possible while retaining existing completed Z and the configured starting Z (subject to hard limits). It uses the exact coverage bound at N=1 as an upper envelope for all positive targets. It changes only future stages, never an active checkpoint. For example, expanding from D=1,000,000, Z=10,000,000 to D=2,000,000 normally sets Z=20,000,000. Coverage mode can keep Z=10,000,000 while retaining the same reported complete-height bound of 9,694,649 for the default target range. The fixed schedule searches a larger region and can find additional tall representations; no discovery-rate equivalence or measured speedup is asserted. Keep `fixed` if the goal is unrestricted first-solution discovery in the original rectangles.

### Latest performance measurements

See the beginning of `BENCHMARKS.md` for current measurements and reproducible commands. Sampled short-progression workloads near D=1 million ran 3.40–5.00x faster than the preceding specialized-root implementation; the two-worker checkpoint-tail fixture ran 1.45x faster including startup, and its stage time fell from about 4.15 to 2.3 seconds. Dense low-d samples showed a smaller gain (1.20x). The measured workloads use sampled admissible integers, not the user's production unresolved list. A planning estimate of roughly 1.5–3x for mixed long-running workloads is conditional, not a guaranteed result. The actual gain depends on workload mix, worker count, CPU, checkpoint frequency, and the number of unresolved targets. Do not multiply these speedups by historical component-only benchmarks.

All 19 regression tests passed on Linux with spawn, including independent local-sieve, CRT, exact modular screening, large constructed solutions, fallback, batching and checkpoint tests. A real two-stage search yielded 101 exactly verified representations and byte-identical persistent output files across both engines and engine-switch resume. Native Windows execution, live Ctrl+C interruption and a complete production-scale run were not tested. No full Booker–Sutherland reciprocity implementation, GPU acceleration, shared cross-process cache, or automatic empirical discovery-rate optimizer is claimed.
