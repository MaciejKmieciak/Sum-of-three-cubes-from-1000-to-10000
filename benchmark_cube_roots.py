"""Compare root solvers with identical segmented factorization; excludes worker startup."""
import argparse
import cProfile
import pstats
import statistics
import time
from main_bs_auto_hybrid import (SegmentedFactorization, spf_sieve,
    prime_power_cube_roots, reference_cube_roots, prime_cube_plan,
    inverse_cube_exponent, factor_large_modulus)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=100001)
    parser.add_argument('--count', type=int, default=1024)
    parser.add_argument('--targets', type=int, default=100)
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--profile', action='store_true')
    args = parser.parse_args()
    if min(args.start, args.count, args.targets, args.repeats) < 1:
        parser.error('All numeric arguments must be positive')
    spf_sieve(32)  # exclude JIT initialization from both backends
    numbers = [n for n in range(1001,1001+2*args.targets) if n%9 not in (4,5)][:args.targets]
    solvers = {'reference': reference_cube_roots, 'specialized': prime_power_cube_roots}
    times = {key: [] for key in solvers}
    def run(engine):
        total = 0
        for n in numbers:
            for d in range(args.start, args.start+args.count):
                total += len(engine.roots(n,d))
        return total
    def prepare(name):
        for fn in (prime_power_cube_roots, reference_cube_roots, prime_cube_plan,
                   inverse_cube_exponent, factor_large_modulus):
            fn.cache_clear()
        return SegmentedFactorization(100_000_000, root_solver=solvers[name])
    expected = None
    for repeat in range(args.repeats):
        for name in (('reference','specialized') if repeat%2==0 else ('specialized','reference')):
            engine = prepare(name)
            start = time.perf_counter()
            total = run(engine)
            elapsed = time.perf_counter()-start
            if expected is None:
                expected = total
            assert total == expected
            times[name].append(elapsed)
            print(f'{name}: {elapsed:.4f}s, {total:,} roots', flush=True)
    old,new = (statistics.median(times[k]) for k in ('reference','specialized'))
    print(f'{len(numbers)*args.count:,} pairs; medians {old:.4f}s / {new:.4f}s; speedup {old/new:.2f}x', flush=True)
    if args.profile:
        for name in solvers:
            engine = prepare(name)
            print(name)
            profile = cProfile.Profile()
            profile.runcall(run,engine)
            pstats.Stats(profile).sort_stats('tottime').print_stats(15)

if __name__ == '__main__':
    main()
