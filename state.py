"""Atomic authoritative checkpoint and coverage geometry. Closed intervals throughout."""
import csv,fcntl,hashlib,io,json,math,os,tempfile,zipfile
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path
from kernel import LIMIT,ROOT,cube_root,engine,family
DEFAULT=ROOT/'data'
TARGETS={n for n in range(1001,10001) if n%9 not in (4,5)}
def require(x,message):
    if not x:raise ValueError(message)
def valid(x,lo=0,hi=LIMIT):
    return type(x) is int and lo<=x<=hi
def verified(n,t):
    require(len(t)==3 and all(type(x) is int for x in t) and sum(x**3 for x in t)==n,f'Bad solution for {n}')
def height(d,z,n):
    if d<1:return 0
    if d<2*cube_root(n):return min(d//2,z)
    lo,hi=min(d,z),z
    while lo<hi:
        m=(lo+hi+1)//2
        if m<=d or m**3-2*(m-d-1)**3>n:lo=m
        else:hi=m-1
    return lo

def bounds(path):
    return parse_bounds(Path(path).read_bytes())
def parse_bounds(raw):
    c=json.loads(raw)
    require(set(c)=={'9847','pair','classic'},'Need all three bound profiles')
    for key,v in c.items():
        require(set(v)-{'cone'}=={'min_d','min_z','max_d','max_z','ratio'},'Unexpected bounds fields')
        require(valid(v.get('cone',0)),'Expected a nonnegative integer cone')
        for k in ('d','z'):
            l,h=v['min_'+k],v['max_'+k]
            require(valid(l,int(k=='d')) and (h is None or valid(h,l)),f'Invalid bounds for {key}')
        require(Fraction(str(v['ratio']))>0,'Expected positive ratio')
    return c

def next_goal(rec,profile):
    if rec['goal']:return rec['goal']
    d,z=rec['done']
    r=Fraction(str(profile['ratio']))
    D=max(2*d,profile['min_d'])
    if profile['max_d'] is not None:D=min(D,profile['max_d'])
    Z=max(profile['min_z'],z,(D*r.numerator+r.denominator-1)//r.denominator)
    if profile['max_z'] is not None:Z=min(Z,profile['max_z'])
    require(D>=d and Z>=z,'Configured ceiling below completed coverage')
    if [D,Z]==[d,z]:return None
    require(valid(D,1) and valid(Z),'Reached native arithmetic limit. Set explicit ceilings.')
    return [D,Z]

def job(a,b,l,h,p):
    return dict(a=a,b=b,l=l,h=h,p=p,z=l)
def next_job(r):
    # Finish a partial slice before aligning both prime cursors.
    return min(r['jobs'],key=lambda j:(j['p'],j['z']==j['l']))

def extension_stamp(r):
    # An older writer understands only the rectangular part of a V4 job.
    # Detect a legacy cursor advance before trusting optional extra coverage.
    return [r['done'],r['goal'],r.get('cone',0),r.get('goal_cone',0),
            [[j['a'],j['p'],j['z']] for j in r['jobs']]]

def seal(r):
    if r.get('cone') or r.get('goal_cone'):
        r['extension_stamp']=extension_stamp(r)
    else:r.pop('extension_stamp',None)

def stage_cone(r,goal,profile):
    if r['goal']:return r.get('goal_cone',0)
    D,Z=goal
    c=profile.get('cone',0)
    # A fixed Z ceiling or a one-axis expansion must never create a
    # missing old-modulus box. Fall back to the full rectangular search.
    if Z<=r['done'][1] or c*D<=Z:return 0
    require(valid(c*D) and (profile['max_z'] is None or c*D<=profile['max_z']),
            'Cone exceeds the native limit or max_z. Reduce the cone setting.')
    return c

def open_stage(r,goal,cone=0):
    d,z=r['done'];D,Z=goal
    require(not r['goal'] and not r['jobs'],'Cannot replace unfinished work')
    require(D>=d and Z>=z and (not cone or Z>z),'Invalid expansion')
    if cone:r['goal_cone']=cone
    r['goal']=goal
    r['jobs']=[]
    if d<D:r['jobs'].append(job(d+1,D,0,Z,1))
    if d and z<Z:r['jobs'].append(job(1,d,z+1,Z,1))
    require(r['jobs'],'Empty expansion')
    seal(r)
def advance(j,end,top):
    # z is a resumable partial slice of one prime index only.
    if top<j['h']:
        require(end==j['p'] and top>=j['z'],'Invalid partial prime slice')
        j['z']=top+1
    else:
        require(top==j['h'] and j['p']<=end<=j['b'] and (j['z']==j['l'] or end==j['p']),'Invalid segment')
        j['p']=end+1;j['z']=j['l']
    return j['p']>j['b']

def validate(s):
    require(s['version']==4 and s['scope']==[1001,10000],'Expected cubes10 state')
    pending=set(map(int,s['pending']));sol=set(map(int,s['solutions']))
    require(pending|sol==TARGETS and not pending&sol and
            len(s['pending'])+len(s['solutions'])==len(TARGETS) and
            all(str(int(k))==k for k in s['solutions']),'Missing, extra or overlapping targets')
    for n,t in s['solutions'].items():verified(int(n),t)
    for n,r in s['pending'].items():
        require(math.isfinite(r['rho']) and r['rho']>0 and str(int(n))==n,'Invalid density or target')
        for field in ('rate','last_cpu_seconds','joint'):
            if field in r:require(math.isfinite(r[field]) and r[field]>0,'Bad timing')
        if 'probe' in r:
            require(len(r['probe'])==2 and all(math.isfinite(v) and v>0 for v in r['probe']),'Bad calibration')
        if 'clock' in r:
            t=r['clock']
            require(r['goal'] and 'probe' in r and 0<t['fraction']<=1 and
                    0<t['baseline']<math.inf and 0<=t['seconds']<math.inf,'Bad stage clock')
        d,z=r['done']
        require((valid(d,1) and valid(z)) or [d,z]==[0,-1],'Bad completed bounds')
        require(valid(r['stages']),'Bad stage count')
        require(isinstance(r['jobs'],list) and (r['goal'] is not None)==bool(r['jobs']),'Stage and jobs disagree')
        c,g=r.get('cone',0),r.get('goal_cone',0)
        require(valid(c) and valid(g) and c*d<=LIMIT and (not g or r['goal']),'Invalid cone')
        if c or g or 'extension_stamp' in r:
            require(r.get('extension_stamp')==extension_stamp(r),'Extension cursor mismatch. Restore a verified V13 backup.')
        if not r['goal']:continue
        D,Z=r['goal']
        require(valid(D,max(1,d)) and valid(Z,max(0,z)),'Bad goal')
        require(g*D<=LIMIT and (not g or Z>z),'Invalid stage extension')
        expected=[]
        if d<D:expected.append((d+1,D,0,Z))
        if d and z<Z:expected.append((1,d,z+1,Z))
        shapes=[tuple(j[k] for k in ('a','b','l','h')) for j in r['jobs']]
        require(shapes==[box for box in expected if box in shapes],
                f'Job geometry differs from the expansion for {n}')
        for j in r['jobs']:
            a,b,l,h,p,t=[j[k] for k in ('a','b','l','h','p','z')]
            require(valid(a,1,D) and valid(b,a,D) and valid(l,0,Z) and valid(h,l,Z) and
                    valid(p,1,b) and valid(t,l,h),'Bad remaining job')
    return s
def encode(s):
    body=json.dumps(s,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return hashlib.sha256(body).hexdigest().encode()+b'\n'+body
def decode(blob):
    key,body=blob.split(b'\n',1)
    require(hashlib.sha256(body).hexdigest().encode()==key,'Checkpoint checksum mismatch')
    return validate(json.loads(body))
def load(folder):
    return decode((folder/'state.v4').read_bytes())
def syncdir(folder):
    fd=os.open(folder,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def atomic(path,blob):
    tmp=path.with_name('.'+path.name+'.tmp')
    with tmp.open('wb') as f:
        f.write(blob);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path);syncdir(path.parent)
@contextmanager
def lock(folder):
    with (folder/'.search.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
def table(rows):
    f=io.StringIO()
    csv.writer(f).writerows(rows)
    return f.getvalue().encode()
def exports(s,config=None):
    from scheduler import forecasts
    ns=forecasts(s,config or bounds(ROOT/'bounds.json'))
    yield 'solutions.csv',table([['n','x','y','z']]+[[int(n),*t] for n,t in sorted(s['solutions'].items(),key=lambda x:int(x[0]))])
    yield 'unresolved.txt',''.join(f'{n}\n' for n in sorted(ns)).encode()
    rows=[['priority','n','mod9','rho_est','profile','engine','completed_D','completed_Z','complete_height','active_D','active_Z','remaining_boxes','next_p','next_abs_z','rho_eff','probability','cpu_hours','per_hour','model','stage_cpu_s','completed_samples','completed_cone','active_cone']]
    for i,n in enumerate(ns,1):
        r=s['pending'][str(n)];d,z=r['done'];jobs=r['jobs'];j=next_job(r) if jobs else {}
        rows.append([i,n,n%9,r['rho'],family(n),engine(n),d,z,height(d,z,n),*(r['goal'] or ['','']),len(jobs),j.get('p',''),j.get('z',''),*ns[n].values(),r.get('clock',{}).get('seconds',0),r.get('samples',0),r.get('cone',0),r.get('goal_cone',0)])
    yield 'priority.csv',table(rows)
    yield 'provenance.json',json.dumps(s['sources'],indent=2).encode()
def guard_progress(old,new):
    """Refuse to replace a newer checkpoint with stale worker or parent state."""
    for key,t in old['solutions'].items():
        require(new['solutions'].get(key)==t,f'Lost or replaced verified solution {key}')
    for key,r in old['pending'].items():
        v=new['pending'].get(key)
        if v is None:continue  # validate(new) checked the corresponding solution
        if r['done']!=v['done']:
            require(r['goal']==v['done'] and v['stages']==r['stages']+1 and
                    v['goal'] is None and r.get('goal_cone',0)==v.get('cone',0),
                    f'Unexpected completion for {key}')
            continue
        require(r['stages']==v['stages'] and r.get('cone',0)==v.get('cone',0),
                f'Changed completed coverage for {key}')
        if not r['goal']:continue
        require(r['goal']==v['goal'] and r.get('goal_cone',0)==v.get('goal_cone',0),
                f'Changed active domain for {key}')
        prior={j['a']:(j['p'],j['z']) for j in r['jobs']}
        for j in v['jobs']:
            require(j['a'] in prior and prior[j['a']]<=(j['p'],j['z']),
                    f'Cursor regression for {key}')

def save(folder,s,report=True,config=None):
    validate(s)
    path=folder/'state.v4'
    blob=encode(s)
    if path.exists():
        previous=path.read_bytes()
        if previous!=blob:
            guard_progress(decode(previous),s)
            # Finish writing an independent previous generation first.
            atomic(folder/'state.previous',previous)
            atomic(path,blob)
    else:atomic(path,blob)
    if report:
        for name,raw in exports(s,config):atomic(folder/name,raw)
def initialize(folder,s,config=None,*,raw=None,settings=None):
    validate(s)
    require(not folder.exists(),'Use a new directory. Existing data will not be overwritten.')
    folder.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        path=Path(tmp)/'new';path.mkdir()
        if raw is not None:
            require(decode(raw)==s,'Restore source changed')
            atomic(path/'state.v4',raw)
            for name,blob in exports(s,config):atomic(path/name,blob)
        else:save(path,s,config=config)
        if settings is not None:atomic(path/'restored_bounds.json',settings)
        os.rename(path,folder);syncdir(folder.parent)
def backup(folder,output,settings,previous=False):
    # One immutable file read, even while the parent is replacing it.
    raw=(folder/('state.previous' if previous else 'state.v4')).read_bytes()
    s=decode(raw)
    cfg=settings.read_bytes()
    config=parse_bounds(cfg)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        path=Path(tmp)/'snapshot.zip'
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('data/state.v4',raw)
            for name,b in exports(s,config):z.writestr('data/'+name,b)
            z.writestr('bounds.json',cfg)
        with zipfile.ZipFile(path) as z:
            require(z.testzip() is None and decode(z.read('data/state.v4'))==s,'Backup verification failed')
        with path.open('rb') as f:os.fsync(f.fileno())
        os.link(path,output);syncdir(output.parent)
    print('Verified',output.resolve())
