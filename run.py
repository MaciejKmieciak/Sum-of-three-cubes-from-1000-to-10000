"""Resumable V14 campaign. Each worker owns a target until its slice ends."""
import argparse,time,signal,multiprocessing as mp
from scheduler import ranking,probe,start_clock,learn
from concurrent.futures import ProcessPoolExecutor,wait,FIRST_COMPLETED
from campaign import *
from state import lock
from segments import plan,commit
from kernel import Kernel,FLAG

def init(flag):
    global kernel
    signal.signal(signal.SIGINT,signal.SIG_IGN)
    signal.signal(signal.SIGTERM,signal.SIG_IGN)
    kernel=Kernel(flag)

def calibrate(n):
    try:return probe(n,kernel)
    except InterruptedError:return None

def work(n,r,m):
    require(eligible(r,m),f'Ineligible assignment: {n} mode {m}')
    end_time=time.monotonic()+1
    if not r['goal']:
        target=goal(n,r,m)
        require(target!=r['done'],f'Native range exhausted for {n}')
        open_stage(r,target)
    if 'clock' not in r:start_clock(r)
    cpu=time.process_time()
    blocks=0
    while r.get('extra'):
        a,b,p,last=r['extra'][0]
        top=r['goal'][1]
        end=min(last,p+(0 if p<=255 else 8191))
        try:
            hits,_=kernel.scan(n,a,b,top+1,b*195,p,end,split=r['done'][0],
                old_z=r['done'][1],old_c=r.get('cone',0),top=top,new_c=195)
        except InterruptedError:
            r['clock']['seconds']+=time.process_time()-cpu
            return n,r,blocks
        for t in hits:store(r,n,t)
        if end==last:r['extra'].pop(0)
        else:r['extra'][0][2]=end+1
        blocks+=1
        if not eligible(r,m) or kernel.flag.value or time.monotonic()>=end_time:
            r['clock']['seconds']+=time.process_time()-cpu
            return n,r,blocks
    while True:
        seg=plan(r,r.get('width',8192))
        start=time.monotonic()
        try:hits,_=seg.scan(n,kernel)
        except InterruptedError:break
        for t in hits:store(r,n,t)
        commit(r,seg)
        blocks+=1
        elapsed=time.monotonic()-start
        if seg.end>seg.p:
            r['width']=min(1048576,max(64,int((seg.end-seg.p+1)*min(2,.25/max(elapsed,.001)))))
        if not r['goal']:
            r['clock']['seconds']+=time.process_time()-cpu
            learn(r)
            complete(n,r)
            if r.pop('legacy',False):
                r['legacy_finished']=True
                # A completed legacy cone was fully archived. Future searches
                # may safely repeat the part outside its rectangular core.
                r.pop('cone',None);r.pop('extension_stamp',None)
                paused=r.pop('paused14',None)
                if paused and r['first']:r.update(paused)
            break
        if not eligible(r,m) or time.monotonic()>=end_time or kernel.flag.value:break
    if 'clock' in r:r['clock']['seconds']+=time.process_time()-cpu
    return n,r,blocks

