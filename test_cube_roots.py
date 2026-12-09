"""Exact ordered-root comparisons and independent brute-force tests."""
import random
import unittest
from sympy import primerange, nextprime
from main_bs_auto_hybrid import (
    prime_power_cube_roots, reference_cube_roots, SegmentedFactorization,
    modular_cube_roots, spf_sieve,
)


class CubeRootTests(unittest.TestCase):
    def test_exhaustive_small_prime_powers(self):
        for p in primerange(2, 300):
            p = int(p)
            q = p
            while q <= 500:
                expected = [[] for _ in range(q)]
                for r in range(q):
                    expected[pow(r, 3, q)].append(r)
                for a, roots in enumerate(expected):
                    self.assertEqual(prime_power_cube_roots(a, p, q), tuple(roots), (a,p,q))
                q *= p

    def test_ordered_reference_comparison(self):
        rng = random.Random(44)
        for p in primerange(2, 1000):
            p = int(p)
            for e in range(1, 5):
                q = p**e
                samples = (range(q) if q <= 500 else
                           [rng.randrange(q) for _ in range(20)] +
                           [pow(rng.randrange(q), 3, q) for _ in range(20)])
                for a in samples:
                    self.assertEqual(prime_power_cube_roots(a,p,q),
                                     reference_cube_roots(a,p,q), (a,p,q))

    def test_large_units_and_high_three_adic_order(self):
        rng = random.Random(31)
        # 163 and 487 have p-1 divisible by high powers of three.
        for p, e in [(2, 130), (3, 83), (5, 65), (7, 45), (163, 8),
                     (487, 7), (int(nextprime(2**90)), 2)]:
            q = p**e
            for _ in range(20):
                r = rng.randrange(1,q)
                while r % p == 0:
                    r = rng.randrange(1,q)
                a = pow(r,3,q)
                roots = prime_power_cube_roots(a,p,q)
                count = 3 if p % 3 == 1 or p == 3 else 1
                self.assertEqual(len(roots), count)
                self.assertEqual(tuple(sorted(set(roots))), roots)
                self.assertIn(r, roots)
                self.assertTrue(all(pow(x,3,q)==a for x in roots))
                if count == 3:
                    # A noncube unit has no roots.
                    if p == 3:
                        bad = 2 if a % 3 == 1 else 4
                    else:
                        bad = 2
                        while pow(bad, (p-1)//3, p) == 1:
                            bad += 1
                    self.assertEqual(prime_power_cube_roots(bad,p,q), ())

    def test_singular_valuations(self):
        for p in (2,3,5,7,13,19):
            for e in range(2,9):
                q = p**e
                for v in range(1,e):
                    for unit in (1, 2, 8):
                        if unit%p == 0 or unit*p**v >= q:
                            continue
                        a = unit*p**v
                        self.assertEqual(prime_power_cube_roots(a,p,q), reference_cube_roots(a,p,q))
                if q//(p**((e+2)//3)) < 100000:
                    self.assertEqual(prime_power_cube_roots(0,p,q), reference_cube_roots(0,p,q))

    def test_composite_order_and_negative_targets(self):
        engine = SegmentedFactorization(1000)
        reference = SegmentedFactorization(1000, root_solver=reference_cube_roots)
        spf = spf_sieve(2000)
        for d in range(1,1000):
            for n in (-1001,-27,0,1,8,114,1015):
                roots = engine.roots(n,d)
                self.assertEqual(roots, reference.roots(n,d))
                self.assertEqual(roots, modular_cube_roots(n,d,spf,reference_cube_roots))
                self.assertEqual(sorted(roots), [r for r in range(d) if pow(r,3,d)==n%d])


if __name__ == '__main__':
    unittest.main()
