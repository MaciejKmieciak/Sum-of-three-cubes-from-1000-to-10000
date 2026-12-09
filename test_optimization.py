"""Regression tests for the segmented factorization backend."""
import random
import unittest
from sympy import factorint
from main_bs_auto_hybrid import (
    SegmentedFactorization, modular_cube_roots, spf_sieve,
    search_d_hybrid, floor_cube_root, search_d_numba,
)
import numpy as np

class SegmentedTests(unittest.TestCase):
    def test_exact_factorization_and_crt(self):
        rng = random.Random(731)
        moduli = list(range(1, 1500)) + [1024, 1025, 2048, 2049]
        moduli += [rng.randrange(10**7, 10**8) for _ in range(20)]
        moduli += [2**67, 3**41, 101**10, 1000003*1000033]
        for ceiling in (1, 37, 1000000):
            engine = SegmentedFactorization(ceiling, segment_size=16)
            isolated = SegmentedFactorization(ceiling, segment_size=1)
            for d in moduli:
                with self.subTest(ceiling=ceiling, d=d):
                    plan = (isolated if d > 10**12 else engine).plan(d)
                    expected = sorted(factorint(d).items())
                    self.assertEqual([(p, q) for p, q, _, _ in plan],
                                     [(int(p), int(p**e)) for p, e in expected])
                    m = 1
                    for p, q, prefix, inverse in plan:
                        self.assertEqual(prefix, m)
                        self.assertEqual(m*inverse % q, 1)
                        m *= q
                    self.assertEqual(m, d)

    def test_roots_against_brute_force_and_legacy(self):
        engine = SegmentedFactorization(1000)
        spf = spf_sieve(500)
        for d in range(1, 251):
            for n in (-17, 0, 1, 8, 27, 114, 1001, 1015):
                actual = engine.roots(n, d)
                self.assertEqual(actual, modular_cube_roots(n, d, spf))
                self.assertEqual(sorted(actual), [r for r in range(d) if (r**3-n)%d == 0])

    def test_cache_reuse_and_eviction(self):
        engine = SegmentedFactorization(1000, segment_size=16, cache_size=2)
        first = engine.plan(3)
        self.assertEqual(engine.plan(4), ((2, 4, 1, 1),))
        self.assertEqual(engine.get_segment.cache_info().misses, 1)
        self.assertEqual(engine.get_segment.cache_info().hits, 1)
        engine.plan(17)
        engine.plan(33)
        self.assertEqual(engine.get_segment.cache_info().currsize, 2)
        self.assertEqual(engine.plan(3), first)
        self.assertEqual(engine.get_segment.cache_info().misses, 4)

    def test_hybrid_large_integer_representation(self):
        z = 10**9
        x = 10**14
        y = 1-x
        n = x**3+y**3+z**3
        engine = SegmentedFactorization(1000)
        roots = engine.roots(n, 1)
        self.assertEqual(roots, [0])
        ok, a, b, c = search_d_hybrid(n, 1, z, z, roots[0], floor_cube_root(n))
        self.assertTrue(ok)
        self.assertEqual(a**3+b**3+c**3, n)

    def test_int64_search_against_legacy(self):
        engine = SegmentedFactorization(1000)
        spf = spf_sieve(1000)
        for n in (114, 1001, 1015, 1234):
            for d in range(1, 151):
                roots = np.asarray(engine.roots(n, d), dtype=np.int64)
                old = np.asarray(modular_cube_roots(n, d, spf), dtype=np.int64)
                self.assertEqual(search_d_numba(n, d, -1000, 1000, roots),
                                 search_d_numba(n, d, -1000, 1000, old))

if __name__ == '__main__':
    unittest.main()
