import itertools, random, unittest, tempfile, subprocess, sys, json, csv
from pathlib import Path
import numpy as np
import main_bs_auto_hybrid as c
from reciprocity import admissible, cube_free_part, prime_data, symbol, three_mask

class SearchTests(unittest.TestCase):
    def test_roots(self):
        f=c.SegmentedFactorization()
        for n in (3,6,42,1020,1164,767):
            for d in range(1,151):
                expected={r for r in range(d) if (r**3-n)%d==0 and (d%3 or (r**3-n)%(3*d)==0)}
                self.assertEqual(set(c.optimized_roots_from_plan(n,f.plan(d))),expected)

    def test_modular_product(self):
        rng=random.Random(813)
        for a,k in [(c.L-1,c.L-1),(c.L-1,-10**15),(c.L-1,10**15)]+[(rng.randrange(c.L),rng.randrange(-10**15,10**15)) for _ in range(1000)]:
            self.assertEqual(int(c.mul_residue_by_k(a,k)),a*k%c.L)

    def test_compiled_screening_exact(self):
        rng=random.Random(32)
        ds=[1,100,2_000_000,100_000_007,1_000_000_007,10**12+39,10**14+31]+[rng.randrange(1,10**12) for _ in range(40)]
        filters=[(64,c.QR64),(63,c.QR63),(65,c.QR65),(11,c.QR11),(17,c.QR17),(19,c.QR19),(23,c.QR23),(31,c.QR31)]
        for d in ds:
            r=rng.randrange(min(d,10000)); n=pow(r,3,d)
            if n>10**12: r=1; n=1
            for zmin,zmax in [(0,min(d*64,10**15)),(min(d*3,10**15),min(d*31,10**15))]:
                initial=np.array([((n-r**3)//d)%c.L],dtype=np.int64) if d>c.DIRECT_CUBE_LIMIT else c.EMPTY_INT64
                hits=list(map(int,c.compiled_hybrid_candidates(n,d,zmin,zmax,np.array([r],dtype=np.int64),c.floor_cube_root(n),200,initial,np.ones((81,81),dtype=np.bool_))))
                exp=[]
                for lo,hi in c.z_intervals(zmin,zmax):
                    for z in range(lo+(r-lo)%d,hi+1,d):
                        v=(4*abs((n-z**3)//d)-d*d)%c.L
                        if v%3==0 and (v//3)%4==d%2 and all(qr[(v//3)%m] for m,qr in filters): exp.append(z)
                self.assertEqual(hits,exp,(n,d,zmin,zmax))

    def test_known_solutions_all_permutations(self):
        triples=[(1,1,1),(4,4,-5),(-80538738812075974,80435758145817515,12602123297335631),(-385495523231271884,383344975542639445,98422560467622814),(143075750505019222645,-143070303858622169975,-6941531883806363291),(-74924259395610397,72054089679353378,35961979615356503)]
        triples.extend(itertools.product(range(-10,11),repeat=3))
        count=0
        for x,y,z in triples:
            n=x**3+y**3+z**3
            if n<=0 or n%9 not in (3,6) or prime_data(n) is None: continue
            for a,b,w in set(itertools.permutations((x,y,z))):
                d=abs(a+b)
                self.assertTrue(admissible(n,d,w),(n,a,b,w))
                self.assertTrue(three_mask(n)[d%81,w%81]); count+=1
        self.assertGreater(count,100)

    def test_admissibility_against_direct_enumeration(self):
        rng=random.Random(17)
        for n in (3,6,15,21,33,42,57,75,147,1020,1167,9993):
            f=prime_data(n)
            if f is None: continue
            eps=1 if n%9==3 else -1
            for _ in range(25 if n<200 else 5):
                d=rng.randrange(1,27*n); z=rng.randrange(-27*n,27*n)
                s=-eps*(1 if d%3==1 else -1)*d
                expected=False
                if d%3 and z%3==eps%3 and (n-z**3)*s>0:
                    for x in range(eps%3,27*n,3):
                        y=s-x
                        if (x**3+y**3+z**3-n)%(81*n): continue
                        ok=True
                        for a,b in ((x,y),(x,z),(y,z)):
                            t=eps*((b-a)//3)%3
                            for p,e,omega in f:
                                v=symbol(p,omega,a%p,b%p)
                                if v==3: t=0; break
                                t=(t+e*v)%3
                            if t: ok=False; break
                        if ok: expected=True; break
                self.assertEqual(admissible(n,d,z),expected,(n,d,z))

    def test_long_stride_known_solution(self):
        x,y,z=569936821221962380720,-569936821113563493509,-472715493453327032
        n=3; d=abs(x+y); r=z%d
        ok,*xyz=c.search_d_hybrid(n,d,z-100*d,z+100*d,r,c.floor_cube_root(n))
        self.assertTrue(ok)
        self.assertEqual(sum(t**3 for t in xyz),n)

    def test_startup_scaling_preserves_active_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'solutions.csv').write_text('n,x,y,z\n9,1,2,0\n10,1,1,2\n')
            record={'d':1,'z':1,'a':1,'b':0}
            state={'version':2,'last':[1,1],'target':[2,4],'scope':[8,11],'numbers':{'8':dict(record),'11':dict(record)}}
            (folder/'progress_bs_auto.json').write_text(json.dumps(state))
            run=subprocess.run([sys.executable,str(Path(c.__file__)), '--directory',tmp,'--n-min','8','--n-max','11','--d-limit','1','--workers','1'],capture_output=True,text=True,check=True)
            updated=json.loads((folder/'progress_bs_auto.json').read_text())
            self.assertEqual(updated['target'],[2,4])
            self.assertEqual(updated['numbers'],{'11':record})
            with (folder/'solutions.csv').open() as f:
                rows=list(csv.DictReader(f))
            self.assertEqual({int(r['n']) for r in rows},{8,9,10})
            for r in rows: self.assertEqual(sum(int(r[k])**3 for k in ('x','y','z')),int(r['n']))

    def test_parallel_stage_against_exact_rectangle(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            cmd=[sys.executable,str(Path(c.__file__)),'--directory',tmp,'--n-min','20','--n-max','40','--workers','2','--block','2','--growth','1','--z-growth','1','--stages','1']
            for D,Z in ((5,20),(10,30)):
                subprocess.run(cmd+['--d-max',str(D),'--z-max',str(Z)],capture_output=True,text=True,check=True)
                with (folder/'solutions.csv').open() as f:
                    rows=list(csv.DictReader(f))
                found={int(r['n']) for r in rows}
                for r in rows: self.assertEqual(sum(int(r[k])**3 for k in ('x','y','z')),int(r['n']))
                expected={n for n in range(20,41) if n%9 not in (4,5) and (c.exact_cube_root(n,Z) is not None or any(c.verify_candidate(n,d,z) is not None for d in range(1,D+1) for z in range(-Z,Z+1)))}
                self.assertTrue(expected <= found)
                state=json.loads((folder/'progress_bs_auto.json').read_text())
                self.assertIsNone(state['target'])
                self.assertEqual(state['last'],[D,Z])
                for n,r in state['numbers'].items(): self.assertEqual(r,{'d':D,'z':Z,'a':D,'b':0})

    def test_cube_free(self):
        self.assertEqual(cube_free_part(5250),(5,42))
        self.assertEqual(cube_free_part(8160),(2,1020))
        self.assertEqual(cube_free_part(1000),(10,1))
        self.assertEqual(c.scaled_from_known(1000,{1:(0,0,1)}),(1,10,(0,0,10)))
        self.assertIsNone(c.scaled_from_known(1000,{}))

if __name__=='__main__': unittest.main()
