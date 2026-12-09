# Advanced search engine: latest validation and benchmarks

Environment: Linux x86_64, AMD EPYC 9V74, Python 3.13, Numba 0.65.1; Windows-compatible multiprocessing spawn. Times are local measurements, not guaranteed production performance.

## Representative worker workloads

Each variant uses the specialized cube-root solver and segmented factorization. `previous` executes the preceding worker algorithm; `optimized` adds local rejection, delayed/compiled CRT and the compiled short-progression kernel. Batch 8 shares plans among up to eight matching targets. The benchmark alternates variant order, clears relevant caches between trials, prewarms JIT, and compares ordered block results. All sampled strips returned zero solutions in both engines; independent tests below cover nonzero solutions. Process startup, IPC and file writes are excluded here. Targets are sampled with a fixed seed from admissible integers 1001–10000, not the production unresolved set.

| Moduli start | z interval (absolute value) | Potential pairs | Previous (s) | Optimized batch 1 (s) | Optimized batch 8 (s) | Speedup batch 8 |
|---:|---|---:|---:|---:|---:|---:|
| 999001 | 0–10,000,000 | 65,536 | 0.8943 | 0.2066 | 0.1790 | 5.00x |
| 999001 | 5,000,001–10,000,000 | 65,536 | 0.6162 | 0.2087 | 0.1811 | 3.40x |
| 99901 | 0–10,000,000 | 16,384 | 0.2160 | 0.0705 | 0.0665 | 3.25x |
| 4999001 | 0–50,000,000 | 16,384 | 0.2413 | 0.0622 | 0.0551 | 4.38x |
| 1001 | 5,000,001–10,000,000 | 2,048 | 0.1011 | 0.0839 | 0.0843 | 1.20x |

Median of three trials per variant. The dominant gain comes from eliminating Python overhead in short hybrid progressions; grouping further improves the representative near-one-million new-modulus workload from 4.33x to 5.00x. A preliminary implementation regressed on dense low-d intervals; the release dispatches those to the original efficient per-progression kernel. No universal speedup is guaranteed.

Reproduce:

```bash
python benchmark_advanced.py --profile
python benchmark_advanced.py --z-min 5000001
python benchmark_advanced.py --start 99901 --count 512 --targets 32
python benchmark_advanced.py --start 4999001 --z-max 50000000 --count 512 --targets 32
python benchmark_advanced.py --start 1001 --count 128 --targets 16 --z-min 5000001
```

## Multiprocessing and checkpoint-tail fixture

`benchmark_stage.py` constructs a synthetic checkpoint in an isolated temporary directory for 32 admissible targets and two workers, with 5,000 remaining moduli in each of two strips near D=1,000,000 and target Z=10,000,000. The fixture is artificial, NOT evidence that its earlier regions were searched, and must never be copied into production. It times the executable with actual process startup, stage scheduling, checkpoint loading and writing. All 320,000 potential pairs completed and persistent output files were byte-identical. No solutions were discovered in this sampled tail. Two alternating trials per engine:

| Metric | Previous | Optimized | Speedup |
|---|---:|---:|---:|
| Wall time median | 6.358 s | 4.396 s | 1.45x |
| Stage time median (rounded console times) | 4.15 s | 2.30 s | 1.80x |

Raw wall times: previous 6.454, 6.262 s; optimized 4.437, 4.356 s. Startup and I/O substantially dilute the isolated worker speedups. Reproduce with `python benchmark_stage.py`.

## Estimated production gain

A conditional planning estimate for long-running mixed workloads near D=1 million is 1.5–3x overall, not a measured full-stage result. If 70% of old runtime were in work accelerated 4x and the rest unchanged, the overall gain would be 1/(0.30+0.70/4)=2.11x. Work concentrated in dense small-d progressions or above the compiled bounds may see less improvement. Actual unresolved targets, CPU and worker count are unknown. The optional coverage growth policy is not included in the speedup benchmarks, since it changes searched rectangles. Example: expanding from (1e6,1e7) to D=2e6 can retain Z=1e7 instead of 2e7 with the same guaranteed complete height, but may find fewer tall solutions. No measured gain for that policy is claimed.

## Correctness

`python -m unittest -v test_advanced test_cube_roots test_optimization test_integration`: all 19 tests passed. The advanced tests exhaustively check the modulo-27 local table, test the lifted 3-adic filter against root filtering, compare ordered CRT roots, compare compiled candidate residue screens against independently evaluated exact integer modular filters, check three large constructed nontrivial solutions, and exercise batching, stop flags, fallback and stage policy. The real two-stage integration test yielded 101 verified representations and byte-identical CSV, JSON and unresolved list when switching from previous to optimized at the stage boundary. Native Windows, a live Ctrl+C interruption and full production-scale search were not tested.

---

# Historical benchmarks (retained for comparison)

