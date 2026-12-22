"""Build on the Linux machine that will execute the search."""
import argparse,os,subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
p=argparse.ArgumentParser()
p.add_argument('--sanitize',action='store_true')
a=p.parse_args()
flags=['-std=c++17','-O3','-march=native','-mtune=native','-DNDEBUG']
if a.sanitize: flags+=['-fsanitize=undefined','-fno-sanitize-recover=all']
flags+=['-DFAST9847','-DGMP_WIDE','-shared','-fPIC','native_engine.cpp','-lgmpxx','-lgmp']
subprocess.run([os.environ.get('CXX','g++'),*flags,'-o','search.tmp'],check=True)
os.replace('search.tmp','search.so')
subprocess.run([os.environ.get('CXX','g++'),'-O3','-march=native','-std=c++17','density.cpp','-o','density.tmp'],check=True)
os.replace('density.tmp','density')
print('Build complete')
