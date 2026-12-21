import argparse
from state import (Path,DEFAULT,ROOT,load,save,parse_bounds,engine,family,bounds,next_goal,
                    lock,backup,zipfile,decode,initialize,require)
from scheduler import forecasts,calibrate,refresh_timings
def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['status','backup','restore','export','calibrate'])
    p.add_argument('--data',type=Path,default=DEFAULT)
    p.add_argument('--bounds',type=Path,default=ROOT/'bounds.json')
    p.add_argument('--zip',type=Path,default=Path('results.zip'))
    p.add_argument('--top',type=int,default=32)
    a=p.parse_args()
    if a.action=='backup':return backup(a.data,a.zip,a.bounds)
    if a.action=='restore':
        with zipfile.ZipFile(a.zip) as f:
            require(f.testzip() is None,'Bad backup')
            s=decode(f.read('data/state.v4'))
            cfg=f.read('bounds.json')
        initialize(a.data,s,parse_bounds(cfg))
        (a.data/'restored_bounds.json').write_bytes(cfg)
        print('Restored. Use --bounds',a.data/'restored_bounds.json','to use the saved configuration.')
        return
    if a.action in ('export','calibrate'):
        with lock(a.data):
            s=load(a.data)
            if a.action=='calibrate':calibrate(s)
            save(a.data,s,config=bounds(a.bounds))
        return
    c=bounds(a.bounds);s=load(a.data)
    refresh_timings(s)
    if any('probe' not in r for r in s['pending'].values()):
        print('Provisional ranking until calibration or first run.')
    print('Solved',len(s['solutions']),'unresolved',len(s['pending']),'prime cutoff',s['cutoff'])
    for i,(n,f) in enumerate(list(forecasts(s,c).items())[:a.top],1):
        r=s['pending'][str(n)];j=r['jobs'][0] if r['jobs'] else None
        print(f"{i:3} {n} {engine(n):11} rho_eff={f['rho_eff']:.6f} P={f['probability']:.3%} E_CPU_h={f['cpu_hours']:.3g} score={f['per_hour']:.5g} {f['model']}",'done',r['done'],
              'active' if j else 'planned',next_goal(r,c[family(n)]),'next',j or '-')
if __name__=='__main__':main()
