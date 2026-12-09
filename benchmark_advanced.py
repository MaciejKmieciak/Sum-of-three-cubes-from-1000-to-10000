"""Representative strip benchmarks for the exact search engines (no startup/IPC)."""
import argparse
import random
import statistics
import threading
import time
import cProfile
import pstats
import numpy as np
import main_bs_auto_hybrid as m


def reset(engine):
    for fn in (m.prime_power_cube_roots,m.reference_cube_roots,m.prime_cube_plan,
               m.inverse_cube_exponent,m.factor_large_modulus):
        fn.cache_clear()
    m.init_worker(threading.Event(),100_000_000,'segmented',engine=engine)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--start',type=int,default=999001)
    p.add_argument('--count',type=int,default=1024)
    p.add_argument('--z-max',type=int,default=10_000_000)
    p.add_argument('--z-min',type=int,default=0)
    p.add_argument('--targets',type=int,default=64)
    p.add_argument('--block',type=int,default=250)
    p.add_argument('--batch',type=int,default=8)
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--profile',action='store_true')
    a=p.parse_args()
    if min(a.start,a.count,a.targets,a.block,a.batch,a.repeats)<1 or not 0<=a.z_min<=a.z_max:
        p.error('Invalid bounds')
    nlist=sorted(random.Random(55).sample([n for n in range(1001,10001) if n%9 not in (4,5)],a.targets))
    jobs=[(n,'a',lo,min(lo+a.block-1,a.start+a.count-1),a.z_min,a.z_max)
          for lo in range(a.start,a.start+a.count,a.block) for n in nlist]
    m.spf_sieve(32)
    m.search_d_numba(1,1,-1,1,np.array([0],dtype=np.int64))
    m.large_integer_sieve(0,0,0,0,0,0,1,1)
    m.compiled_hybrid_candidates(1,1,0,1,np.array([0],dtype=np.int64),1,4,m.EMPTY_INT64)
    m.compose_crt_int64(np.array([0],dtype=np.int64),np.array([0],dtype=np.int64),1,1,2)
    variants=[('previous',1),('optimized',1),('optimized',a.batch)]
    times={v:[] for v in variants}; expected=None
    def run(batch):
        return [r for i in range(0,len(jobs),batch) for r in m.worker_batch(jobs[i:i+batch])]
    for repeat in range(a.repeats):
        for variant in (variants if repeat%2==0 else list(reversed(variants))):
            reset(variant[0]); start=time.perf_counter(); result=run(variant[1]); elapsed=time.perf_counter()-start
            if expected is None: expected=result
            assert result==expected, 'Different ordered block results'
            times[variant].append(elapsed)
            print(f'{variant}: {elapsed:.4f}s, {sum(xyz is not None for _,xyz,_ in result)} solutions',flush=True)
    base=statistics.median(times[variants[0]])
    print(f'{len(nlist)*a.count:,} potential pairs; {len(jobs)} blocks; zmin={a.z_min:,}, zmax={a.z_max:,}')
    for variant in variants:
        t=statistics.median(times[variant]); print(f'{variant}: median {t:.4f}s; {base/t:.2f}x',flush=True)
    if a.profile:
        for variant in (variants[0],variants[-1]):
            reset(variant[0]); profile=cProfile.Profile(); profile.runcall(run,variant[1]); print(variant); pstats.Stats(profile).sort_stats('tottime').print_stats(15)

if __name__=='__main__': main()
