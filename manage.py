import argparse
from state import (Path,DEFAULT,ROOT,load,save,ranked,engine,family,bounds,next_goal,
                    lock,backup,zipfile,decode,initialize,require)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['status','backup','restore','export'])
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
        initialize(a.data,s)
        (a.data/'restored_bounds.json').write_bytes(cfg)
        print('Restored. Use --bounds',a.data/'restored_bounds.json','to use the saved configuration.')
        return
    if a.action=='export':
        with lock(a.data):save(a.data,load(a.data))
        return
    c=bounds(a.bounds);s=load(a.data)
    print('Solved',len(s['solutions']),'unresolved',len(s['pending']),'prime cutoff',s['cutoff'])
    for i,n in enumerate(ranked(s)[:a.top],1):
        r=s['pending'][str(n)];j=r['jobs'][0] if r['jobs'] else None
        print(f"{i:3} {n} {engine(n):11} rho={r['rho']:.7f}",'done',r['done'],
              'active' if j else 'planned',next_goal(r,c[family(n)]),'next',j or '-')
if __name__=='__main__':main()
