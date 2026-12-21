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

def engine(n):
    if n==9847:return 'Fast9847'
    if n%9 in (2,7):return 'Pair243'
    if n%9 in (3,6) and all(n%i**3 for i in range(2,cube_root(n)+1)):return 'BS'
    return 'V9-generic'

class Kernel:
    def __init__(self,control=False,flag=None):
        os.environ.pop('CUBES_INTERNAL_PRIME_TABLE',None)
        if sys.byteorder!='little':raise RuntimeError('Use a little-endian Linux CPU')
        lib=self.lib=C.CDLL(str(ROOT/('control.so' if control else 'search.so')))
        if (not control and not hasattr(lib,'shared_crt_enabled')) or lib.cubes_native_abi()!=6 or hasattr(lib,'fast9847_enabled')==control:
            raise RuntimeError('Rebuild native libraries')
        lib.scan.argtypes=[U]*9+[P,P,C.POINTER(FLAG)]
        lib.scan.restype=C.c_int
        self.flag=flag if flag is not None else FLAG()
        self.ans=(U*6)()
        self.stats=(U*2)()

    def scan(self,n,a,b,l,h,start,end):
        if not (1<=n<=10000 and 1<=a<=b<=LIMIT and 0<=l<=h<=LIMIT
                and 1<=start<=end<=b and end-start<1048576):
            raise ValueError((n,a,b,l,h,start,end))
        rc=self.lib.scan(n,a,b,l,h,cube_root(n),mask27(n%27),start,end,
                         self.ans,self.stats,C.byref(self.flag))
        if rc==2:raise InterruptedError
        if rc not in (0,1):raise RuntimeError(f'native error {rc} for {n} at {start}')
        hit=None
        if rc:
            raw=bytes(self.ans)
            hit=[int.from_bytes(raw[i:i+16],'little',signed=True) for i in range(0,48,16)]
            x,y,z=hit
            if x**3+y**3+z**3!=n or not a<=abs(x+y)<=b or not l<=abs(z)<=h:
                raise ArithmeticError((n,hit))
        return hit,tuple(self.stats)
