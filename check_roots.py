"""Instrument temporary copies of both builds before the screening step."""
import ctypes as C
from pathlib import Path
import tempfile,subprocess,os
from kernel import cube_root,mask27
from bench import TARGETS
root=Path(__file__).resolve().parent
def compile_trace(folder,tmp):
    source=(folder/'native_engine.cpp').read_text()
    marker=' int screen(U d,const Roots&r){'
    assert source.count(marker)==1
    source=source.replace('struct Engine{','static std::vector<std::array<U,2>> pairs_seen;\nstruct Engine{',1)
    source=source.replace(marker,marker+'''
    for(U z:r)pairs_seen.push_back({d,z});
    return 0;
''')
    source+='''
extern "C" const void* trace_data(){
 std::sort(pairs_seen.begin(),pairs_seen.end());
 return pairs_seen.data();
}
extern "C" U trace_size(){return pairs_seen.size();}
extern "C" void trace_clear(){pairs_seen.clear();}
'''
    cpp=tmp.with_suffix('.cpp')
    cpp.write_text(source)
    subprocess.run([os.environ.get('CXX','g++'),'-O2','-std=c++17','-DFAST9847','-DGMP_WIDE','-shared','-fPIC','-I',str(folder),str(cpp),'-lgmpxx','-lgmp','-o',str(tmp)],check=True)
    lib=C.CDLL(str(tmp))
    lib.trace_data.restype=C.c_void_p
    lib.trace_size.restype=C.c_uint64
    lib.scan.argtypes=[C.c_uint64]*9+[C.c_void_p]*3
    return lib
def trace(lib,n,lo,hi,p,end):
    lib.trace_clear()
    buf=(C.c_uint64*8)()
    rc=lib.scan(n,lo,hi,0,1,cube_root(n),mask27(n%27),p,end,buf,buf,None)
    if rc:raise RuntimeError(rc)
    size=lib.trace_size()
    return C.string_at(lib.trace_data(),16*size) if size else b''
with tempfile.TemporaryDirectory() as temp:
    libs=[compile_trace(f,Path(temp)/name) for f,name in [(root/'reference','old.so'),(root,'new.so')]]
    count=windows=0
    for n in TARGETS+(6108,):
        d=1342177280000 if n==9847 else 335544320000
        for args in [(1,300000,1,300000),(12345,234567,3,3),(1,3000000,5,11),
                     (d+1,2*d,1000000,1000039),(1,d,10000000,10000199)]:
            x,y=[trace(lib,n,*args) for lib in libs]
            if x!=y:raise AssertionError((n,args,len(x),len(y)))
            if n==9847 and args[-1]==3 and not x:raise AssertionError('missing powers of three')
            windows+=1
            count+=len(x)//16
    print(windows,'windows matched exactly, including',count,'(modulus, root) pairs')