def log(*args):print(time.strftime('%F %T UTC',time.gmtime()),*args,flush=True)
def run(s,args):
    ctx=mp.get_context('fork')
    flag=ctx.RawValue(FLAG,0)
    def stop(*_):flag.value=1
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    m=args.mode
    start=last=time.monotonic()
    future={}
    rec=s['records']
    queues={}
    def report(n,r,mode):
        t=best(r,'p' if mode==2 else 'a')
        require(t is not None and (mode!=1 or certified(r)),f'Premature result for {n}')
        if mode==3:
            # Persist the discovery and resumable cursor before announcing it.
            save(args.data,s)
            if m!=3 and eligible(r,m):
                queues[m].add(n)
        event='PRIMITIVE' if mode==2 else 'CERTIFIED MINIMUM' if certified(r) else 'DISCOVERY'
        log(event,n,t,'H',H(t),'overall minimum verified' if H(t)==r['a']+1
            else 'primitive minimum verified' if math.gcd(*t)==1 and H(t)==r['p']+1
            else 'minimum unverified')
    def prepare(mode):
        pending=[n for n in active(s,mode) if 'probe' not in rec[str(n)]]
        if pending:log('Calibrating',len(pending),'targets')
        last_save=time.monotonic()
        for i in range(0,len(pending),args.workers):
            if flag.value:break
            probes={n:pool.submit(calibrate,n) for n in pending[i:i+args.workers]}
            for n,f in probes.items():
                v=f.result()
                if v:
                    times,hits=v
                    target=rec[str(n)]
                    target.update(probe=times[:2],joint=times[2])
                    for t in hits:store(target,n,t)
                    if hits and not eligible(target,mode):
                        log('CALIBRATION HIT',n)
                        report(n,target,mode)
            if time.monotonic()-last_save>=args.interval:
                save(args.data,s)
                log('PROBES',min(i+args.workers,len(pending)),'/',len(pending))
                last_save=time.monotonic()
            if args.seconds and time.monotonic()-start>=args.seconds:stop()
        return set(active(s,mode))
    try:
        with ProcessPoolExecutor(args.workers,mp_context=ctx,initializer=init,initargs=(flag,)) as pool:
            s['mode']=m
            log('MODE',m,'remaining',counts(s))
            queues[m]=prepare(m)
            reported=set()
            while True:
                now=time.monotonic()
                if args.seconds and now-start>=args.seconds:stop()
                # Each target is either waiting, in flight, or finished. A vacant
                # primary queue alone does not mean the primary search is over.
                if not flag.value and m!=3:
                    primary=len(queues[m])+sum(mode==m for _,mode in future.values())
                    if primary<args.workers and 3 not in queues:
                        queues[3]=prepare(3)
                    if not primary and not queues[m]:
                        m=s['mode']=3
                        log('MODE',3,'remaining',counts(s))
                for mode in ([m,3] if m!=3 else [3]):
                    free=args.workers-len(future)
                    queue=queues.get(mode)
                    if flag.value or not free or not queue:continue
                    for _,negscore,n,prob,hours in ranking(s,mode,queue)[:free]:
                        queue.remove(n)
                        r=rec[str(n)]
                        if (n,mode) not in reported:
                            log('ASSIGN',n,'mode',mode,'V13 cone' if r.get('legacy') else 'V14',
                                f'P={prob:.3%} CPU_h={hours:.4g} score={-negscore:.5g}/h')
                            reported.add((n,mode))
                        future[pool.submit(work,n,r,mode)]=(n,mode)
                if not future:break
                if now-last>=args.interval:
                    save(args.data,s)
                    split={i:sum(j==i for _,j in future.values()) for i in sorted(queues) if i in (m,3)}
                    log('PROGRESS',int(now-start),'s mode',m,'active',len(future),
                        'by mode',split,'left',len(queues[m])+split[m],'unresolved',len(active(s,3)),'blocks',s['blocks'])
                    for n,mode in sorted(future.values()):
                        r=rec[str(n)]
                        log('n',n,'mode',mode,'goal',goal(n,r,mode),'next p',min((j['p'] for j in r['jobs']),default=1))
                    last=now
                done,_=wait(future,timeout=.2,return_when=FIRST_COMPLETED)
                for f in done:
                    n,r,b=f.result()
                    expected,mode=future.pop(f)
                    require(n==expected,'Worker returned the wrong target')
                    rec[str(n)]=r
                    s['blocks']+=b
                    if not r['goal'] and b:
                        reported.discard((n,mode))
                        log('STAGE',n,'mode',mode,'D,Z',r['done'],'excluded',r['a'],'primitive',r['p'])
                    if eligible(r,mode):
                        queues[mode].add(n)
                    else:
                        report(n,r,mode)
    finally:
        save(args.data,s);export(args.data,s)
        log('SAVED',counts(s))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',type=int,choices=(1,2,3),default=3,help='1 certify overall minima, 2 find missing primitives, 3 find the first verified triple')
    p.add_argument('--data',type=Path,default=DEFAULT)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--seconds',type=float,default=0)
    p.add_argument('--interval',type=float,default=30)
    a=p.parse_args()
    require(a.workers>=1 and a.seconds>=0 and a.interval>0,'Invalid run options')
    with lock(a.data):
        s=read(a.data)
        run(s,a)
