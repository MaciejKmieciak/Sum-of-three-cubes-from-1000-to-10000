"""Resumable V16 campaign. Each worker owns a target until its slice ends."""
import argparse,time,signal,multiprocessing as mp
import heapq
from events import remember,summary,totals
from kernel import engine
from scheduler import ranking,probe,start_clock,learn,catalogue_key,time_percent,estimate
from concurrent.futures import ProcessPoolExecutor,wait,FIRST_COMPLETED
from campaign import *
from state import lock
from segments import plan,commit,finish_stage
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
    require(eligible(n,r,m),f'Ineligible assignment: {n} mode {m}')
    end_time=time.monotonic()+1
    fresh=not r['goal']
    if fresh:
        target=goal(n,r,m)
        require(target!=r['done'],f'Native range exhausted for {n}')
        open_stage(r,target)
    if 'clock' not in r:start_clock(r)
    cpu=time.process_time()
    if m==4 and fresh and r["goal"][0]<=262144:
        # One native call for a small untouched stage, including both strips.
        D,Z=r["goal"]
        try:hits,_=kernel.scan(n,1,D,0,Z,1,D,split=r["done"][0],old_z=max(0,r["done"][1]))
        except InterruptedError:return n,r,0
        store_batch(r,n,hits)
        finish_stage(r)
        r["clock"]["seconds"]+=time.process_time()-cpu
        learn(r);complete(n,r)
        return n,r,1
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
        store_batch(r,n,hits)
        if end==last:r['extra'].pop(0)
        else:r['extra'][0][2]=end+1
        blocks+=1
        if not eligible(n,r,m) or kernel.flag.value or time.monotonic()>=end_time:
            r['clock']['seconds']+=time.process_time()-cpu
            return n,r,blocks
    while True:
        seg=plan(r,r.get('width',8192))
        start=time.monotonic()
        try:hits,_=seg.scan(n,kernel)
        except InterruptedError:break
        store_batch(r,n,hits)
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
        if not eligible(n,r,m) or time.monotonic()>=end_time or kernel.flag.value:break
    if 'clock' in r:r['clock']['seconds']+=time.process_time()-cpu
    return n,r,blocks

def log(*args):print(time.strftime('%F %T UTC',time.gmtime()),*args,flush=True)


def merge_pending(n,snapshot,latest,result):
    # The coordinator can receive a scaled hit while a process owns a
    # private copy. Keep the process cursors and union all later arrivals.
    if latest is not snapshot:
        extra=set(map(tuple,latest['hits']))-set(map(tuple,snapshot['hits']))
        store_batch(result,n,extra)

