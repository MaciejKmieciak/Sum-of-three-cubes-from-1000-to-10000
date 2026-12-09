"""Reproducible single-process modular-root benchmark; excludes startup/JIT."""
import argparse
import cProfile
import pstats
import statistics
import time
from main_bs_auto_hybrid import (
    SegmentedFactorization, modular_cube_roots, spf_sieve,
    reference_cube_roots, factor_large_modulus,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=100001)
    parser.add_argument('--count', type=int, default=1024)
    parser.add_argument('--targets', type=int, default=100)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--profile', action='store_true')
    args = parser.parse_args()
    if min(args.start, args.count, args.targets, args.repeats) < 1:
        parser.error('All numeric arguments must be positive')
    spf = spf_sieve(args.start + args.count - 1)
    numbers = [n for n in range(1001, 1001+2*args.targets) if n%9 not in (4,5)][:args.targets]
    def run(roots):
        total = 0
        for n in numbers:
            for d in range(args.start, args.start+args.count):
                total += len(roots(n, d))
        return total
    times = {'legacy': [], 'segmented': []}
    expected = None
    for repeat in range(args.repeats):
        for name in (('legacy','segmented') if repeat%2 == 0 else ('segmented','legacy')):
            reference_cube_roots.cache_clear()
            factor_large_modulus.cache_clear()
            engine = SegmentedFactorization(100_000_000, root_solver=reference_cube_roots)
            roots = (lambda n,d: modular_cube_roots(n,d,spf,reference_cube_roots)) if name == 'legacy' else engine.roots
            start = time.perf_counter()
            total = run(roots)
            elapsed = time.perf_counter()-start
            if expected is None:
                expected = total
            assert total == expected
            times[name].append(elapsed)
            print(f'{name}: {elapsed:.3f}s, {total:,} roots', flush=True)
    old, new = (statistics.median(times[k]) for k in ('legacy','segmented'))
    print(f'{len(numbers)*args.count:,} (n,d) pairs; median speedup {old/new:.2f}x', flush=True)
    if args.profile:
        reference_cube_roots.cache_clear()
        profile = cProfile.Profile()
        profile.runcall(run, lambda n,d: modular_cube_roots(n,d,spf,reference_cube_roots))
        pstats.Stats(profile).sort_stats('tottime').print_stats(15)

if __name__ == '__main__':
    main()
