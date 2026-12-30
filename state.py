"""Atomic authoritative checkpoint and coverage geometry. Closed intervals throughout."""
import fcntl,hashlib,json,math,os
from contextlib import contextmanager
from kernel import LIMIT,ROOT,cube_root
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
