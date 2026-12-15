"""Build the native engine for this CPU. GCC or Clang on Linux."""
import argparse, os, subprocess, shutil, shlex
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--portable',action='store_true')
p.add_argument('--cxx',default=os.environ.get('CXX','g++'))
p.add_argument('--libprimesieve',action='store_true',help='Opt in to the external libprimesieve backend')
a=p.parse_args()
root=Path(__file__).resolve().parent
flags=[]
if a.libprimesieve:
    if not shutil.which('pkg-config') or subprocess.run(['pkg-config','--exists','primesieve'],check=False).returncode:
        p.error('Install libprimesieve-dev and pkg-config before using --libprimesieve')
    flags=['-DCUBES_PRIMESIEVE']+shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','primesieve'],text=True))
print('Prime sieve:', 'libprimesieve' if flags else 'bundled native segmented sieve')
temporary=root/'libcubes_native.so.tmp'
subprocess.run([a.cxx,'-std=c++17','-O3','-DNDEBUG','-fPIC','-shared',*([] if a.portable else ['-march=native','-mtune=native']),str(root/'native_engine.cpp'),'-o',str(temporary),*flags],check=True)
os.replace(temporary,root/'libcubes_native.so')
print('Built',root/'libcubes_native.so')
