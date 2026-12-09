"""Independent checks of the local sieve, compiled paths, batching and policy."""
import random
import threading
import unittest
from types import SimpleNamespace
import numpy as np
import main_bs_auto_hybrid as m


class AdvancedTests(unittest.TestCase):
    def test_local_masks_exhaustive(self):
        expected = set()
        for x in range(27):
            for y in range(27):
                for z in range(27):
                    n = (x**3+y**3+z**3)%27
                    expected.add((n,(x+y)%27))
                    expected.add((n,(-x-y)%27))
        for n in range(27):
            for d in range(27):
                self.assertEqual(m.local_admissible(n,d), (n,d) in expected)

    def test_ordered_crt(self):
        rng = random.Random(147)
        engine = m.SegmentedFactorization(1000000, segment_size=32)
        for d in list(range(1,500))+[2**12*3**5, 2**15*3**8, 2**40*3**5]+[rng.randrange(900000,1100000) for _ in range(80)]:
            plan = engine.plan(d)
            for n in (1001,1015,114,0 if d < 2**32 else 216, -8, 1729):
                self.assertEqual(m.optimized_roots_from_plan(n,plan), m.cube_roots_from_plan(n,plan))

    def test_lifted_three_filter(self):
        engine=m.SegmentedFactorization(1000)
        for d in range(1,501):
            plan=engine.plan(d)
            for n in (1,2,3,8,27,114,1015,1024,-17):
                roots=m.cube_roots_from_plan(n,plan)
                expected=[r for r in roots if d%3 or pow(r,3,3*d)==n%(3*d)]
                self.assertEqual(m.optimized_roots_from_plan(n,plan,search_filter=True),expected)

    def test_compiled_screen_against_exact_modular_filters(self):
        rng = random.Random(123)
        # Construct residues, including extreme d/z and signed k; use
        # narrow intervals for small d and wide intervals for large d.
        for _ in range(500):
            d = rng.choice([1,2,7,999,1_000_003,1_999_999,2_000_001,99_999_989,rng.randrange(1,2_000_001)])
            r = rng.randrange(d)
            n = pow(r,3,d) + rng.randrange(-10,11)*d
            zmax = rng.randrange(0,100_000_001)
            zmin = max(0,zmax-rng.randrange(0, min(200,d*30)+1)) if d < 1000 else rng.choice([0,max(0,zmax-20*d)])
            if zmax-zmin > d*1000:
                zmin=max(0,zmax-d*30)
            roots = np.array([r],dtype=np.int64)
            initial=np.array([((n-r**3)//d)%m.L],dtype=np.int64)
            capacity=2*((zmax-zmin)//d+1)+2
            got=m.compiled_hybrid_candidates(n,d,zmin,zmax,roots,m.floor_cube_root(n),capacity,initial).tolist()
            expected=[]
            for lo,hi in m.z_intervals(zmin,zmax):
                for z in range(lo+(r-lo)%d,hi+1,d):
                    a=n-z**3
                    sign=1 if z<=m.floor_cube_root(n) else -1
                    v=(4*sign*(a//d)-d*d)%m.L
                    if v%3==0:
                        q=v//3
                        if q%4==d%2 and all(q%p in {x*x%p for x in range(p)} for p in (64,63,65,11,17,19,23,31)):
                            expected.append(z)
            self.assertEqual(got,expected,(n,d,zmin,zmax,r))

    def test_exact_solution_and_fallback(self):
        # Construct known large solutions with d on both sides of the direct-cube limit.
        for d,z in ((1,10**9),(1_000_003,-10**7),(3_000_001,-30_000_000),(100_000_001,-10**9)):
            x=10**14; y=d-x; n=x**3+y**3+z**3
            self.assertEqual(m.verify_candidate(n,d,z),(x,y,z))
        # A known small target with very large components, using the old hybrid path.
        m.init_worker(threading.Event(),1000000,'segmented',engine='optimized')
        n=1015
        for d in range(1,100):
            roots=m.FACTORIZATION.roots(n,d)
            # narrow interval at high z to exercise both implementations
            for zmin,zmax in ((0,1000),(10**7-500,10**7)):
                m.ENGINE='previous'; a=m.search_modulus(n,d,zmin,zmax,roots,False,m.floor_cube_root(n))
                m.ENGINE='optimized'; b=m.search_modulus(n,d,zmin,zmax,roots,False,m.floor_cube_root(n))
                self.assertEqual(a,b)

    def test_known_nontrivial_hybrid_solutions(self):
        # (6t^3+1)^3 + (1-6t^3)^3 + (-6t^2)^3 = 2.
        for t,scale in ((65,1),(100,1),(70,8)):
            x=(6*t**3+1)*scale; y=-6*t**2*scale; z=(1-6*t**3)*scale
            n=2*scale**3; d=x+y
            self.assertEqual(x**3+y**3+z**3,n)
            m.init_worker(threading.Event(),1000000,'segmented',engine='optimized')
            roots=m.FACTORIZATION.roots(n,d)
            actual=m.search_modulus(n,d,abs(z),abs(z),roots,False,m.floor_cube_root(n))
            self.assertIsNotNone(actual)
            self.assertEqual(sum(v**3 for v in actual),n)
            m.ENGINE='previous'
            self.assertEqual(m.search_modulus(n,d,abs(z),abs(z),roots,False,m.floor_cube_root(n)),actual)

    def test_batch_and_stop(self):
        jobs=[(n,'a',1,250,0,5000) for n in (1001,1015,114,1002)]
        jobs += [(1015,'a',251,400,0,5000),(114,'b',1,100,5001,6000)]
        m.init_worker(threading.Event(),1000000,'segmented',engine='previous')
        expected=m.worker_batch(jobs)
        m.init_worker(threading.Event(),1000000,'segmented',engine='optimized')
        self.assertEqual(m.worker_batch(jobs),expected)
        m.STOP.set()
        self.assertTrue(all(not complete for _,_,complete in m.worker_batch(jobs)))

    def test_coverage_policy(self):
        for d,z in ((10,100),(1000,10000),(1000000,10000000),(2000000,20000000)):
            state={'last':None,'numbers':{'1001':{'d':0,'z':-1}}}
            args=SimpleNamespace(d_max=d,z_max=0,growth=2,z_growth=2,d_limit=None,z_limit=None,stage_policy='fixed')
            state['last']=[d//2,z//2]
            fixed=m.choose_target(state,args)
            args.stage_policy='coverage'; reduced=m.choose_target(state,args)
            self.assertLessEqual(reduced[1],fixed[1])
            for n in (1,1001,10000,10**9):
                self.assertEqual(m.coverage_bounds(*fixed,n)[0],m.coverage_bounds(*reduced,n)[0])
        state={'last':[100,1000],'numbers':{'1001':{'d':100,'z':1000}}}
        args.z_limit=999
        with self.assertRaises(ValueError): m.choose_target(state,args)

if __name__=='__main__': unittest.main()
