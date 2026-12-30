"""One ledger per integer. Bounds exclude heights inclusively, never just inspected hits."""
import csv,math,json,hashlib,zipfile
from pathlib import Path
from state import (ROOT,DEFAULT,TARGETS,encode,decode,atomic,verified,require,height,open_stage)
from kernel import LIMIT,cube_root
import gzip
FILE='campaign.v14'
MINIMA_ONLY=frozenset(k**3 for k in range(11,22))
def H(t):return max(map(abs,t))
def canon(t):return sorted(t,key=lambda x:(-abs(x),-x))
def sync_first(r):
    # Older V14 snapshots kept first=True until a stage or proof finished.
    # This field is for compatibility. Eligibility always uses the witnesses.
    r['first']=not r['hits']
    if r.get('legacy') and r['hits']:
        r['legacy_hit']=True

def family_label(t):
    x,y,z=t
    for a,b in ((x,y),(x,z),(y,z)):
        if a==-b:
            return {0:'zero pair',1:'primitive pair'}.get(abs(a),'omitted')
    return ''

DOUBLE = {2*k**3:k for k in range(1,18)}
WITNESSES = ((2,(1,1,0)),(128,(7,-6,1)),(1458,(11,7,-6)))

def omitted_double(n,t):
    k=DOUBLE.get(n)
    if not k or sum(t)-2*k not in t:return False
    g=math.gcd(*t)
    return (n//g**3,tuple(canon(v//g for v in t))) not in WITNESSES

def excluded(n,t):
    if n in MINIMA_ONLY:return tuple(canon(t)) not in CUBE_MINIMA[n]
    return family_label(t)=='omitted' or omitted_double(n,t)

def normalize_doubles(records):
    # Seed before reconciliation so even partial old catalogues get all scales.
    for n in DOUBLE:
        r=records[str(n)]
        r['hits']=[t for t in r['hits'] if not omitted_double(n,t)]
        sync_first(r)
    for n,t in WITNESSES:
        store(records[str(n)],n,t)


def cube_minima(k):
    # The two standard cancelling witnesses bound both minima by k.
    # Include the boundary to recover every eligible tie even on old ledgers.
    roots={x**3:x for x in range(-k,k+1)}
    hits=set()
    for a,x in roots.items():
        for b,y in roots.items():
            if x>y:continue
            z=roots.get(k**3-a-b)
            if z is None or y>z:continue
            t=tuple(canon((x,y,z)))
            if family_label(t)!='omitted':hits.add(t)
    h=min(map(H,hits))
    p=min(H(t) for t in hits if math.gcd(*t)==1)
    return frozenset(t for t in hits if H(t)==h or
                     (H(t)==p and math.gcd(*t)==1))

CUBE_MINIMA={k**3:cube_minima(k) for k in range(11,22)}

def normalize_cubes(s):
    records=s['records']
    # Preserve reductions to the small archive before retiring older rows.
    legacy=((n,t) for n in MINIMA_ONLY for t in records[str(n)]['hits']
            if family_label(t)!='omitted' and tuple(t) not in CUBE_MINIMA[n])
    records.update(propagated(records,legacy))
    for n,witnesses in CUBE_MINIMA.items():
        r=records[str(n)]
        r['hits']=[]
        store_batch(r,n,witnesses)
        for key in ('a','p'):
            r[key]=H(best(r,key))-1
        sync_first(r)
    normalize_doubles(records)
    return reconcile(s)

def store(r,n,t):
    verified(n,t)
    if excluded(n,t):return
    t=canon(t)
    require(H(t)>r['a'] and (math.gcd(*t)>1 or H(t)>r['p']),f'Conflicting exclusion for {n}: {t}')
    if t not in r['hits']:
        r['hits'].append(t)
        r['hits'].sort(key=lambda t:(H(t),t))
    sync_first(r)

def record(a=0,p=0):
    return dict(a=a,p=p,hits=[],done=[0,0],goal=None,jobs=[],stages=0,first=True)

def complete(n,r):
    # All results from this rectangle are now in hits, including overshoots.
    b=height(*r['done'],n)
    for k in ('a','p'):
        t=best(r,k)
        r[k]=max(r[k],min(b,H(t)-1) if t else b)
    if b==LIMIT:r['catalogue_complete']=True
    sync_first(r)

def best(r,k='a'):
    return next((t for t in r['hits'] if k=='a' or math.gcd(*t)==1),None)
def certified(r,k='a'):
    t=best(r,k)
    return t is not None and H(t)==r[k]+1

def eligible(n,r,m):
    if m==4 and n in MINIMA_ONLY:return False
    if m==4:return bool(r['goal']) or not r.get('catalogue_complete',False)
    if m==3:return not r['hits']
    if not r['hits']:return False
    if m==1:return not certified(r)
    return best(r,'p') is None

def initial():
    blob=(ROOT/'seed.gz').read_bytes()
    require(hashlib.sha256(blob).hexdigest()=='d114824eebffc1bc0193f2b6cd56f4e845c515f2d73a21900d76e13c17ed0ba6','Invalid historical seed')
    return json.loads(gzip.decompress(blob))

def seed(raw):
    old=decode(raw)
    records,_=initial()
    for k,t in old['solutions'].items():store(records[k],int(k),t)
    for k,v in old['pending'].items():
        r=records[k]
        if height(*v['done'],int(k))>height(*r['done'],int(k)):r['done']=v['done']
    normalize_doubles(records)
    for n,rows in CUBE_MINIMA.items():
        store_batch(records[str(n)],n,rows)
    records.update(propagated(records,WITNESSES))
    for k,r in records.items():
        r['first']=not r['hits']
        r['discovery']=r['first']
        complete(int(k),r)
    return normalize_cubes(upgrade(dict(version=14,base=hashlib.sha256(raw).hexdigest(),records=records,mode=3,blocks=0),raw))

def parse(raw):
    digest,body=raw.split(b'\n',1)
    require(hashlib.sha256(body).hexdigest().encode()==digest,'Corrupt V14 checkpoint')
    s=json.loads(body)
    require(s['version']==14 and set(s['records'])=={str(n) for n in range(1,10001) if n%9 not in (4,5)},'Wrong coverage')
    for k,r in s['records'].items():
        require(0<=r['a']<=r['p'] and bool(r['goal'])==bool(r['jobs']),'Invalid record '+k)
        for t in r['hits']:
            verified(int(k),t)
            require(H(t)>r['a'] and (math.gcd(*t)>1 or H(t)>r['p']),'Contradiction '+k)
        require(type(r['first']) is bool and (r['first'] or bool(r['hits'])),'Missing solution '+k)
        # best() assumes ascending height. Normalize equal permutations too.
        r['hits']=[list(t) for t in sorted({tuple(canon(t)) for t in r['hits']},key=lambda t:(H(t),t))]
        sync_first(r)
    return normalize_cubes(s)

def read(folder):
    raw=(folder/'state.v4').read_bytes()
    path=folder/FILE
    s=parse(path.read_bytes()) if path.exists() else seed(raw)
    require(s['base']==hashlib.sha256(raw).hexdigest(),'Wrong base checkpoint')
    return upgrade(s,raw)

def save(folder,s):
    atomic(folder/FILE,encode(s))

def milestone(covered):
    h=100_000
    while h<=covered and h<LIMIT:h*=2
    return min(LIMIT,h)

def goal(n,r,m):
    # Exact inverse of the coverage inequality at the requested height.
    if r['goal']:return r['goal']
    d,z=r['done']
    b=max(height(d,z,n),r['p' if m==2 else 'a'])
    h=min(LIMIT,max(100,2*b))
    if m==4:
        # Expand by common height milestones. A certificate alone cannot
        # substitute for a rectangle that archived all of its witnesses.
        h=milestone(height(d,z,n))
    t=None if m==4 else best(r,'p' if m==2 else 'a')
    if t:h=min(h,H(t)-1 if m==1 else H(t))
    lo,hi=max(d,2*cube_root(n)),max(d,h)
    while lo<hi:
        mid=(lo+hi)//2
        if h<=mid or h**3-2*(h-mid-1)**3>n:hi=mid
        else:lo=mid+1
    return [lo,max(z,h)]

def active(s,m):
    return [int(k) for k,r in s['records'].items() if int(k) in TARGETS and eligible(int(k),r,m)]

def counts(s):
    return {i:len(active(s,i)) for i in [1,2,3,4]}

def export(folder,s):
    import io
    for filename,scope in [('all_solutions.csv',TARGETS),('small_solutions.csv',set(range(1,1001)))]:
        buf=io.StringIO()
        w=csv.writer(buf);w.writerow(['n','x','y','z','height','primitive','certified_minimum','certified_primitive_minimum','provisional','cube_family','minima_only'])
        for n in sorted(scope.intersection(map(int,s['records']))):
            r=s['records'][str(n)]
            for t in r['hits']:
                p=math.gcd(*t)==1
                w.writerow([n,*t,H(t),int(p),int(H(t)==r['a']+1),int(p and H(t)==r['p']+1),int(not certified(r)),family_label(t),int(n in MINIMA_ONLY)])
        atomic(folder/filename,buf.getvalue().encode())
    buf=io.StringIO()
    w=csv.writer(buf)
    w.writerow(['n','completed_D','completed_Z','complete_height','stored_triples','minima_only'])
    for n in sorted(TARGETS.intersection(map(int,s['records']))):
        r=s['records'][str(n)]
        w.writerow([n,*r['done'],height(*r['done'],n),len(r['hits']),int(n in MINIMA_ONLY)])
    atomic(folder/'catalogue.csv',buf.getvalue().encode())

def upgrade(s,raw):
    """Import V13 once. Never infer a cone from rectangular coverage."""
    if s.get('priority_version')==1:return s
    old=decode(raw)
    import copy
    for key,rho in initial()[1].items():
        if key in s['records']:s['records'][key]['rho']=rho
    for k,v in old['pending'].items():
        r=s['records'][k]
        for field in ('rho','probe','rate','samples','joint','last_cpu_seconds'):
            if field in v:r[field]=v[field]
        if not v['goal'] or not r['first']:continue
        D,Z=v['goal']
        if r['stages'] and r['done'][0]>=D and r['done'][1]>=Z:continue
        if r['goal']:
            r['paused14']={f:r[f] for f in ('done','goal','jobs','width') if f in r}
        for field in ('done','goal','jobs','cone','goal_cone','clock','extension_stamp'):
            if field in v:r[field]=copy.deepcopy(v[field])
        r['legacy']=True
        if not r.get('goal_cone'):
            require(D*195<=LIMIT,'Cone exceeds native range')
            r['goal_cone']=195
            # Above Z only: backfill already completed prime classes for each box.
            d,z=v['done']
            r['extra']=[]
            for a,b in [(d+1,D),(1,d)]:
                if a>b or b*195<=Z:continue
                j=next((x for x in v['jobs'] if x['a']==a),None)
                end=j['p']-1 if j else b
                if end:r['extra'].append([max(a,Z//195+1),b,1,end])
            from state import seal
            seal(r)
    s['priority_version']=1
    return s


def store_batch(r,n,hits):
    if not hits:return
    known=set(map(tuple,r['hits']))
    for t in hits:
        verified(n,t)
        t=tuple(canon(t))
        if excluded(n,t):continue
        require(H(t)>r['a'] and (math.gcd(*t)>1 or H(t)>r['p']),f'Conflicting exclusion for {n}: {t}')
        known.add(t)
    r['hits']=[list(t) for t in sorted(known,key=lambda t:(H(t),t))]
    sync_first(r)

def relatives(n,t):
    """Enumerate the complete scale family, including non-divisor siblings."""
    if omitted_double(n,t):return
    g=math.gcd(*t)
    if g==1 and n>1250:return
    base=n//(g**3)
    x,y,z=(v//g for v in t)
    for k in range(1,cube_root(10000//base)+1):
        if k==g:continue
        triple=(x*k,y*k,z*k)
        if not excluded(base*k**3,triple):
            yield base*k**3,triple

def propagated(records,sources):
    """Build verified replacement records without mutating worker snapshots."""
    pending={}
    for n,t in sources:
        for m,u in relatives(n,t):
            if str(m) in records:
                pending.setdefault(m,set()).add(u)
    changes={}
    for m,hits in pending.items():
        old=records[str(m)]
        hits.difference_update(map(tuple,old['hits']))
        if hits:
            updated=old.copy()
            store_batch(updated,m,hits)
            changes[str(m)]=updated
    return changes

def reconcile(s):
    # Also repair a compatible ledger subsequently written by an older runner.
    records=s['records']
    changes=propagated(records,((int(k),t) for k,r in records.items() for t in r['hits']))
    records.update(changes)
    s['scale_version']=1
    return s
