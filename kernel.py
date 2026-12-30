"""One synchronous native segment at a time in each process."""
from pathlib import Path
import ctypes as C
import os, sys
from functools import lru_cache

ROOT=Path(__file__).resolve().parent
LIMIT=2**63-1
U=C.c_uint64
P=C.POINTER(U)
FLAG=C.c_uint32

@lru_cache(None)
def cube_root(n):
    k=0
    while (k+1)**3<=n:k+=1
    return k

@lru_cache(None)
def mask27(residue):
    cubes={pow(z,3,27) for z in range(27)}
    return sum(1<<d for d in range(27) if any((residue-x**3-(s-x)**3)%27 in cubes
                                              for s in (d,-d) for x in range(27)))

def family(n):
    if n==9847:return '9847'
    if n%9 in (2,7):return 'pair'
    return 'classic'

@lru_cache(None)
def engine(n):
    if n==9847:return 'Fast9847'
    if n%9 in (2,7):return 'Pair243'
    if n%9 in (3,6):
        return 'BS' if all(n%i**3 for i in range(2,cube_root(n)+1)) else 'Packed9'
    return 'V9-generic'

class Kernel:
    def __init__(self,flag=None):
        os.environ.pop('CUBES_INTERNAL_PRIME_TABLE',None)
        if sys.byteorder!='little':raise RuntimeError('Use a little-endian Linux CPU')
        lib=self.lib=C.CDLL(str(ROOT/'search.so'))
        if not hasattr(lib,'shared_crt_enabled') or lib.cubes_native_abi()!=16:
            raise RuntimeError('Rebuild the V16 native library')
        lib.scan_region.argtypes=[U]*14+[P,P,C.POINTER(FLAG)]
        lib.scan_region.restype=C.c_int
        self.flag=flag if flag is not None else FLAG()
        lib.hit_count.restype=U
        lib.get_hit.argtypes=[U,P]
        self.ans=(U*6)()
        self.stats=(U*2)()

    def scan(self,n,a,b,l,h,start,end,*,split=0,old_z=0,old_c=0,top=None,new_c=0):
        """Intersect a closed slice with the exact difference of two domains."""
        if top is None:top=h
        if not (1<=n<=10000 and 1<=a<=b<=LIMIT and 0<=l<=h<=LIMIT
                and 1<=start<=end<=b and end-start<1048576
                and 0<=split<=LIMIT and 0<=old_z<=LIMIT and 0<=top<=LIMIT
                and 0<=old_c<=LIMIT and old_c*split<=LIMIT and 0<=new_c*b<=LIMIT):
            raise ValueError((n,a,b,l,h,start,end,split,old_z,old_c,top,new_c))
        self.lib.clear_hits()
        rc=self.lib.scan_region(n,a,b,l,h,cube_root(n),mask27(n%27),start,end,
                                split,old_z,old_c,top,new_c,
                                self.ans,self.stats,C.byref(self.flag))
        if rc==2:raise InterruptedError
        if rc not in (0,1):raise RuntimeError(f'native error {rc} for {n} at {start}')
        if rc:raise RuntimeError('Unexpected early termination')
        hits=set()
        for i in range(self.lib.hit_count()):
            self.lib.get_hit(i,self.ans)
            raw=bytes(self.ans)
            x,y,z=t=tuple(int.from_bytes(raw[j:j+16],'little',signed=True) for j in (0,16,32))
            d,u=abs(x+y),abs(z)
            if (x**3+y**3+z**3!=n or not a<=d<=b or not l<=u<=h or
                u>max(top,new_c*d) or (d<=split and u<=max(old_z,old_c*d))):
                raise ArithmeticError((n,t))
            hits.add(tuple(sorted(t,key=lambda x:(-abs(x),-x))))
        return hits,tuple(self.stats)
