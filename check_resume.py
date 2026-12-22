"""Read-only input. Exercise recovery and a bounded campaign in temporary copies."""
import argparse, json, os, signal, subprocess, sys, tempfile, time
from pathlib import Path
from state import (ROOT, DEFAULT, require, initialize, load, validate, backup,
                   bounds, lock, open_stage, decode, zipfile)
from scheduler import refresh_timings

def cmd(name,*args):
    return [sys.executable,str(ROOT/name),*map(str,args)]

def same_research(a,b):
    require(a['solutions']==b['solutions'] and a['pending'].keys()==b['pending'].keys(),
            'Target set changed')
    for key,r in a['pending'].items():
        for field in ('done','goal','jobs','stages','rho','rho_half','cone','goal_cone'):
            require(r.get(field)==b['pending'][key].get(field),f'{key} changed {field}')

def no_regression(before,after):
    for key,v in before['solutions'].items():
        require(after['solutions'].get(key)==v,'Lost a solution')
    for key,r in before['pending'].items():
        s=after['pending'].get(key)
        if s is None:continue
        require(all(x<=y for x,y in zip(r['done'],s['done'])),'Regressed completed bounds')
        if r['goal'] and r['done']==s['done']:
            require(r['goal']==s['goal'],'Changed an unfinished goal')
            for j in s['jobs']:
                prev=next(old for old in r['jobs'] if old['a']==j['a'])
                require((prev['p'],prev['z'])<=(j['p'],j['z']),'Regressed a cursor')

def exercise(source,workers):
    raw=(source/'state.v4').read_bytes()
    s=decode(raw)
    require(s['pending'],'No unresolved target to test')
    first=decode(raw)
    refresh_timings(s)
    same_research(first,s)
    print('Migration preserved all',len(s['solutions']),'solutions and',len(s['pending']),'pending records',flush=True)
    # Restrict the fixture to territory already certified by this campaign.
    require(all(r['done'][0]>=200000000 and r['done'][1]>=2000000000
                for r in s['pending'].values()),'This recovery fixture needs a large completed campaign')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        f=tmp/'trial'
        cfg=tmp/'limits.json'
        log=tmp/'log'
        orig=bounds(ROOT/'bounds.json')
        def setup(folder,keys,maximum,cone):
            for profile in orig.values():
                profile.update(min_d=1,min_z=0,ratio=10,max_d=maximum,
                               max_z=maximum*max(cone,10),cone=cone)
            cfg.write_text(json.dumps(orig))
            for key in s['pending']:
                d=maximum//2 if key in keys else maximum
                s['pending'][key]=dict(done=[d,10*d],goal=None,jobs=[],stages=0,
                                  rho=.1,probe=[.01,.01],joint=.015)
            initialize(folder,s,orig)
        keys=list(s['pending'])
        pick='7098' if '7098' in keys else keys[0]
        setup(f,[pick],200000000,0)
        run=cmd('run.py','--workers',1,'--bounds',cfg,'--data',f)
        def launch():
            with log.open('w') as stream:
                return subprocess.Popen(run,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
        def wait_running(proc):
            for _ in range(1200):
                if proc.poll() is not None:raise RuntimeError(log.read_text()[-1600:])
                if 'PROGRESS' in log.read_text():return
                time.sleep(.05)
            raise RuntimeError('No worker progress')
        def kill_test_group(proc):
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait(timeout=10)
        before=load(f)
        proc=launch()
        try:
            wait_running(proc)
            try:
                with lock(f):raise RuntimeError('A second writer obtained the lock')
            except BlockingIOError:pass
            before_kill=load(f)
            no_regression(before,before_kill)
            out=tmp/'snapshot.zip'
            backup(f,out,cfg)
            with zipfile.ZipFile(out) as z:
                archived=decode(z.read('data/state.v4'))
                no_regression(before_kill,archived)
            time.sleep(.25)
            kill_test_group(proc)
        finally:kill_test_group(proc)
        no_regression(archived,load(f))
        print('Live backup, lock and abrupt process-group loss passed',flush=True)
        before=load(f)
        proc=launch()
        try:
            wait_running(proc)
            time.sleep(1.0)
            if proc.poll() is None:proc.send_signal(signal.SIGINT)
            require(proc.wait(timeout=90)==0 and 'SAVED' in log.read_text(),log.read_text()[-1600:])
        finally:kill_test_group(proc)
        after=load(f)
        no_regression(before,after)
        require(before['pending'][pick]['jobs']!=after['pending'][pick]['jobs'] or
                before['pending'][pick]['done']!=after['pending'][pick]['done'],'Pause did not advance')
        paused=tmp/'paused.zip'
        restored=tmp/'restored'
        backup(f,paused,cfg)
        subprocess.run(cmd('manage.py','restore','--data',restored,'--zip',paused),check=True)
        require((f/'state.v4').read_bytes()==(restored/'state.v4').read_bytes(),'Restore changed bytes')
        require((restored/'restored_bounds.json').read_bytes()==cfg.read_bytes(),'Settings changed')
        print('SIGINT, saved progress, verified backup and byte-exact restore passed',flush=True)
        with log.open('w') as stream:
            subprocess.run(cmd('run.py','--workers',1,'--bounds',cfg,'--data',restored,'--seconds',2),
                           check=True,stdout=stream,stderr=subprocess.STDOUT,timeout=120)
        no_regression(after,load(restored))
        print('Restored checkpoint resumed without regression',flush=True)
        selected=keys[:workers]
        fresh=tmp/'bounded'
        setup(fresh,selected,400000,195)
        with log.open('w') as stream:
            subprocess.run(cmd('run.py','--workers',workers,'--bounds',cfg,'--data',fresh),
                           check=True,stdout=stream,stderr=subprocess.STDOUT,timeout=240)
        state=load(fresh)
        require(state['solutions']==s['solutions'],'Changed solutions in known empty area')
        for key in selected:
            r=state['pending'][key]
            require(r['done']==[400000,4000000] and r['stages']==1 and r['cone']==195 and
                    not r['goal'] and not r['jobs'] and 'clock' not in r,'Incomplete bounded test')
        require(log.read_text().count(' COMPLETED ')==len(selected),'Unexpected completion count')
        print('Bounded stage completion and extension passed for',len(selected),'workers',flush=True)
        if all(k in s['solutions'] for k in ('1002','8016','1005')):
            # Force real native hits and scaled propagation on the disposable copy.
            for k in ('1002','8016','1005'):
                del s['solutions'][k]
                s['pending'][k]=dict(done=[0,-1],goal=None,jobs=[],stages=0,
                                     rho=.1,probe=[.01,.01],joint=.015)
            hits=tmp/'discoveries'
            for profile in orig.values():profile.update(min_d=10000,cone=0)
            cfg.write_text(json.dumps(orig))
            initialize(hits,s,orig)
            with log.open('w') as stream:
                subprocess.run(cmd('run.py','--workers',1,'--bounds',cfg,'--data',hits),
                               check=True,stdout=stream,stderr=subprocess.STDOUT,timeout=60)
            found=load(hits)
            require(all(k in found['solutions'] for k in ('1002','8016','1005')) and
                    log.read_text().count(' SOLUTION ')==3,'Missing solution after restart')
            require(found['solutions']['8016']==[2*x for x in found['solutions']['1002']],
                    'Scaled pair mismatch')
            print('Native discoveries and scaled solution saved and verified',flush=True)
    print('All recovery tests passed. Original campaign opened read-only.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=DEFAULT)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    if a.workers<1:p.error('Expected positive worker count')
    exercise(a.data,a.workers)
