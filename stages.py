"""Complete expansions with the real segmented-prime interface."""
from bench import *
def stage(k,n,d):
    t=time.process_time()
    counts=[0,0]
    for a,b,l,h in [(d+1,2*d,0,20*d),(1,d,(10*d if n==9847 else 17*d//2)+1,20*d)]:
        for p in range(1,b+1,1048576):
            hit,stats=k.scan(n,a,b,l,h,p,min(b,p+1048575))
            if hit:raise AssertionError(hit)
            for i,v in enumerate(stats):counts[i]+=v
    return counts,time.process_time()-t

if __name__=='__main__':
    ks=Original(),Kernel()
    out=csv.writer(sys.stdout)
    out.writerow('engine n box D Z moduli positions V12_s new_s speedup old1 new1 old2 new2 old3 new3 old4 new4'.split())
    for n in TARGETS:
        d=5000000
        times=[[],[]]
        for j in (0,1):stage(ks[j],n,100000)
        for i in range(4):
            for j in (i%2,1-i%2):
                counts,t=stage(ks[j],n,d)
                if i==0 and j==0:expected=counts
                if counts!=expected:raise AssertionError((n,counts,expected))
                times[j].append(t)
        x,y=map(statistics.median,times)
        out.writerow([engine(n),n,'both',2*d,20*d,*counts,x,y,x/y,*[t for pair in zip(*times) for t in pair]])
        sys.stdout.flush()
