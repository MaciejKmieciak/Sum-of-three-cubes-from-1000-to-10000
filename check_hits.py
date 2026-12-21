"""Recover known Pair243 hits using the campaign's read-only CSV export."""
import csv,sys
from kernel import Kernel,engine
from reference.kernel import Kernel as Original

def largest(d):
    last=1
    p=2
    while p*p<=d:
        while d%p==0:
            last=p
            d//=p
        p+=1 if p==2 else 2
    return max(d,last)

if __name__=='__main__':
    engines=Original(),Kernel()
    total=0
    with open(sys.argv[1]) as f:
        next(f)
        for row in csv.reader(f):
            n,*xyz=map(int,row)
            if engine(n)!='Pair243':continue
            x,y,z=sorted(xyz,key=abs,reverse=True)
            d=abs(x+y)
            if not d:raise AssertionError(n)
            p=largest(d)
            for k in engines:
                hit,_=k.scan(n,d,d,abs(z),abs(z),p,p)
                if hit is None:raise AssertionError((n,d,p))
            total+=1
    print(total,'known Pair243 targets recovered by each build')