# Specialized cube-root solver: validation and benchmark results

Environment: Linux, Python 3.13, NumPy 2.3.5, Numba 0.65.1, SymPy 1.14.0, multiprocessing spawn. Benchmarks are local observations rather than production or Windows estimates.

## Isolated modular-root workload (previous release)

Both backends use identical segmented factorization and CRT plans. Each trial processes 100 admissible targets and 1,024 consecutive moduli (102,400 pairs), starts with empty solver and segment caches, and excludes JIT and worker startup. Backend order alternates. Candidate screening is not included.

| Moduli start | Trials per backend | Reference median | Specialized median | Speedup | Roots per trial |
|---:|---:|---:|---:|---:|---:|
| 100,001 | 5 | 0.4624 s | 0.1769 s | 2.61x | 102,807 |
| 10,000,001 | 3 | 0.9435 s | 0.2141 s | 4.41x | 103,600 |

Raw timings (seconds, in trial order):

- Near 100,000, reference: 0.6203, 0.4560, 0.4551, 0.4624, 0.4707; specialized: 0.1815, 0.1757, 0.1759, 0.1769, 0.1844.
- Near 10,000,000, reference: 1.0914, 0.9435, 0.9239; specialized: 0.2117, 0.2155, 0.2141.

Reproduce:

```bash
python benchmark_cube_roots.py --profile
python benchmark_cube_roots.py --start 10000001 --repeats 3
```

The cProfile comparison near 100,000 took 0.982 s (reference) and 0.311 s (specialized), including profiler overhead. `nthroot_mod` was called 9,936 times by the reference solver and consumed 0.658 s cumulative time. The specialized path made no `nthroot_mod` calls; its prime-power solver took 0.091 s cumulative time. `cube_roots_from_plan` now takes 0.202 s cumulative (0.111 s self time), and plan lookup takes 0.041 s cumulative. Nested cumulative times overlap. These measurements suggest optimizing CRT composition and Python allocation next.

## End-to-end search and resume

Two workers, n=1001..1250, block size 250, checkpoint interval 10,000, default SPF setting, segmented factorization. The first run covers D=1,000, Z=10,000. The second resumes at D=10,000, Z=100,000 (growth factors 10). All three backends were compared, including the actual previous executable and switching from the previous release to specialized roots on the second stage. The first previous executable measurement may include additional initialization overhead; compare the two solvers in the current executable for a controlled comparison. One run per configuration, not statistically robust.

| Run | Previous executable | Current reference | Current specialized | Previous-to-specialized |
|---|---:|---:|---:|---:|
| Stage 1 wall time | 4.671 s | 3.793 s | 3.688 s | — |
| Stage 2 wall time | 4.416 s | 4.386 s | 4.377 s | 4.347 s |
| Final solutions | 174 | 174 | 174 | 174 |
| Final unresolved | 20 | 20 | 20 | 20 |

Stage 1 produced 169 solutions and stage 2 produced five additional solutions. The final CSV, JSON, and unresolved text were byte-identical across all four paths. All 174 solutions were independently verified with exact Python integers. The small runs are dominated by startup and other costs; the isolated speedup does not translate directly to end-to-end speedup.

Reproduce the two stages by running the following command twice in each fresh directory, with `MODE` set to `reference` or `specialized` and `DIR` a different directory for each mode:

```bash
python main_bs_auto_hybrid.py --n-min 1001 --n-max 1250 --d-max 1000 --z-max 10000 --growth 10 --z-growth 10 --workers 2 --block 250 --checkpoint-blocks 10000 --stages 1 --cube-roots MODE --directory DIR
```

A manually constructed valid active version-2 checkpoint for n=114 was also tested: the complete rectangle was D=10, Z=50, with region A through d=20 and region B through d=5, targeting D=30, Z=100. Each completed strip was independently verified solution-free by the previous worker. Both versions resumed successfully and produced identical persistent files.

## Larger end-to-end expansion

Both current solvers resumed from the same D=10,000, Z=100,000 checkpoint with 20 unresolved targets, using the same options above. The expansion reached D=100,000, Z=1,000,000. One timing per backend:

| Metric | Reference | Specialized | Speedup |
|---|---:|---:|---:|
| Wall time | 8.392 s | 6.971 s | 1.20x |
| Reported stage time | 6.1 s | 4.9 s | 1.24x |
| New solutions | 5 | 5 | — |

Wall time decreased by 16.9%. All three output files were byte-identical; 179 final solutions were verified exactly, leaving 15 unresolved. This is a more substantial workload than the first two stages but still a short, single-trial test. To reproduce it, run the command in the previous section a third time in each directory. It does not establish a production speedup at D near 10 million or larger.

## Regression tests

```bash
python -m unittest -v test_cube_roots test_optimization
```

