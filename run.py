"""One persistent search process per selected target. Only the parent writes state."""
import shutil,argparse,copy,datetime,multiprocessing as mp,signal,time,traceback
from multiprocessing.connection import wait
from state import (ROOT,DEFAULT,Path,require,verified,engine,family,bounds,
                   next_goal,open_stage,lock,save,load,next_job,stage_cone)
from kernel import Kernel,FLAG
from segments import plan, commit, slice_width
from scheduler import smooth_table, stage_percent, forecasts, calibrate, learn, start_clock, refresh_timings

def log(*msg):
    print(datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC'),*msg,flush=True)

def equation(n,xyz):
    x,y,z=xyz
    terms=''.join(f" {'-' if v<0 else '+'} {abs(v)}^3" for v in (y,z))
    return f'{n} = {x}^3{terms}'

def discoveries_line(discoveries):
    header=f'Discoveries this run ({len(discoveries)}):'
    if not discoveries:return header+' none'
    return '\n'.join([header]+[equation(n,t) for n,t in discoveries.items()])

def queue_line(s,slots,paused,config):
    for n in forecasts(s,config):
        if n in slots or n in paused:continue
        goal=next_goal(s['pending'][str(n)],config[family(n)])
        if goal is not None:
            D,Z=goal
            return f'Next in queue: n={n} D={D:,} Z={Z:,}'
    return 'Next in queue: none'

def worker_line(slot,n,rec,table,columns):
    D,Z=rec['goal']
    j=next_job(rec)
    pct=stage_percent(rec,table)
    progress='<0.01%' if 0<pct<.01 else f'{pct:.2f}%'
    left=f'W{slot:02d} n={n} ~{progress}'
    cone=f" cone={rec['goal_cone']}" if rec.get('goal_cone') else ''
    right=f'D={D:,} Z={Z:,}{cone}'
    p=j['p']
    step=slice_width(j['a'],p)
    span=j['h']-j['l']+1
    if step and span>step:
        offset=j['z']-j['l']
        total=(span+step-1)//step
        percent=f'{100*offset/span:.2f}%'.replace('.',',')
        detail=f'{percent} {offset//step}/{total}'
        labels=[f'(current prime class: {detail})',f'(p={p} {detail})',f'p{p} {detail}',detail]
    else:
        labels=[f'p={p}','']
    for label in labels:
        line=' '.join(filter(None,(left,label,right)))
        if len(line)<=columns:return line
    return line.replace(f'{D:,} Z={Z:,}',f'{D} Z={Z}')

def report(s,slots,workers,latest,elapsed,table,discoveries,config,paused):
    columns=shutil.get_terminal_size((120,24)).columns
    rows=[]
    targets={slot:n for n,slot in slots.items()}
    for slot in range(1,workers+1):
        n=targets.get(slot)
        prefix=f'W{slot:02d}'
        if n is None:
            rows.append(f'{prefix} idle')
            continue
        rec=s['pending'].get(str(n))
        if rec is None:
            rows.append(f'{prefix} n={n} solved, stopping')
            continue
        rows.append(worker_line(slot,n,rec,table,columns))
    rows.append(queue_line(s,slots,paused,config))
    log('PROGRESS','elapsed',round(elapsed),'s','active',len(slots),
        'left',len(s['pending']),'blocks',sum(b for b,_ in latest.values()),
        '| estimated stage coverage\n'+'\n'.join(rows+[discoveries_line(discoveries)]))

def work(n,rec,flag,tx):
    signal.signal(signal.SIGINT,signal.SIG_IGN)
    signal.signal(signal.SIGTERM,lambda *_:setattr(flag,'value',1))
    try:
        native=Kernel(flag=flag)
        blocks=mods=0
        stamp=time.monotonic()
        parent=mp.parent_process()
        width=1
        while rec['jobs'] and not flag.value:
            if parent and not parent.is_alive():return
            j=next_job(rec)
            p=j['p']
            if p>255 and width==1:width=min(1048576,max(1,p//4096))
            seg=plan(rec,width)
            begin=time.monotonic()
            cpu=time.process_time()
            try:hit,stats=seg.scan(n,native)
            except InterruptedError:
                if not flag.value:raise
                break
            rec["clock"]["seconds"]+=time.process_time()-cpu
            now=time.monotonic()
            if hit is not None:
                tx.send(('hit',hit,blocks+1,mods+stats[0]));return
            blocks+=1;mods+=stats[0]
            if p>255:
                factor=max(.5,min(3.,.4/max(.00001,now-begin)))
                width=min(1048576,max(1,int(width*factor+.5)))
            commit(rec,seg)
            if now-stamp>=3 and rec['jobs']:
                tx.send(('progress',rec,blocks,mods));stamp=now
        if not rec['jobs']:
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
        refresh_timings(s)
        discoveries={}
        active={};latest={};paused=set();slots={}
        table=smooth_table()
        start=time.monotonic();last_save=start;last_report=start
        stop=False
        def ask_stop(*_):
            nonlocal stop
            stop=True
        old={k:signal.signal(k,ask_stop) for k in (signal.SIGINT,signal.SIGTERM)}
        def persist():
            nonlocal last_save
            save(folder,s,config=config);last_save=time.monotonic()
        def fill():
            dirty=False
            if len(active)>=workers or stop:return
            for n,forecast in forecasts(s,config).items():
                if len(active)>=workers or stop:break
                if n in active or n in paused:continue
                rec=s['pending'][str(n)]
                profile=config[family(n)]
                if not rec['goal']:
                    goal=next_goal(rec,profile)
                    if goal is None:
                        paused.add(n);log('LIMIT',n,'configured bounds complete');continue
                    open_stage(rec,goal,stage_cone(rec,goal,profile));dirty=True
                else:
                    for key,x in zip(('max_d','max_z'),rec['goal']):
                        require(profile[key] is None or x<=profile[key],f'Active {n} exceeds {key}. Raise limit to resume.')
                    ceiling=profile['max_z']
                    require(ceiling is None or rec.get('goal_cone',0)*rec['goal'][0]<=ceiling,
                            f'Active extension for {n} exceeds max_z')
                if 'clock' not in rec:
                    start_clock(rec)
                    dirty=True
                rx,tx=ctx.Pipe(duplex=False)
                flag=ctx.RawValue(FLAG,0)
                proc=ctx.Process(target=work,args=(n,copy.deepcopy(rec),flag,tx),name=f'n-{n}')
                try:proc.start()
                finally:tx.close()
                active[n]=(proc,rx,flag)
                latest[n]=(0,0)
                slots[n]=next(i for i in range(1,workers+1) if i not in slots.values())
                j=next_job(rec)
                log('ASSIGN',n,engine(n),f"P={forecast['probability']:.3%} E_CPU_h={forecast['cpu_hours']:.3g} score={forecast['per_hour']:.5g}",'pid',proc.pid,'D/Z',*rec['goal'],'cone',rec.get('goal_cone',0),'next p',j['p'],'|z|',j['z'])
            if dirty:persist()
        try:
            log('START','unresolved',len(s['pending']),'workers',workers,'folder',folder.resolve())
            if any('probe' not in r for r in s['pending'].values()):
                log('CALIBRATE','timing small native searches on this CPU')
                calibrate(s,lambda:stop)
                persist()
            fill()
            last_report=time.monotonic()
            if active:report(s,slots,workers,latest,last_report-start,table,discoveries,config,paused)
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
                            hits=record_solution(s,n,data)
                            persist()
                            for solved,t in hits.items():
                                if solved in active:active[solved][2].value=1
                                discoveries[solved]=t
                                log('SOLUTION',equation(solved,t))
                        else:
                            require(kind in ('progress','complete','paused'),'Unknown message')
                            s['pending'][str(n)]=data
                            if kind=='complete':
                                elapsed_cpu=learn(data)
                                persist()
                                log('COMPLETED',n,'D/Z',*data['done'],'cone',data.get('cone',0),'measured CPU s',round(elapsed_cpu,3))
                    if kind!='progress':
                        proc.join();rx.close();del active[n];latest.pop(n);slots.pop(n)
                        if proc.exitcode:raise RuntimeError(f'Worker {n} exit {proc.exitcode}')
                if not stop:fill()
                now=time.monotonic()
                if now-last_save>=10:persist()
                if active and not stop and now-last_report>=30:
                    report(s,slots,workers,latest,now-start,table,discoveries,config,paused)
                    last_report=now
        finally:
            for _,_,flag in active.values():flag.value=1
            for proc,rx,_ in active.values():
                proc.join(3)
                if proc.is_alive():proc.kill();proc.join()
                rx.close()
            persist()
            for k,fn in old.items():signal.signal(k,fn)
            log(discoveries_line(discoveries))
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