def run(s,args):
    ctx=mp.get_context('fork')
    flag=ctx.RawValue(FLAG,0)
    def stop(*_):flag.value=1
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    start=last=time.monotonic()
    rec=s['records']
    order={1:[1,3,4],2:[2,3,4],3:[3,4],4:[4]}[args.mode]
    waiting={m:set() for m in order}
    catalogue=[]
    future={}
    reported=set()
    submitted={}
    snapshots={}
    timings={}

    def enqueue(n):
        # A target is owned by exactly one queue or one worker.
        if n not in TARGETS or n in submitted:return
        r=rec[str(n)]
        for queue in waiting.values():queue.discard(n)
        for mode in order:
            if eligible(n,r,mode):
                if mode==4:heapq.heappush(catalogue,catalogue_key(n,r))
                waiting[mode].add(n)
                return

    def dispatch():
        for mode in order:
            free=args.workers-len(future)
            if not free or flag.value:return
            if mode==4:
                targets=[]
                while catalogue and len(targets)<free:
                    n=heapq.heappop(catalogue)[-1]
                    if n in waiting[4]:
                        waiting[4].remove(n)
                        targets.append(n)
            else:
                queue=waiting[mode]
                if not queue:continue
                ranks={row[2]:row for row in ranking(s,mode,queue)[:free]}
                targets=list(ranks)
                queue.difference_update(targets)
            for n in targets:
                r=rec[str(n)]
                calibration=mode!=4 and 'probe' not in r
                if mode!=4 and (n,mode) not in reported:
                    _,negscore,_,prob,hours=ranks[n]
                    log('ASSIGN',n,'mode',mode,'calibration' if calibration else goal(n,r,mode),
                        f'P={prob:.3%} CPU_h={hours:.4g} score={-negscore:.5g}/h')
                    reported.add((n,mode))
                f=pool.submit(calibrate,n) if calibration else pool.submit(work,n,r,mode)
                snapshots[n]=r
                submitted[n]=time.monotonic()
                future[f]=(n,mode,calibration)

    def progress(now):
        split={i:sum(j==i for _,j,_ in future.values()) for i in order}
        log('PROGRESS',int(now-start),'s mode',order[0],'active',len(future),
            'by mode',split,'remaining',counts(s),'blocks',s['blocks'],'representations',totals(s))
        for n,mode,calibration in sorted(future.values(),key=lambda x:(x[1],x[0])):
            r=rec[str(n)]
            cursor=r['extra'][0][2] if r.get('extra') else min((j['p'] for j in r['jobs']),default=1)
            g=goal(n,r,mode)
            pct=time_percent(r)
            if not r['goal'] and not calibration:
                # A short stage may be entirely in flight. Estimate it from
                # earlier dispatch-to-return times on this machine.
                seconds=timings.get((engine(n),g[1]),estimate(r,g)*r.get('rate',1.))
                pct=min(99.,100*max(0.,now-submitted[n])/max(.001,seconds))
            log('n',n,'mode',mode,'goal',g,'next p',cursor,
                'calibration' if calibration else f'stage time ~{pct:.2f}%')
        summary(s)

    for k in rec:
        if int(k) in TARGETS:enqueue(int(k))
    try:
        with ProcessPoolExecutor(args.workers,mp_context=ctx,initializer=init,initargs=(flag,)) as pool:
            s['mode']=order[0]
            log('MODE',order[0],'remaining',counts(s),'representations',totals(s))
            while True:
                now=time.monotonic()
                if args.seconds and now-start>=args.seconds:stop()
                while len(order)>1 and not waiting[order[0]] and not any(
                        m==order[0] for _,m,_ in future.values()):
                    order.pop(0)
                    s['mode']=order[0]
                    log('MODE',order[0],'remaining',counts(s))
                dispatch()
                if not future:break
                if now-last>=args.interval:
                    progress(time.monotonic())
                    save(args.data,s)
                    last=now
                done,_=wait(future,timeout=.2,return_when=FIRST_COMPLETED)
                for f in done:
                    n,mode,calibration=future.pop(f)
                    previous=rec[str(n)]
                    elapsed=time.monotonic()-submitted.pop(n)
                    snapshot=snapshots.pop(n)
                    result=f.result()
                    if calibration:
                        if result is None:continue
                        times,hits=result
                        r=dict(previous,probe=times[:2],joint=times[2])
                        store_batch(r,n,hits)
                        blocks=0
                    else:
                        expected,r,blocks=result
                        require(n==expected,'Worker returned the wrong target')
                        merge_pending(n,snapshot,previous,r)
                    if mode==4 and not previous['goal'] and not r['goal'] and blocks:
                        key=(engine(n),r['done'][1])
                        timings[key]=.9*timings.get(key,elapsed)+.1*elapsed
                    # Validate every destination before publishing this slice.
                    changes={}
                    if len(r['hits'])>len(previous['hits']):
                        known=set(map(tuple,previous['hits']))
                        changes=propagated(rec,((n,t) for t in r['hits'] if tuple(t) not in known))
                    rec[str(n)]=r
                    s['blocks']+=blocks
                    added=remember(s,n,previous,r,mode)
                    direct_event=s["recent"][-1] if added else None
                    first_scaled=[]
                    for key,target in changes.items():
                        m=int(key)
                        old=rec[key]
                        rec[key]=target
                        remember(s,m,old,target,mode,source=n)
                        if m in TARGETS and m not in submitted and m not in waiting[4]:
                            enqueue(m)
                        if not old['hits']:
                            first_scaled.append(m)
                    if first_scaled:
                        save(args.data,s)
                        for m in first_scaled:log('FIRST VIA SCALING',m,'from',n,best(rec[str(m)]))

                    if added and mode!=4:
                        if mode==3 and not first_scaled:save(args.data,s)
                        log('DISCOVERY',n,'mode',mode,'new',added,direct_event)
                    if not r['goal'] and blocks and mode!=4:
                        reported.discard((n,mode))
                        log('STAGE',n,'mode',mode,'100% D,Z',r['done'],'excluded',r['a'],'primitive',r['p'])
                    if mode==1 and certified(r):
                        log('CERTIFIED MINIMUM',n,best(r),'H',H(best(r)))
                    if mode==2 and best(r,'p'):
                        log('PRIMITIVE',n,best(r,'p'),'H',H(best(r,'p')))
                    enqueue(n)
    finally:
        save(args.data,s)
        export(args.data,s)
        log('SAVED',counts(s),'representations',totals(s))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',type=int,choices=(1,2,3,4),default=3,
        help='1 certify overall minima, 2 find missing primitives, 3 first hits, 4 exhaustive catalogue excluding perfect cubes')
    p.add_argument('--data',type=Path,default=DEFAULT)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--seconds',type=float,default=0)
    p.add_argument('--interval',type=float,default=30)
    a=p.parse_args()
    require(a.workers>=1 and a.seconds>=0 and a.interval>0,'Invalid run options')
    with lock(a.data):
        s=read(a.data)
        # Commit migration under the campaign lock before dispatching workers.
        save(a.data,s)
        export(a.data,s)
        run(s,a)
