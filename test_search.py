"""Independent mathematical checks and a small end-to-end resume test."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from sympy import factorint
import main_bs_auto_hybrid as m


class SearchTests(unittest.TestCase):
    def test_prime_power_roots(self):
        for p in (2, 3, 5, 7, 11, 13, 19, 31):
            q = p
            while q <= 500:
                expected = [[] for _ in range(q)]
                for r in range(q):
                    expected[pow(r, 3, q)].append(r)
                for a, roots in enumerate(expected):
                    self.assertEqual(m.prime_power_cube_roots(a, p, q), tuple(roots))
                q *= p

    def test_factorization_and_crt(self):
        engine = m.SegmentedFactorization(segment_size=32)
        for d in list(range(1, 251)) + [1000003*1000033, 2**67, 3**41, 101**10]:
            plan = engine.plan(d)
            self.assertEqual([(p,q) for p,q,_,_ in plan],
                             [(int(p),int(p**e)) for p,e in sorted(factorint(d).items())])
            if d <= 250:
                for n in (-17, 0, 1, 8, 27, 114, 1001, 1015):
                    modulus = 3*d if d%3 == 0 else d
                    expected = [r for r in range(d) if pow(r,3,modulus) == n%modulus]
                    self.assertEqual(sorted(m.optimized_roots_from_plan(n, plan)), expected)

    def test_local_sieve(self):
        allowed = {((x**3+y**3+z**3)%27, sign*(x+y)%27)
                   for x in range(27) for y in range(27) for z in range(27) for sign in (-1,1)}
        for n in range(27):
            for d in range(27):
                self.assertEqual(m.local_admissible(n,d), (n,d) in allowed)

    def test_large_solutions(self):
        m.init_worker(threading.Event())
        for t in (65, 100, 300):
            x, y, z = 6*t**3+1, -6*t**2, 1-6*t**3
            n, d = 2, x+y
            self.assertEqual(x**3+y**3+z**3,n)
            roots = m.optimized_roots_from_plan(n, m.FACTORIZATION.plan(d))
            actual = m.search_modulus(n,d,abs(z),abs(z),roots,False,m.floor_cube_root(n))
            self.assertIsNotNone(actual)
            self.assertEqual(sum(v**3 for v in actual),n)

    def test_remaining_work(self):
        state = {'numbers': {'1001': {'d':100,'z':1000,'a':150,'b':20},
                             '1015': {'d':100,'z':1000,'a':200,'b':100}}}
        self.assertEqual(m.remaining_stage_work(state,{1001,1015},200,2000),130)
        self.assertEqual(m.remaining_stage_work(state,{1015},200,2000),0)

    def test_resume_and_output(self):
        def run(folder, stages):
            return subprocess.run([sys.executable,str(Path(m.__file__)),
                '--directory',str(folder),'--n-min','1001','--n-max','1150',
                '--d-max','150','--z-max','1500','--workers','2','--block','37',
                '--stages',str(stages),'--checkpoint-blocks','100'],
                check=True,capture_output=True,text=True).stdout
        with tempfile.TemporaryDirectory() as root:
            a,b = Path(root)/'continuous',Path(root)/'resumed'
            run(a,2)
            run(b,1)
            output=run(b,1)
            for name in ('solutions.csv','progress_bs_auto.json','unresolved.txt'):
                self.assertEqual((a/name).read_bytes(),(b/name).read_bytes(),name)
            state=json.loads((b/'progress_bs_auto.json').read_text())
            self.assertEqual(state['last'],[300,3000])
            self.assertIsNone(state['target'])
            with (b/'solutions.csv').open() as f:
                rows=list(csv.DictReader(f))
            self.assertTrue(rows)
            for row in rows:
                self.assertEqual(sum(int(row[k])**3 for k in ('x','y','z')),int(row['n']))
            self.assertIn('Found this run: 0',output)
            self.assertIn('Last completed stage: D=150, Z=1,500',output)
            self.assertIn('Stage pairs remaining:',output)
            self.assertIn(f'Solved: {len(rows):,}/',output)

    def test_missing_csv_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'progress_bs_auto.json'
            path.write_text('{}')
            with self.assertRaises(ValueError):
                m.load_state(path,False)


if __name__ == '__main__':
    unittest.main()
