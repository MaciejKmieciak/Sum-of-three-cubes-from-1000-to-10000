"""Bounded native acceleration; exact Python fallback outside supported bounds."""
import ctypes as C
import os
from pathlib import Path
import numpy as np

U=C.c_uint64; I=C.c_int64; UP=C.POINTER(U); IP=C.POINTER(I); STOP_PTR=C.POINTER(C.c_uint32)
CALLBACK=C.CFUNCTYPE(C.c_int,U,U,UP,U)
D_LIMIT=2**63-1
Z_LIMIT=2**63-1
N_LIMIT=10**12
LIB=None
path=Path(__file__).with_name('libcubes_native.so')
if os.environ.get('CUBES_DISABLE_NATIVE')!='1' and path.exists():
    LIB=C.CDLL(str(path))
    if not hasattr(LIB,'cubes_native_abi') or LIB.cubes_native_abi()!=6:
        raise RuntimeError('Native library ABI mismatch; rebuild with python build_native.py')
    LIB.cubes_native.argtypes=[U,U,U,U,U,I,U,C.POINTER(C.c_uint8),UP,U,CALLBACK,UP,UP,STOP_PTR]
    LIB.cubes_native.restype=C.c_int
    LIB.cubes_stop_get.argtypes=[STOP_PTR]; LIB.cubes_stop_get.restype=C.c_int
    LIB.cubes_stop_set.argtypes=[STOP_PTR]; LIB.cubes_stop_set.restype=None
    LIB.cubes_write_primes.argtypes=[C.c_char_p,U]; LIB.cubes_write_primes.restype=C.c_int
    LIB.cubes_primes.argtypes=[U,U,UP,U]; LIB.cubes_primes.restype=C.c_int
    LIB.cubes_prime_backend.restype=C.c_int
    LIB.cubes_roots.argtypes=[U,U,U,UP,U];LIB.cubes_roots.restype=C.c_int

class StopFlag:
    """One-way cancellation token; native workers read the same atomic word.

    RawValue is only the shared allocation, not the synchronization mechanism.
    All accesses after construction are through the native atomic functions.
    Without a loaded native library the exact fallback uses an ordinary Event.
    """
    def __init__(self, ctx):
        self.word = ctx.RawValue(C.c_uint32, 0) if LIB is not None else None
        self.event = ctx.Event() if self.word is None else None

    def is_set(self):
        if self.word is None:
            return self.event.is_set()
        return bool(LIB.cubes_stop_get(C.byref(self.word)))

    def set(self):
        if self.word is None:
            self.event.set()
        else:
            LIB.cubes_stop_set(C.byref(self.word))


def unsupported_reason(n,lo,hi,zmin,zmax):
    """Use the same eligibility check for stage reporting and worker dispatch."""
    if LIB is None:
        return 'library unavailable or disabled'
    if not 1<=n<=N_LIMIT:
        return 'n outside native bounds'
    if not 1<=lo<=hi<=D_LIMIT:
        return 'D outside native bounds'
    if not 0<=zmin<=zmax<=Z_LIMIT:
        return 'Z outside native bounds'
    return None


def supported(n,lo,hi,zmin,zmax):
    return unsupported_reason(n,lo,hi,zmin,zmax) is None

def search(n,lo,hi,zmin,zmax,cr,mask,three,primes,stop,dense):
    """Returns (solution, complete, counters). Raises on native/callback failure."""
    pp=np.ascontiguousarray(primes,dtype=np.uint64)
    arr=np.ascontiguousarray(three,dtype=np.uint8)
    answer=(U*6)();stats=(U*2)();result=None;error=None
    @CALLBACK
    def cb(d,count,roots,reason):
        nonlocal result,error
        try:
            if stop.is_set():return 2
            if reason:raise RuntimeError(f"Unexpected native callback: {reason}")
            result=dense(int(d),tuple(roots[i] for i in range(count)))
            if stop.is_set():return 2
            return int(result is not None)
        except BaseException as e:
            error=e;return 3
    rc=LIB.cubes_native(n,lo,hi,zmin,zmax,cr,mask,arr.ctypes.data_as(C.POINTER(C.c_uint8)),pp.ctypes.data_as(UP),len(pp),cb,answer,stats,C.byref(stop.word))
    if error is not None:raise error
    if rc not in (0,1,2):raise RuntimeError(f'Native search failed: {rc}')
    if rc==1 and result is None:result=decode_answer(answer)
    return result,rc!=2,tuple(stats)


def decode_answer(answer):
    values=[]
    for i in range(0,6,2):
        u=int(answer[i]) | (int(answer[i+1])<<64)
        values.append(u-(1<<128) if u>>127 else u)
    return tuple(values)


def prime_segment(lo,hi):
    if LIB is None or not 0<=lo<=hi<=D_LIMIT or hi-lo>=1048576:
        raise ValueError('Unsupported native prime segment')
    # Except 2, all primes are odd.
    buf=np.empty((hi-lo)//2+2,dtype=np.uint64)
    k=LIB.cubes_primes(lo,hi,buf.ctypes.data_as(UP),len(buf))
    if k<0: raise RuntimeError(f'Native prime sieve failed: {k}')
    return tuple(map(int,buf[:k]))


def prepare_prime_table(D):
    """Publish a complete immutable table before dispatching stage jobs."""
    from math import isqrt
    import struct
    path=os.environ.get('CUBES_INTERNAL_PRIME_TABLE')
    if LIB is None or path is None or D>D_LIMIT: return
    target=Path(path); need=max(100000,isqrt(D)); bound=100000
    if target.exists():
        with target.open('rb') as f: bound=struct.unpack('=Q',f.read(8))[0]
        if bound>=need: return
    while bound<need: bound=min(isqrt(D_LIMIT),bound*2)
    temporary=target.with_suffix('.tmp')
    rc=LIB.cubes_write_primes(os.fsencode(temporary),bound)
    if rc!=0: raise RuntimeError(f'Prime table generation failed: {rc}')
    os.replace(temporary,target)
