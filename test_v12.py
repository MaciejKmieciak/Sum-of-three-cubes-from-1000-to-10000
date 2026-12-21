"""Small deterministic tests. Optional integration uses a disposable checkpoint."""

from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
import math
import os
import tempfile
import unittest
from pathlib import Path
from scheduler import effective, forecasts, learn, start_clock, refresh_timings, smooth_table
from state import (ROOT,bounds,open_stage,decode,load,initialize,backup,
                   zipfile)
from run import serve, discoveries_line, report, record_solution
from kernel import Kernel

def record(rho=.2):
    return dict(rho=rho,done=[100000,1000000],goal=None,jobs=[],stages=0,
                probe=[.012,.008])

class Tests(unittest.TestCase):
    def setUp(self):
        self.c=bounds(ROOT/'bounds.json')
        self.s={'pending':{'3211':record(.27),'5317':record(.19)}}

    def test_refresh(self):
        r=record()
        open_stage(r,[200000,2000000])
        r['jobs'][0]['p']=123
        start_clock(r)
        r.update(rate=1.5,samples=2,last_cpu_seconds=60.)
        s={'bs_timing_version':12,'pending':{n:deepcopy(r) for n in ('6108','3211','9847','8160')}}
        refresh_timings(s)
        for key in ('6108','8160'):
            self.assertEqual(s['pending'][key],r)
        bs=s['pending']['3211']
        self.assertEqual(bs,s['pending']['9847'])
        self.assertEqual(bs,{k:r[k] for k in ('done','goal','jobs','stages','rho')})
        bs['probe']=[.01,.01]
        start_clock(bs)
        bs['clock']['seconds']=17.
        snapshot=deepcopy(s)
        refresh_timings(s)
        self.assertEqual(s,snapshot)

    def test_discoveries(self):
        s={'pending':{'1002':record(),'8016':record()},'solutions':{}}
        hits=list(record_solution(s,1002,[10,1,1]))
        self.assertEqual(hits,[1002,8016])
        self.assertFalse(record_solution(s,1002,[10,1,1]))
        output=StringIO()
        with redirect_stdout(output):
            for _ in range(2):
                report(s,{},32,{},30,smooth_table(),hits)
        self.assertEqual(output.getvalue().count('Discoveries this run (2)  1002, 8016'),2)
        self.assertEqual(output.getvalue().count('W32 idle'),2)
        self.assertIn('none',discoveries_line([]))

    def test_native_solution(self):
        k=Kernel()
        for low in (0,193):
            hit,_=k.scan(1005,22,22,low,193,11,11)
            self.assertIsNotNone(hit)

    def test_probability_cost(self):
        f=forecasts(self.s,self.c)[3211]
        lam=.27*math.log(2)
        self.assertAlmostEqual(f['probability'],1-2**(-.27),places=5)
        self.assertAlmostEqual(f['cpu_hours']*3600,.02*(1-math.exp(-lam))/lam,places=6)
        self.assertAlmostEqual(f['per_hour'],lam*3600/.02,places=2)
        self.assertLess(f['cpu_hours']*3600,.02)

    def test_conditional(self):
        r=record()
        for n in (7368,7800):
            self.assertAlmostEqual(effective(self.s,n,r,[200000,2000000])[0],.2*3/7)
        self.s['pending']['1020']=record()
        self.assertAlmostEqual(effective(self.s,8160,r,[200000,2000000])[0],.1,places=5)
        self.assertAlmostEqual(effective(self.s,8160,r,[400000,4000000])[0],.15,places=5)
        r['done']=[500000000000000000,2500000000000000000]
        self.assertEqual(effective(self.s,7368,r,[10**18,5*10**18])[0],.2)

    def test_completion_and_learning(self):
        r=self.s['pending']['3211']
        self.assertEqual(next(iter(forecasts(self.s,self.c))),3211)
        open_stage(r,[200000,2000000])
        start_clock(r)
        r['clock']['seconds']=.04
        r.update(done=r['goal'],goal=None,jobs=[])
        learn(r)
        self.assertAlmostEqual(r['rate'],2.)
        f=forecasts(self.s,self.c)
        self.assertEqual(next(iter(f)),5317)
        self.assertEqual(f[5317]['model'],'engine')
        self.assertEqual(f[3211]['model'],'target')
        self.assertNotIn('clock',r)

    def test_partial(self):
        r=self.s['pending']['3211']
        a=forecasts(self.s,self.c)[3211]
        open_stage(r,[200000,2000000])
        r['jobs'].pop(0)
        start_clock(r)
        b=forecasts(self.s,self.c)[3211]
        self.assertLess(b['probability'],a['probability'])
        self.assertLess(b['cpu_hours'],a['cpu_hours'])
        self.assertAlmostEqual(r['clock']['fraction'],1/3,places=5)

    @unittest.skipUnless(os.getenv('CHECK_DATA'),'Set CHECK_DATA to a campaign data folder')
    def test_native_stages(self):
        source=Path(os.environ['CHECK_DATA'])
        s=load(source)
        refresh_timings(s)
        # Keep the real target set but replace coverage in memory for a short run.
        for key in s['pending']:
            r=s['pending'][key]=record()
            r['done']=[400000,4000000]
        selected=list(s['pending'])[:2]
        for key in selected:s['pending'][key]=record()
        for profile in self.c.values():
            profile.update(min_d=1,min_z=0,ratio=10,max_d=400000,max_z=4000000)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'trial'
            initialize(folder,s,self.c)
            serve(folder,1,self.c,30)
            final=load(folder)
            for key in selected:
                r=final['pending'][key]
                self.assertEqual(r['samples'],2)
                self.assertEqual(r['done'],[400000,4000000])
                self.assertGreater(r['last_cpu_seconds'],0)
            out=Path(tmp)/'backup.zip'
            backup(folder,out,ROOT/'bounds.json')
            with zipfile.ZipFile(out) as z:
                self.assertEqual(decode(z.read('data/state.v4')),final)

if __name__=='__main__':unittest.main()
