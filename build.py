"""Build on the Linux machine that will execute the search."""
import argparse,os,subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
p=argparse.ArgumentParser()
p.add_argument('--sanitize',action='store_true')
p.add_argument('--control',action='store_true',help='Also build V9 for paired tests')
a=p.parse_args()
for name in (['search','control'] if a.control else ['search']):
    flags=['-std=c++17','-O3','-march=native','-mtune=native','-DNDEBUG']
    if a.sanitize: flags+=['-fsanitize=undefined','-fno-sanitize-recover=all']
    if name=='search': flags+=['-DFAST9847']
    flags+=['-DGMP_WIDE','-shared','-fPIC','native_engine.cpp','-lgmpxx','-lgmp']
    subprocess.run([os.environ.get('CXX','g++'),*flags,'-o',name+'.tmp'],check=True)
    os.replace(name+'.tmp',name+'.so')
subprocess.run([os.environ.get('CXX','g++'),'-O3','-march=native','-std=c++17','density.cpp','-o','density.tmp'],check=True)
os.replace('density.tmp','density')
print('Build complete')
