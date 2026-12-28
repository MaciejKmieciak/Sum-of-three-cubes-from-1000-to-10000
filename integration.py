"""End-to-end tests, using disposable data only."""
import subprocess,sys,tempfile,shutil
from campaign import *
from tests import stage,Kernel
from segments import plan,commit
from state import lock
def call(*args):
    out=subprocess.check_output([sys.executable,*map(str,args)],cwd=ROOT,text=True)
    return out

def test():
    k=Kernel()
    baseline=seed((DEFAULT/'state.v4').read_bytes())
    # Force a known taller candidate to be seen before the minimum.
    r=record();r['first']=True
    n=next(n for n in sorted(TARGETS) if len(baseline['records'][str(n)]['hits'])>1 and
           H(best(baseline['records'][str(n)]))<100 and n!=cube_root(n)**3 and
           H(baseline['records'][str(n)]['hits'][-1])>100)
    store(r,n,baseline['records'][str(n)]['hits'][-1])
    assert eligible(r,3)
    stage(n,r,3,k)
    assert certified(r) and len(r['hits'])>=2 and not eligible(r,3)
    # Test the union of two successive rectangular searches against a fresh scan.
    for n in (1020,1024,1131,1144,1320,9312,9847,1002,1004,1007):
        r=record()
        for d,z in ((90,400),(5000,22000)):
            open_stage(r,[d,z])
            while r['goal']:
                seg=plan(r,257)
                hits,_=seg.scan(n,k)
                for t in hits:store(r,n,t)
                commit(r,seg)
            complete(n,r)
        assert set(map(tuple,r['hits']))==k.scan(n,1,d,0,z,1,d)[0],n
    with tempfile.TemporaryDirectory(dir=ROOT) as td:
        tmp=Path(td)
        folder=tmp/'active'
        folder.mkdir()
        shutil.copy(DEFAULT/'state.v4',folder)
        for mode in (1,2):
            # Synthetic queues; no fake solution or bound needed.
            import run,argparse
            subset={'records':{},'blocks':0}
            for m in (mode,3):
                n=next(i for i in sorted(TARGETS) if i not in (int(j) for j in subset['records']) and
                       H(best(baseline['records'][str(i)]) or [1000])<100 and
                       math.gcd(*(best(baseline['records'][str(i)]) or [2]))==1 and
                       any(math.gcd(*t)>1 for t in baseline['records'][str(i)]['hits']))
                v=record()
                if m==3:v['first']=True
                else:store(v,n,next(t for t in baseline['records'][str(n)]['hits'] if math.gcd(*t)>1))
                subset['records'][str(n)]=v
            run.run(subset,argparse.Namespace(mode=mode,workers=2,seconds=10,interval=10,data=folder))
            assert subset['mode']==3 and not active(subset,3) and not active(subset,mode)
        save(folder,baseline)
        for mode in (1,2,3):
            call('run.py','--workers',2,'--seconds',.6,'--mode',mode,'--data',folder)
        out=tmp/'snapshot.zip'
        call('manage.py','backup','--zip',out,'--data',folder)
        call('manage.py','restore','--zip',out,'--data',tmp/'copy')
        assert read(folder)==read(tmp/'copy')
        broken=bytearray((folder/FILE).read_bytes());broken[-2]^=1
        try:parse(bytes(broken))
        except ValueError:pass
        else:raise AssertionError('Checksum ignored')
    print('Integration checks passed')
if __name__=='__main__':test()
