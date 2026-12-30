"""Plan a disjoint segment and commit it only after a complete scan."""
from dataclasses import dataclass
from state import advance, require, seal, next_job

@dataclass(frozen=True)
class Segment:
    indices: tuple
    a: int
    b: int
    l: int
    h: int
    p: int
    end: int
    cursor_top: int
    split: int
    old_z: int
    old_c: int
    top: int
    new_c: int

    def scan(self,n,k):
        return k.scan(n,self.a,self.b,self.l,self.h,self.p,self.end,
                      split=self.split,old_z=self.old_z,old_c=self.old_c,
                      top=self.top,new_c=self.new_c)

def slice_width(a,p):
    return 4_000_000_000*p if a==1 and p<=43 else None

def plan(r,width):
    """Keep distinct V4 box cursors, fusing only aligned complete prime classes."""
    require(1<=width<=1048576,'Invalid prime width')
    jobs=r['jobs']
    d,z=r['done']
    D,Z=r['goal']
    old_c=r.get('cone',0)
    new_c=r.get('goal_cone',0)
    j=next_job(r)
    p=j['p']
    end=min(j['b'],p+width-1)
    partial=j['z']!=j['l']
    if p<=255 or partial:end=p
    cursor_top=Z
    a,b,l=j['a'],j['b'],j['z']
    indices=(jobs.index(j),)
    if len(jobs)==2:
        other=jobs[1-indices[0]]
        if (p>43 and other['p']==p and not partial and other['z']==other['l']):
            indices=(0,1)
            a,b,l=1,D,0
            end=min(end,other['b'])
        elif p<other['p']:
            end=min(end,other['p']-1)
        else:
            end=p
    # In early prime classes advance exactly one slice of one box at a time.
    # A partial slice has a real absolute z cursor. The last slice includes
    # the entire optional extension above Z before the prime is committed.
    if len(indices)==1 and (step:=slice_width(a,p)):
        cursor_top=min(Z,l+step-1)
    h=max(Z,new_c*b) if cursor_top==Z else cursor_top
    return Segment(indices,a,b,l,h,p,end,cursor_top,d,max(0,z),old_c,Z,new_c)

def commit(r,seg):
    for i in reversed(seg.indices):
        j=r['jobs'][i]
        require(j['p']==seg.p and (len(seg.indices)==1 or j['z']==j['l']),
                'Stale segment')
        if advance(j,seg.end,seg.cursor_top):
            r['jobs'].pop(i)
    if not r['jobs']:
        finish_stage(r)
    else:seal(r)

def finish_stage(r):
    r['jobs']=[]
    r['done']=r['goal']
    r['goal']=None
    r['stages']+=1
    cone=r.pop('goal_cone',0)
    if cone:r['cone']=cone
    else:r.pop('cone',None)
    seal(r)
