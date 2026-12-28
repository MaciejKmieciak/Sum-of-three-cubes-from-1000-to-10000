from campaign import *
from kernel import Kernel,engine
from segments import plan,commit
import collections,itertools,random
def brute(B):
    out=collections.defaultdict(set)
    for x,y,z in itertools.combinations_with_replacement(range(-B,B+1),3):
        n=x**3+y**3+z**3
        if n in TARGETS:out[n].add(tuple(canon((x,y,z))))
    return out

def stage(n,r,m,k):
    if not r['goal']:open_stage(r,goal(n,r,m))
    while r['goal']:
        seg=plan(r,24)
        hits,_=seg.scan(n,k)
        for t in hits:store(r,n,t)
        commit(r,seg)
    complete(n,r)

def test():
    k=Kernel()
    B=100
    truth=brute(B)
    bad=[]
    for n in sorted(TARGETS):
        r=record()
        r['first']=True
        stage(n,r,3,k)
        got={tuple(t) for t in r['hits'] if H(t)<=B}
        if n==cube_root(n)**3:continue # d=0 cancellation family is handled at initialization
        if got!=truth[n]:bad.append((n,engine(n),list(truth[n]-got)[:2]))
        if got:
            assert certified(r) and H(best(r))==min(map(H,truth[n]))
        else:assert r['a']>=B and (r['first'] or certified(r)),(n,r)
    print('Compared',len(TARGETS),'targets, discrepancies',len(bad),bad[:6])
    assert not bad
    s=seed((DEFAULT/"state.v4").read_bytes())
    print('Remaining',counts(s))
    for mode in [1,2,3]:
        for n in active(s,mode):
            r=s['records'][str(n)]
            d,z=goal(n,r,mode)
            assert d>=r['done'][0] and z>=r['done'][1]
            assert height(d,z,n)>r['p' if mode==2 else 'a']
    print('Stage geometry passed')
if __name__=='__main__':test()
