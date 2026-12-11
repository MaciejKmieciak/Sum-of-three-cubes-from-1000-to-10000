"""Build the optional native engine for this CPU. GCC or Clang on Linux."""
import argparse, os, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--portable',action='store_true');p.add_argument('--cxx',default=os.environ.get('CXX','g++'));a=p.parse_args()
root=Path(__file__).resolve().parent
temporary=root/'libcubes_native.so.tmp'
subprocess.run([a.cxx,'-std=c++17','-O3','-DNDEBUG','-fPIC','-shared',*([] if a.portable else ['-march=native','-mtune=native']),str(root/'native_engine.cpp'),'-o',str(temporary)],check=True)
os.replace(temporary,root/'libcubes_native.so')
print('Built',root/'libcubes_native.so')
