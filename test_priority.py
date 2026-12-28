from campaign import *
from scheduler import ranking
from kernel import FLAG,Kernel
from state import open_stage
import run,copy

def test():
    raw=(DEFAULT/'state.v4').read_bytes()
    s=seed(raw)
    v13=decode(raw)['pending']
    for key,v in v13.items():
        r=s['records'][key]
        if v['goal']:
            assert r['jobs']==v['jobs'] and r['done']==v['done'] and r['goal']==v['goal']
            assert r['legacy'] and r['goal_cone']==195
        else:assert not r.get('legacy')
    for m in (1,2,3):
        targets=active(s,m)
        scores=ranking(s,m,targets)
        assert scores==sorted(scores)
        if m==3:assert sum(not x[0] for x in scores)==sum(bool(r['goal']) for r in v13.values())
        for group,sc,n,p,h in scores:
            assert h>0 and 0<=p<=1 and abs(sc+p/h)<1e-8
        _,_,n,_,_=scores[0]
        s['records'][str(n)]['rate']=1e10
        assert ranking(s,m,targets)[0][2]!=n
    run.kernel=Kernel()
    # This triple is invisible at Z=500 but included in the 195 cone.
    n=1034
    expected=run.kernel.scan(n,1,100,0,19500,1,100,top=500,new_c=195)[0]
    assert expected and not run.kernel.scan(n,1,100,0,500,1,100)[0]
    for backfill in [False,True]:
        r=record()
        r.update(first=True,legacy=True,discovery=True)
        open_stage(r,[100,500],195)
        if backfill:
            r['jobs'][0]['p']=99
            r['extra']=[[3,100,1,98]]
        while r['goal']:_,r,_=run.work(n,r,3)
        assert r['legacy_hit'] and not r['first'] and not certified(r)
        assert eligible(r,1) and not eligible(r,3)
        assert set(map(tuple,r['hits']))==expected
    r=record();r['first']=True
    open_stage(r,[100,500],195)
    _,r,_=run.work(n,r,3)
    assert r['first'] and not certified(r)
    print('V13 cursors, priority sensitivity, cone backfill and discovery checks passed')
if __name__=='__main__':test()
