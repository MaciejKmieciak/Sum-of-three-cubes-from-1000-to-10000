"""Regression tests for the exact search and the V4 wheel."""
import argparse
import csv
import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import threading
import unittest
from fractions import Fraction

import numpy as np
import main_bs_auto_hybrid as m
import auxiliary as a
from reciprocity import admissible, cube_free_part, prime_data


class SearchTests(unittest.TestCase):
    def test_cube_roots(self):
        from sympy import factorint
        enum=m.Enumerator(m.prime_power_cube_roots,lambda n,d:True,threading.Event())
        for d in range(1,151):
            p=max(factorint(d),default=1)
            for n in range(1,31):
                expected={r for r in range(d) if (r**3-n)%(3*d if d%3==0 else d)==0}
                actual={r for _,roots in enum.for_prime(n,p,d,d) for r in roots}
                self.assertEqual(actual,expected)

    def test_modular_product(self):
        rng=random.Random(15)
        for _ in range(1000):
            x=rng.randrange(m.L);k=rng.randrange(-10**15,10**15)
            self.assertEqual(m.mul_residue_by_k(x,k),x*k%m.L)

    def test_wheel_matches_v3(self):
        rng=random.Random(121)
        for i in range(180):
            d=rng.choice([rng.randrange(1,10000),rng.randrange(10**14,10**15),10**35+3,1,3,7,64])
            r=rng.randrange(d);n=r**3%d+d*rng.randrange(1,20)
            z=r+rng.choice([-1,1])*d*rng.randrange(100,10**9);sign=1 if z<0 else -1
            stride=rng.choice([1,81,3,11]);count=rng.choice([1,31,499,2048,8192,100000])
            expected=m.large_integer_sieve(*m.sieve_parameters(n,d,z,stride),sign,count)
            actual=a.wheel_candidates(*a.polynomial(n,d,z,stride,sign),d%2,count)
            np.testing.assert_array_equal(actual,expected)

    def test_wheel_exact_independent(self):
        rng=random.Random(513)
        for i in range(50):
            d=rng.randrange(1,500);r=rng.randrange(d);n=r**3%d+7*d
            z0=r+d*rng.randrange(1000,10000);stride=rng.choice([1,81]);count=3000
            actual=set(map(int,a.wheel_candidates(*a.polynomial(n,d,z0,stride,-1),d%2,count)))
            expected=set()
            for k in range(count):
                z=z0+k*d*stride;v=4*((z**3-n)//d)-d*d
                if v%3:continue
                q=v//3
                if q%4==d%2 and all(q%p in {x*x%p for x in range(p)} for p in (64,63,65,11,17,19,23,31)):
                    expected.add(k)
            self.assertEqual(actual,expected)

    def test_short_compiled(self):
        rng=random.Random(431)
        for i in range(60):
            d=rng.randrange(10**12,10**14);r=rng.randrange(d);n=r**3%d
            # Use n<=1e12 as required by the compiled kernel.
            if n>m.COMPILED_N_LIMIT:n=1;r=1
            zmax=d*rng.randrange(2,10);zmin=rng.randrange(zmax)
            hits=m.compiled_hybrid_candidates(n,d,zmin,zmax,np.array([r],dtype=np.int64),m.floor_cube_root(n),64,np.array([((n-r**3)//d)%m.L],dtype=np.int64),m.three_mask(n))
            expected=[]
            for lo,hi in m.z_intervals(zmin,zmax):
                for z in range(lo+(r-lo)%d,hi+1,d):
                    q,rem=divmod(4*abs((n-z**3)//d)-d*d,3)
                    if not rem and m.three_mask(n)[d%81,z%81] and q%4==d%2 and all(q%p in {x*x%p for x in range(p)} for p in (64,63,65,11,17,19,23,31)):
                        expected.append(z)
            self.assertEqual(list(hits),expected)

    def test_large_solution(self):
        n=3;x=569936821221962380720;y=-569936821113563493509;z=-472715493453327032
        self.assertEqual(x**3+y**3+z**3,n)
        d=abs(x+y);self.assertTrue(admissible(n,d,z))
        # Long interval, including >2048 points in each surviving 81-adic class.
        found=m.search_d_hybrid(n,d,z-200000*d,z+200000*d,z%d,m.floor_cube_root(n))
        self.assertTrue(found[0]);self.assertEqual(sum(t**3 for t in found[1:]),n)

    def test_brute_rectangles(self):
        m.STOP=threading.Event();m.ENUMERATOR=m.Enumerator(m.prime_power_cube_roots,m.local_admissible,m.STOP)
        for n in range(1,60):
            if n%9 in (4,5):continue
            for lo,hi in [(0,40),(20,70)]:
                expected=any(m.verify_candidate(n,d,z) is not None for d in range(1,20) for z in range(-hi,hi+1) if abs(z)>=lo and (n-z**3)%d==0)
                actual=m.worker_batch([(n,'a',1,19,1,19,lo,hi)])[0]
                self.assertTrue(actual[2]);self.assertEqual(bool(actual[1]),expected)

    def test_cube_scaling_and_reciprocity(self):
        self.assertEqual(cube_free_part(2*6**3),(6,2))
        self.assertEqual(m.scaled_from_known(54,{2:(0,1,1)})[2],(0,3,3))
        with open(Path(__file__).with_name('known_bases.csv'),newline='') as f:
            for row in csv.DictReader(f):
                n,x,y,z=(int(row[k]) for k in ('n','x','y','z'))
                self.assertEqual(x**3+y**3+z**3,n)
                if prime_data(n) is not None:
                    for u,v,w in itertools.permutations((x,y,z)):
                        if u+v:self.assertTrue(admissible(n,abs(u+v),w))

    def test_ratio_policy(self):
        args=argparse.Namespace(d_max=10000,z_max=0,growth=2,z_growth=2,d_limit=None,z_limit=None,stage_policy='ratio',z_over_d=Fraction(97,20))
        state={'last':None,'numbers':{}}
        self.assertEqual(m.choose_target(state,args),[10000,48500])
        state={'last':[81920000,397092631],'numbers':{'1020':{'d':81920000,'z':397092631}}}
        self.assertEqual(m.choose_target(state,args),[163840000,794624000])
        state['numbers']['1020']['z']=10**9
        self.assertEqual(m.choose_target(state,args),[163840000,10**9])
        args.d_limit=100000000
        self.assertEqual(m.choose_target(state,args),[100000000,10**9])
        args.z_limit=999999999
        with self.assertRaises(ValueError):m.choose_target(state,args)

    def test_active_resume_and_spawn(self):
        # Existing active stage must take precedence even with a new ratio.
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'solutions.csv').write_text('n,x,y,z\n1,0,0,1\n')
            state={'version':2,'last':[1,1],'target':[3,4],'scope':[1020,1020],
                   'numbers':{'1020':{'d':1,'z':1,'a':2,'b':0}}}
            (p/'progress_bs_auto.json').write_text(json.dumps(state))
            jobs=list(m.jobs_for_stage(state,{1020},3,4,1))
            self.assertEqual(jobs,[(1020,'a',i,i,3,3,0,4) for i in range(1,4)]+[(1020,'b',1,1,1,1,2,4)])
            result=subprocess.run([sys.executable,str(Path(m.__file__)),'--directory',td,'--n-min','1020','--n-max','1020','--workers','2','--stages','1','--block','1','--z-over-d','5'],capture_output=True,text=True,timeout=90)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            final=json.loads((p/'progress_bs_auto.json').read_text())
            self.assertEqual(final['version'],3);self.assertEqual(final['last'],[3,4]);self.assertIsNone(final['target'])
            self.assertEqual(final['numbers']['1020'],{'d':3,'z':4,'a':3,'b':0})
            self.assertEqual((p/'solutions.csv').read_text(),'n,x,y,z\n1,0,0,1\n')

    def test_stop(self):
        stop=threading.Event();stop.set()
        self.assertEqual(m.search_d_hybrid(1020,1,10000,100000000,0,10,stop),(False,0,0,0))

if __name__=='__main__':unittest.main()
