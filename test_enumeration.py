import json,tempfile,threading,unittest,subprocess,sys,argparse
from fractions import Fraction
from pathlib import Path
from sympy import factorint
from enumeration import primes_in
import main_bs_auto_hybrid as m

class EnumerationTests(unittest.TestCase):
    def test_lpf_enumeration_exact(self):
        enum=m.Enumerator(m.prime_power_cube_roots,m.local_admissible,threading.Event())
        for n in (1,3,8,27,1020,1068,2131,5889):
            for lo,hi in ((1,250),(231,600),(995,1400)):
                actual={}
                for p in (1,*primes_in(2,hi)):
                    for d,roots in enum.for_prime(n,p,lo,hi):
                        self.assertNotIn(d,actual)
                        self.assertEqual(p,max(factorint(d),default=1))
                        actual[d]=set(roots)
                expected={d:{r for r in range(d) if (r**3-n)%(3*d if d%3==0 else d)==0} for d in range(lo,hi+1) if m.local_admissible(n,d)}
                self.assertEqual(actual,{d:r for d,r in expected.items() if r})

    def test_migration_complement(self):
        state={'version':2,'last':[5,20],'target':[11,30],'scope':[1020,1020],
               'numbers':{'1020':{'d':5,'z':20,'a':8,'b':2}}}
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'p.json';path.write_text(json.dumps(state))
            state=m.load_state(path,True)
        self.assertEqual(state['version'],3)
        r=state['numbers']['1020'];self.assertEqual(r,{'d':5,'z':20,'a':8,'b':2})
        def pairs(jobs):
            out=set()
            for n,phase,pl,ph,dl,dh,zl,zh in jobs:
                for d in range(dl,dh+1):
                    if pl<=max(factorint(d),default=1)<=ph:
                        for z in range(zl,zh+1):
                            self.assertNotIn((d,z),out);out.add((d,z))
            return out
        expected={(d,z) for d in range(1,12) for z in range(31) if not (d<=5 and z<=20 or 6<=d<=8 or d<=2 and z>20)}
        jobs=list(m.jobs_for_stage(state,{1020},11,30,3));self.assertEqual(pairs(jobs),expected)
        r['pa']=3;r['pb']=2
        committed=pairs([j[:2]+(j[2],min(j[3],3 if j[1]=='a' else 2))+j[4:] for j in jobs if j[2]<= (3 if j[1]=='a' else 2)])
        self.assertEqual(pairs(m.jobs_for_stage(state,{1020},11,30,5)),expected-committed)

    def test_prime_segments(self):
        from sympy import primerange
        for lo,hi in ((1,400),(32760,32900),(10**8-100,10**8+100),(10**9-100,10**9+100),(10**12-1000,10**12-1)):
            self.assertEqual(list(primes_in(lo,hi)),list(map(int,primerange(lo,hi+1))))

    def test_default_ratio_and_old_z(self):
        args=argparse.Namespace(d_max=10000,z_max=0,growth=2,z_growth=2,d_limit=None,z_limit=None,stage_policy='ratio',z_over_d=m.DEFAULT_Z_OVER_D)
        state={'last':[81920000,397092631],'numbers':{'1020':{'d':81920000,'z':397092631,'a':81920000,'b':0}}}
        self.assertEqual(m.DEFAULT_Z_OVER_D,Fraction(24,1))
        self.assertEqual(m.choose_target(state,args),[163840000,3932160000])
        state['numbers']['1020']['z']=10**10
        self.assertEqual(m.choose_target(state,args),[163840000,10**10])

    def test_resume_v3_nonzero_prime_cursors(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'solutions.csv').write_text('n,x,y,z\n1,0,0,1\n')
            state={'version':3,'last':[5,20],'target':[11,30],'scope':[1020,1020],
                   'numbers':{'1020':{'d':5,'z':20,'a':8,'b':2,'pa':3,'pb':2}}}
            (p/'progress_bs_auto.json').write_text(json.dumps(state))
            result=subprocess.run([sys.executable,str(Path(m.__file__)),'--directory',td,'--n-min','1020','--n-max','1020','--workers','2','--stages','1','--block','2'],capture_output=True,text=True,timeout=90)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            final=json.loads((p/'progress_bs_auto.json').read_text())
            self.assertEqual(final['last'],[11,30]);self.assertEqual(final['version'],3)
            self.assertEqual(final['numbers']['1020'],{'d':11,'z':30,'a':11,'b':0})
            self.assertEqual((p/'solutions.csv').read_text(),'n,x,y,z\n1,0,0,1\n')
            self.assertEqual(list(p.glob('v2-backup-*')),[])
