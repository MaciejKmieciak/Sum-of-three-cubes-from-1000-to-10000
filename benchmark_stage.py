"""Synthetic near-D=1e6 tail fixture: tests actual multiprocessing/checkpoints.

This creates deliberately artificial checkpoints in a temporary directory, NOT
mathematical coverage certificates. Never point it at production results.
"""
import argparse
import csv
import json
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

FILES=('solutions.csv','progress_bs_auto.json','unresolved.txt')
SCRIPT=Path(__file__).with_name('main_bs_auto_hybrid.py')


def run(folder, engine, nmin, nmax, workers, extra=()):
    start=time.perf_counter()
    result=subprocess.run([sys.executable,str(SCRIPT),'--engine',engine,
                           '--directory',str(folder),'--n-min',str(nmin),'--n-max',str(nmax),
                           '--workers',str(workers),'--stages','1','--checkpoint-blocks','100',*extra],
                          capture_output=True,text=True,check=True)
    elapsed=time.perf_counter()-start
    for line in result.stdout.splitlines():
        if line.startswith('[COMPLETED]'): print(line,flush=True)
    print(f'{engine}: {elapsed:.3f}s wall time',flush=True)
    return elapsed


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--repeats',type=int,default=2)
    p.add_argument('--targets',type=int,default=32)
    p.add_argument('--width',type=int,default=5000)
    a=p.parse_args()
    if min(a.workers,a.repeats,a.targets,a.width)<1 or a.width>=500000:
        p.error('Invalid fixture parameters')
    numbers=[n for n in range(1001,10001) if n%9 not in (4,5)][:a.targets]
    nmin,nmax=min(numbers),max(numbers)
    D,Z=1_000_000,10_000_000
    d0,z0=D-a.width,Z//2
    times={e:[] for e in ('previous','optimized')}
    with tempfile.TemporaryDirectory(prefix='cubes_stage_benchmark_') as root:
        root=Path(root); seed=root/'seed'; seed.mkdir()
        (seed/'solutions.csv').write_text('n,x,y,z\n')
        records={str(n):{'d':d0,'z':z0,'a':d0,'b':d0-a.width} for n in numbers}
        state={'version':2,'last':[d0,z0],'target':[D,Z],'scope':[nmin,nmax],'numbers':records}
        (seed/'progress_bs_auto.json').write_text(json.dumps(state))
        for repeat in range(a.repeats):
            outputs=[]
            for engine in (('previous','optimized') if repeat%2==0 else ('optimized','previous')):
                folder=root/f'{repeat}_{engine}'; shutil.copytree(seed,folder)
                times[engine].append(run(folder,engine,nmin,nmax,a.workers))
                outputs.append(tuple((folder/f).read_bytes() for f in FILES))
                final=json.loads((folder/'progress_bs_auto.json').read_text())
                assert final['target'] is None and final['last']==[D,Z]
                with (folder/'solutions.csv').open() as f:
                    for row in csv.DictReader(f):
                        assert sum(int(row[k])**3 for k in ('x','y','z'))==int(row['n'])
            assert outputs[0]==outputs[1], 'Persistent output differs'
    old,new=(statistics.median(times[e]) for e in ('previous','optimized'))
    print(f'{len(numbers)*2*a.width:,} potential pairs; median wall {old:.3f}s / {new:.3f}s = {old/new:.2f}x; identical files',flush=True)

if __name__=='__main__': main()
