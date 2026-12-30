"""CPU estimates and queue priorities. No forecast alters the search domain."""
import math
import time
from functools import lru_cache
from statistics import median
from kernel import Kernel, engine, family
from state import height

@lru_cache(None)
def smooth_table(step=256):
    # Dickman function for estimating the share of d with largest prime < p.
    # Integrate u*rho(u) = integral from u-1 to u of rho(t) dt.
    values=[1.]*(step+1)
    for i in range(step+1,10*step+1):
        values.append((.5*values[i-step]+sum(values[i-step+1:i]))/(i-.5))
    return values

def covered(j,table):
    a,b,p=j['a'],j['b'],j['p']
    partial=(j['z']-j['l'])/(j['h']-j['l']+1)
    if p==1:return partial/(b-a+1) if a==1 else 0.
    if p==2 and not partial:return float(a==1)/(b-a+1)
    scale=((len(table)-1)//10)/math.log1p(p-2+partial)
    # Average across the box, interpolating a partially finished z slice.
    def share(x):
        if x<=p-1:return 1.
        index=math.log(x)*scale
        i=int(index)
        if i>=len(table)-1:return 0.
        return table[i]+(index-i)*(table[i+1]-table[i])
    first=int(a==1)
    a+=first
    if a>b:return 1.
    count=min(64,b-a+1)
    fraction=sum(share(a+(k+.5)*(b-a+1)/count-.5) for k in range(count))/count
    return (first+fraction*(b-a+1))/(first+b-a+1)

def stage_percent(rec,table):
    # Weight by (d, |z|) area. Completed boxes disappear from jobs.
    d,z=rec['done']
    D,Z=rec['goal']
    total=D*(Z+1)-d*(z+1)
    done=total
    for j in rec['jobs']:
        size=(j['b']-j['a']+1)*(j['h']-j['l']+1)
        done-=size
    estimate=done+sum((j['b']-j['a']+1)*(j['h']-j['l']+1)*covered(j,table)
                      for j in rec['jobs'])
    return min(99.99,max(0.,100*estimate/total))

# Height through which the smaller integer has no known remaining search.
EXTERNAL = {921:897652241085754196, 975:897652241085754196}
REFERENCE = 100_000

def effective(s,n,r,goal):
    """Average intensity on the log-height interval for this stage."""
    rho=r['rho']
    low=max(1,height(*r['done'],n))
    high=max(low,height(*goal,n))
    d,z=r['done']
    D,Z=goal
    # For single-axis expansions beyond a binding height limit, use a
    # geometric-mean log increment as a proxy for the searched tails.
    span=math.log(2) if D==2*d and Z==2*z else math.log1p((high-low)/low)
    if not span:
        span=.5*(math.log1p((D-d)/max(1,d))+math.log1p((Z-z)/max(1,z)))
    if n%8:return rho,span
    base=n//8
    other=s['pending'].get(str(base))
    limit=EXTERNAL.get(base,0)
    if other:limit=max(limit,height(*other['done'],base))
    if limit*2<=low or high==low:return rho,span
    overlap=1. if limit*2>=high else min(1.,math.log1p((limit*2-low)/low)/span)
    # At 2, primitive local mass is 3/4. The even branch has
    # mass sigma_2(base), where sigma_2(odd)=1.
    mass=0.
    while base%8==0:
        mass+=.75
        base//=8
    mass+=.75 if base%2==0 else 1.
    return rho*(1-overlap*mass/(mass+.75)),span

def estimate(r,goal):
    d,z=r['done']
    D,Z=goal
    # Extrapolate native timings linearly in expansion widths.
    a,b=r.get('probe',(.01,.01))
    # Apply the joint advantage to the shared fraction of both widths.
    dx,dy=D-d,(Z-z)/10
    shared=min(dx,dy) if d else 0
    return (a*(dx-shared)+b*(dy-shared)+r.get('joint',a+b)*shared)/REFERENCE

def start_clock(r):
    fraction=1-stage_percent(r,smooth_table())/100
    r['clock']=dict(seconds=0.,baseline=estimate(r,r['goal'])*fraction,fraction=fraction)

def learn(r):
    clock=r.pop('clock')
    seconds=clock['seconds']
    # Don't extrapolate a tiny imported tail to an entire stage.
    if seconds>0 and clock['fraction']>=.1:
        sample=seconds/clock['baseline']
        r['rate']=.7*sample+.3*r.get('rate',sample)
        r['samples']=r.get('samples',0)+1
    r['last_cpu_seconds']=seconds
    return seconds

def probe(n,k):
    """Collect witnesses from calibration without crediting any coverage."""
    m=20000
    values=[]; witnesses=set()
    for a,b,l,h,split in [(m+1,2*m,0,20*m,0),(1,m,10*m+1,20*m,0),(1,2*m,0,20*m,m)]:
        samples=[]
        for _ in range(3):
            start=time.process_time()
            hits,_=k.scan(n,a,b,l,h,1,b,split=split,old_z=10*m if split else 0)
            witnesses.update(hits)
            samples.append(max(1.e-6,time.process_time()-start))
        values.append(median(samples)*REFERENCE/m)
    return values,witnesses

def ranking(s,mode,targets):
    from campaign import goal,best,H
    records=s['records']
    groups={}
    for n in targets:
        r=records[str(n)]
        if 'rate' in r:groups.setdefault(engine(n),[]).append(r['rate'])
    factors={name:median(vals) for name,vals in groups.items()}
    ranked=[]
    for n in targets:
        r=records[str(n)]
        g=goal(n,r,mode)
        low=max(1,r['p' if mode==2 else 'a'])
        high=height(*g,n)
        rho=r.get('rho',.1)
        if r.get('legacy'):
            rho,span=effective({'pending':records},n,r,g)
        else:
            if mode==1:high=min(high,H(best(r))-1)
            span=math.log1p(max(0,high-low)/low)
            if mode==2 and n%8==0:
                # Discount the even branch using V13's local mass at 2.
                base=n//8
                mass=0.
                while base%8==0:mass+=.75;base//=8
                mass+=.75 if base%2==0 else 1.
                rho*=.75/(mass+.75)
        remaining=1-stage_percent(r,smooth_table())/100 if r['jobs'] else 1.
        lam=rho*span*remaining
        prob=-math.expm1(-lam)
        cost=estimate(r,g)*r.get('rate',factors.get(engine(n),1.))
        if r.get('extra'):
            cost+=cost*sum((end-p+1)/b for a,b,p,end in r['extra'])
        # V13 expected CPU to a hit or stage end, independent of certification cost.
        hours=max(1e-12,cost*remaining*(prob/lam if lam else 1.)/3600)
        score=prob/hours
        ranked.append((not r.get('legacy',False),-score,n,prob,hours))
    return sorted(ranked)

def time_percent(r):
    """Estimate CPU share of the full stage, including work before a restart."""
    if not r['goal']:
        return 0.
    d,z=r['done']
    D,Z=r['goal']
    # Large primes have a nearly linear sieve cost. Cofactor work follows
    # smooth-number mass. Small d also produces long z progressions,
    # particularly in a fresh rectangle. Interpolate within a partial slice.
    def share(j):
        partial=(j['z']-j['l'])/(j['h']-j['l']+1)
        p=j['p']-1+partial
        tail=.55 if j['a']==1 and not d else .14 if j['a']==1 else 0.
        return (.22*p/j['b'] + tail*math.log1p(p)/math.log1p(j['b'])
                + (.78-tail)*covered(j,smooth_table()))
    # Weight the two strips separately using the target's measured costs.
    a,b=r.get('probe',(.01,.01))
    weights={d+1:a*(D-d)} if D>d else {}
    if d and Z>z:weights[1]=b*(Z-z)/10
    total=sum(weights.values())
    left=sum(weights[j['a']]*(1-share(j)) for j in r['jobs'])
    if r.get('goal_cone'):
        # Extension work above Z follows d. Backfill has its own cursor.
        for start,end,p,last in r.get('extra',[]):
            box=dict(a=start,b=end,l=0,z=0,h=0,p=p)
            left+=a*(end-start+1)*max(0,share(dict(box,p=last+1))-share(box))
        total+=a*max(0,D-Z//r['goal_cone'])
        left+=sum(a*max(0,j['b']-max(j['a']-1,Z//r['goal_cone']))*
                  (1-share(j)) for j in r['jobs'])
    fraction=max(0.,min(1.,1-left/max(total,1e-12)))
    clock=r.get('clock',{})
    baseline=clock.get('baseline',0)*r.get('rate',1.)
    elapsed=clock.get('seconds',0)
    if baseline>0 and elapsed>0:
        # A clock may start partway through an imported stage.
        timed=1-clock['fraction']*baseline*(1-fraction)/(
            elapsed*clock['fraction']+baseline*(1-fraction))
        fraction=.7*fraction+.3*timed
    return min(99.99,100*fraction)

def catalogue_key(n,r):
    # Finish a common height frontier before advancing to deeper stages.
    # Within a frontier, favour resumptions, then projected yield / CPU.
    from campaign import goal,milestone
    g=goal(n,r,4)
    low=height(*r['done'],n)
    cost=estimate(r,g)*r.get('rate',1.)
    return (milestone(low),not bool(r['jobs']),-r.get('rho',.1)/max(cost,1e-12),low,n)
