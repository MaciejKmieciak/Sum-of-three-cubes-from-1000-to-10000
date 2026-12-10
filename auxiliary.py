"""Dynamic CRT wheel for exact quotient-polynomial square restrictions."""
import numpy as np
from numba import njit
MODULI=np.array([64,27,5,7,11,13,17,19,23,31],dtype=np.int64)
INVERSES=np.array([pow(3,-1,int(m)) if m!=27 else 0 for m in MODULI],dtype=np.int64)
MASKS=np.zeros((10,64),dtype=np.bool_)
for i,m in enumerate(MODULI):
    m=int(m) if m!=27 else 9
    for t in range(m): MASKS[i,t*t%m]=True
L=3*64*63*65*11*17*19*23*31
MAX_CLASSES=8192
MAX_PERIOD=2_000_000
MIN_BATCH=2048

def polynomial(n,d,z0,stride,sign):
    """v=4*sign*(n-z**3)/d-d**2, with z=z0+k*d*stride; exact setup."""
    w,rem=divmod(n-z0**3,d)
    if rem: raise ArithmeticError('Invalid residue class')
    return ((4*sign*w-d*d)%L,(-12*sign*z0*z0*stride)%L,
            (-12*sign*z0*d*stride**2)%L,(-4*sign*d*d*stride**3)%L)

@njit(cache=True,nogil=True)
def wheel_plan(c0,c1,c2,c3,parity,count):
    """Lift disjoint classes modulo coprime factors; cap cost and memory."""
    allowed=np.zeros((10,64),np.bool_)
    sizes=np.zeros(10,np.int64)
    for i in range(10):
        m=MODULI[i]
        a,b,c,e=c0%m,c1%m,c2%m,c3%m
        for k in range(m):
            v=(((e*k+c)*k+b)*k+a)%m
            if m==27: ok=v%3==0 and MASKS[i,v//3]
            else:
                q=v*INVERSES[i]%m
                ok=MASKS[i,q] and (m!=64 or q%4==parity)
            if ok:
                allowed[i,k]=True
                sizes[i]+=1
        if sizes[i]==0: return np.empty(0,np.int64),1,0
    offsets=np.empty(MAX_CLASSES,np.int64)
    scratch=np.empty(MAX_CLASSES,np.int64)
    offsets[0]=0
    used,period,lifted=1,1,0
    selected=np.zeros(10,np.bool_)
    for _ in range(10):
        best,best_score=-1,0.0
        for i in range(10):
            m=MODULI[i]
            if selected[i] or sizes[i]==m or period*m>MAX_PERIOD or used*sizes[i]>MAX_CLASSES: continue
            score=(count/period)*(1-sizes[i]/m)/m
            if score>best_score and score>=1.0: best_score,best=score,i
        if best<0: break
        m=MODULI[best]
        new_used=0
        for j in range(m):
            for a in range(used):
                k=offsets[a]+j*period
                if allowed[best,k%m]:
                    scratch[new_used]=k
                    new_used+=1
        lifted+=used*m
        offsets,scratch=scratch,offsets
        period*=m
        used=new_used
        selected[best]=True
    return offsets[:used],period,lifted

@njit(cache=True,nogil=True)
def wheel_candidates(c0,c1,c2,c3,parity,count):
    """Return the same modular survivors as V3, in ascending order.

    count <= 100000: every Horner multiply is below L*100000 < 2**63.
    For m coprime to 3, q=v/3 mod m uses the inverse of 3; for m=27
    divisibility and q mod 9 are tested directly. No assumption gcd(d,m)=1.
    """
    offsets,period,_=wheel_plan(c0,c1,c2,c3,parity,count)
    hits=np.empty(count,np.int64)
    used=0
    for a in offsets:
        for k in range(a,count,period):
            v=((((c3*k+c2)%L*k+c1)%L*k+c0)%L)
            if v%3: continue
            q=v//3
            if (q%4==parity and MASKS[0,q%64] and MASKS[1,q%9]
                    and MASKS[2,q%5] and MASKS[3,q%7] and MASKS[4,q%11]
                    and MASKS[5,q%13] and MASKS[6,q%17] and MASKS[7,q%19]
                    and MASKS[8,q%23] and MASKS[9,q%31]):
                hits[used]=k
                used+=1
    return np.sort(hits[:used])
