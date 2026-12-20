"""One persistent search process per selected target. Only the parent writes state."""
import argparse,copy,datetime,multiprocessing as mp,signal,time,traceback
from multiprocessing.connection import wait
from state import (ROOT,DEFAULT,Path,valid,require,verified,ranked,engine,family,bounds,
                   next_goal,open_stage,advance,lock,save,load,validate)
from kernel import Kernel,FLAG

def log(*msg):
    print(datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC'),*msg,flush=True)

def segment(j,width):
    p=j['p'];end=min(j['b'],p+width-1)
    if p<=255 or j['z']!=j['l']:end=p
    # Cap replay for the most expensive early classes. Never slice across primes.
    h=j['h']
    if end==p and p in (1,2,3,5,7,11,13,17,19,23,29,31,37,41,43) and j['a']<=100000:
        h=min(h,j['z']+4_000_000_000*max(1,p)-1)
    return end,h

def work(n,rec,flag,tx):
    signal.signal(signal.SIGINT,signal.SIG_IGN)
    signal.signal(signal.SIGTERM,lambda *_:setattr(flag,'value',1))
    try:
        native=Kernel(flag=flag)
        blocks=mods=0
        stamp=time.monotonic()
        width=1
        while rec['jobs'] and not flag.value:
            j=rec['jobs'][0]
            p=j['p']
            if p>255 and width==1:width=min(1048576,max(1,p//4096))
            end,h=segment(j,width)
            begin=time.monotonic()
            try:hit,stats=native.scan(n,j['a'],j['b'],j['z'],h,p,end)
            except InterruptedError:
                if not flag.value:raise
                break
            now=time.monotonic()
            if hit is not None:
                tx.send(('hit',hit,blocks+1,mods+stats[0]));return
            blocks+=1;mods+=stats[0]
            if p>255:
                factor=max(.5,min(3.,.4/max(.00001,now-begin)))
                width=min(1048576,max(1,int(width*factor+.5)))
            if advance(j,end,h):
                rec['jobs'].pop(0);width=1
            if now-stamp>=3 and rec['jobs']:
                tx.send(('progress',rec,blocks,mods));stamp=now
        if not rec['jobs']:
            rec['done']=rec['goal'];rec['goal']=None;rec['stages']+=1
            tx.send(('complete',rec,blocks,mods))
        else:tx.send(('paused',rec,blocks,mods))
    except BaseException:
        tx.send(('error',traceback.format_exc(),0,0))
    finally:tx.close()

def record_solution(s,n,xyz):
    verified(n,xyz)
    hits={}
    for g in range(1,22):
        m=n*g**3
        if m>10000:break
        if str(m) not in s['pending']:continue
        t=[x*g for x in xyz];verified(m,t)
        s['solutions'][str(m)]=t;del s['pending'][str(m)]
        hits[m]=t
    return hits

def serve(folder,workers,config,seconds=None):
    ctx=mp.get_context('spawn')
    with lock(folder):
        s=load(folder)
        Kernel()
        active={};latest={};paused=set()
        start=time.monotonic();last_save=start;last_report=start
        stop=False
        def ask_stop(*_):
            nonlocal stop
            stop=True
        old={k:signal.signal(k,ask_stop) for k in (signal.SIGINT,signal.SIGTERM)}
        def persist():
            nonlocal last_save
            save(folder,s);last_save=time.monotonic()
        def fill():
            dirty=False
            for n in ranked(s):
                if len(active)>=workers or stop:break
                if n in active or n in paused:continue
                rec=s['pending'][str(n)]
                profile=config[family(n)]
                if not rec['goal']:
                    goal=next_goal(rec,profile)
                    if goal is None:
                        paused.add(n);log('LIMIT',n,'configured bounds complete');continue
                    open_stage(rec,goal);dirty=True
                else:
                    for key,x in zip(('max_d','max_z'),rec['goal']):
                        require(profile[key] is None or x<=profile[key],f'Active {n} exceeds {key}. Raise limit to resume.')
                rx,tx=ctx.Pipe(duplex=False)
                flag=ctx.RawValue(FLAG,0)
                proc=ctx.Process(target=work,args=(n,copy.deepcopy(rec),flag,tx),name=f'n-{n}')
                proc.start();tx.close()
                active[n]=(proc,rx,flag)
                latest[n]=(0,0)
                j=rec['jobs'][0]
                log('ASSIGN',n,engine(n),'pid',proc.pid,'D/Z',*rec['goal'],'next p',j['p'],'|z|',j['z'])
            if dirty:persist()
        try:
            log('START','unresolved',len(s['pending']),'workers',workers,'folder',folder.resolve())
            fill()
            announced=False
            while active:
                if seconds and time.monotonic()-start>=seconds:stop=True
                if stop:
                    if not announced:log('STOP','saving finished segments');announced=True
                    for _,_,flag in active.values():flag.value=1
                ready=wait([x[1] for x in active.values()],timeout=.25)
                for n,(proc,rx,flag) in list(active.items()):
                    if rx not in ready:
                        if proc.exitcode is not None and not rx.poll():raise RuntimeError(f'{n} worker exited unexpectedly')
                        continue
                    try:kind,data,blocks,mods=rx.recv()
                    except EOFError:raise RuntimeError(f'{n} worker ended without reporting')
                    if kind=='error':raise RuntimeError(f'Worker {n}: {data}')
                    latest[n]=(blocks,mods)
                    if str(n) in s['pending']:
                        if kind=='hit':
                            for solved,t in record_solution(s,n,data).items():
                                if solved in active:active[solved][2].value=1
                                log('SOLUTION',solved,*t)
                            persist()
                        else:
                            require(kind in ('progress','complete','paused'),'Unknown message')
                            s['pending'][str(n)]=data
                            if kind=='complete':
                                log('COMPLETED',n,'D/Z',*data['done'])
                                persist()
                    if kind!='progress':
                        proc.join();rx.close();del active[n];latest.pop(n)
                        if proc.exitcode:raise RuntimeError(f'Worker {n} exit {proc.exitcode}')
                if not stop:fill()
                now=time.monotonic()
                if now-last_save>=10:persist()
                if now-last_report>=30:
                    log('PROGRESS','elapsed',round(now-start),'s','active',len(active),
                        'left',len(s['pending']),'current worker blocks',sum(b for b,_ in latest.values()),
                        'see priority.csv for cursors')
                    last_report=now
        finally:
            for _,_,flag in active.values():flag.value=1
            for proc,rx,_ in active.values():
                proc.join(3)
                if proc.is_alive():proc.kill();proc.join()
                rx.close()
            validate(s);persist()
            for k,fn in old.items():signal.signal(k,fn)
            log('SAVED',folder/'state.v4','unresolved',len(s['pending']))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workers',type=int,required=True)
    p.add_argument('--data',type=Path,default=DEFAULT)
    p.add_argument('--bounds',type=Path,default=ROOT/'bounds.json')
    p.add_argument('--seconds',type=int,help='Stop after this many seconds, preserving progress')
    args=p.parse_args()
    if args.workers<1 or (args.seconds is not None and args.seconds<1):p.error('Expected positive values')
    serve(args.data,args.workers,bounds(args.bounds),args.seconds)