All ten tests passed in 8.378 s. Coverage includes 45,683 ordered prime-power comparisons against the previous solver, exhaustive small prime-power root tables, 6,993 composite target/modulus pairs checked against brute force and the reference, singular valuations, high powers of three dividing p-1, prime powers beyond signed 64-bit, and a modulus involving a prime larger than 2^90. The original segmented factorization tests also passed, including large integer reconstruction, cache eviction and int64 screening. No native Windows run, actual Ctrl+C interruption, or full production-scale search was tested. The new caches are bounded by entry count, not bytes, and extremely large singular root sets remain expensive.

---

## Historical measurements: segmented factorization (previous release)

Environment: Linux, Python 3.13, NumPy 2.3.5, Numba 0.65.1, SymPy 1.14.0, multiprocessing spawn. Times are local observations, not Windows or production estimates.

### Modular-root microbenchmark

`python benchmark_optimization.py --profile`

100 admissible target integers, 1,024 consecutive moduli starting at 100,001; 102,400 (n,d) pairs per trial. Three runs per backend, with root caches cleared and backend order alternated. The legacy SPF array is prepared before timing; the segmented cache starts empty. No candidate screening or process startup is included.

| Backend | Trial 1 | Trial 2 | Trial 3 | Median |
|---|---:|---:|---:|---:|
| Legacy | 0.614 s | 0.544 s | 0.544 s | 0.544 s |
| Segmented | 0.439 s | 0.446 s | 0.454 s | 0.446 s |

Both produced 102,807 roots per trial. Median speedup: 1.22x (18% lower runtime). The separate cProfile run of the legacy backend took 1.146 s including profiler overhead. `prime_power_cube_roots` had 0.721 s cumulative time; `nthroot_mod` accounted for 0.649 s of cumulative time within it. These nested times must not be added. This suggests specializing prime-power cube roots is a promising next step.

### End-to-end search: default SPF setting

Fresh data directories, n=1001..1250, D=1,000, Z=10,000, two workers, block size 250, checkpoint interval 10,000, one stage. JIT disk caches were warmed; `--spf-limit` remained at 100,000,000 in both runs. One timing per backend.

| Metric | Legacy | Segmented |
|---|---:|---:|
| Wall time | 5.94 s | 3.84 s |
| Stage time | 3.6 s | 1.7 s |
| Maximum RSS reported by GNU time (KiB) | 603,876 | 214,728 |
| Solutions | 169 | 169 |
| Unresolved | 25 | 25 |

Wall time speedup: 1.55x. Maximum RSS fell by about 64%; GNU time's maximum RSS is not aggregate RAM across all workers. The three persistent output files were byte-identical. Most of the observed benefit on this short run comes from avoiding initialization of the large legacy sieve. This is not a measurement of steady-state production throughput.

Reproduce in separate, empty directories:

```bash
python main_bs_auto_hybrid.py --n-min 1001 --n-max 1250 --d-max 1000 --z-max 10000 --workers 2 --block 250 --checkpoint-blocks 10000 --stages 1 --factorization legacy --cube-roots reference --directory bench_legacy
python main_bs_auto_hybrid.py --n-min 1001 --n-max 1250 --d-max 1000 --z-max 10000 --workers 2 --block 250 --checkpoint-blocks 10000 --stages 1 --factorization segmented --cube-roots reference --directory bench_segmented
```

### End-to-end search and resume: smaller legacy SPF setting

Same initial workload, but `--spf-limit 1000000` for both backends. Run once per stage, with the second invocation resuming at D=2,000, Z=20,000. Also copied the legacy stage-1 results into a third directory and resumed with the segmented backend.

| Run | Legacy | Segmented | Legacy-to-segmented |
|---|---:|---:|---:|
| Stage 1 wall time | 3.50 s | 3.81 s | — |
| Stage 2 wall time | 4.09 s | 3.90 s | 3.82 s |
| Final solutions | 172 | 172 | 172 |
| Final unresolved | 22 | 22 | 22 |

Final CSV, checkpoint JSON and unresolved text were byte-identical across all three runs. All 172 representations were verified using Python integer arithmetic. This small-sieve test shows no clear overall runtime improvement over the two runs; it is important not to generalize the default-sieve result to every workload.

### Correctness tests

`python -m unittest -v test_optimization`

Five regression tests passed: prime-power factorization and CRT coefficients against SymPy (including low sieve ceilings, large and arbitrary-precision moduli); 2,000 root-set comparisons against brute force and the legacy backend; LRU cache reuse/eviction; identical int64 search results; exact reconstruction of a known arbitrary-precision solution.

A manually constructed version-2 active-stage checkpoint for n=114, previously completed D=10, Z=50, with region A through d=15 and target D=30, Z=100, was also resumed independently with both backends. Both produced identical output files and completed the target rectangle. No actual Ctrl+C interruption, native Windows execution, or full production-scale search was tested.
