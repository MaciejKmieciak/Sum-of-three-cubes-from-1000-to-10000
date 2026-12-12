"""Bounded native acceleration; exact Python fallback outside supported bounds."""
import ctypes as C
import os
from pathlib import Path
import numpy as np

U=C.c_uint64; I=C.c_int64; UP=C.POINTER(U); IP=C.POINTER(I)
CALLBACK=C.CFUNCTYPE(C.c_int,U,U,UP,U)
D_LIMIT=10**12
Z_LIMIT=10**12
N_LIMIT=10**12
LIB=None
path=Path(__file__).with_name('libcubes_native.so')
if os.environ.get('CUBES_DISABLE_NATIVE')!='1' and path.exists():
    LIB=C.CDLL(str(path))
    if not hasattr(LIB,'cubes_native_abi') or LIB.cubes_native_abi()!=2:
        raise RuntimeError('Native library ABI mismatch; rebuild with python build_native.py')
    LIB.cubes_native.argtypes=[U,U,U,U,U,I,U,C.POINTER(C.c_uint8),UP,U,CALLBACK,IP,UP]
    LIB.cubes_native.restype=C.c_int
    LIB.cubes_roots.argtypes=[U,U,U,UP,U];LIB.cubes_roots.restype=C.c_int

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
    answer=(I*3)();stats=(U*2)();result=None;error=None
    @CALLBACK
    def cb(d,count,roots,reason):
        nonlocal result,error
        try:
            if stop.is_set():return 2
            if reason:return 0
            result=dense(int(d),tuple(roots[i] for i in range(count)))
            if stop.is_set():return 2
            return int(result is not None)
        except BaseException as e:
            error=e;return 3
    rc=LIB.cubes_native(n,lo,hi,zmin,zmax,cr,mask,arr.ctypes.data_as(C.POINTER(C.c_uint8)),pp.ctypes.data_as(UP),len(pp),cb,answer,stats)
    if error is not None:raise error
    if rc not in (0,1,2):raise RuntimeError(f'Native search failed: {rc}')
    if rc==1 and result is None:result=tuple(answer)
    return result,rc!=2,tuple(stats)
