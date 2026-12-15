"""Largest-prime-factor enumeration; integer rectangles remain unchanged.

Each d>1 belongs to exactly one largest prime p. Write d=p**e*m,
where all prime divisors of m are strictly smaller than p. Local roots
are composed incrementally; an empty local root set prunes the branch.
"""
from bisect import bisect_left, bisect_right
from functools import lru_cache
from math import isqrt
import numpy as np
from numba import njit
from sympy import primerange
import native

BASE_LIMIT = 1_000_000
PRIME_SEGMENT = 262144
COFACTOR_LIMIT = 100_000

@njit(cache=True, nogil=True)
def sieve_segment(lo, hi, base):
    mask = np.ones(hi-lo+1, np.bool_)
    for p in base:
        if p > hi//p:
            break
        first = max(p*p, lo + (-lo)%p)
        for k in range(first-lo, hi-lo+1, p):
            mask[k] = False
    if lo <= 1:
        for k in range(lo, min(hi,1)+1):
            mask[k-lo] = False
    return np.flatnonzero(mask) + lo

@lru_cache(maxsize=4)
def base_primes(limit):
    mask = np.ones(limit+1, dtype=np.bool_)
    mask[:2] = False
    for p in range(2,isqrt(limit)+1):
        if mask[p]: mask[p*p::p] = False
    return np.flatnonzero(mask).astype(np.int64)

def base_bound(limit):
    return min(BASE_LIMIT, max(32, 1 << (max(1,limit)-1).bit_length()))

@lru_cache(maxsize=16)
def segment(lo, hi):
    if native.LIB is not None and hi<=native.D_LIMIT:
        return native.prime_segment(lo,hi)
    if isqrt(hi) <= BASE_LIMIT:
        return tuple(map(int,sieve_segment(lo,hi,base_primes(base_bound(isqrt(hi))))))
    # Arbitrary-size prime enumeration beyond the bounded segmented sieve.
    return tuple(map(int,primerange(lo,hi+1)))

def primes_in(lo,hi):
    lo=max(2,lo)
    for left in range(lo,hi+1,PRIME_SEGMENT):
        yield from segment(left,min(hi,left+PRIME_SEGMENT-1))

class Enumerator:
    def __init__(self, local_roots, local_admissible, stop):
        self.local_roots = local_roots
        self.local_admissible = local_admissible
        self.stop = stop
        self.cofactor_table = lru_cache(maxsize=32)(self._cofactor_table)
        self.small_primes = lru_cache(maxsize=4)(lambda lim: tuple(primes_in(2,lim)))

    def roots(self,n,p,q):
        roots = self.local_roots(n%q,p,q)
        if p==3:
            roots=tuple(r for r in roots if pow(r,3,3*q)==n%(3*q))
        return roots

    @staticmethod
    def combine(m,roots,q,local):
        if m==1: return local
        if q==1: return roots
        inverse=pow(m,-1,q)
        return tuple(r+m*((t-r)*inverse%q) for r in roots for t in local)

    def products(self,n,limit,primes,index,m=1,roots=(0,),largest=1):
        """All products m*small prime powers, in descending factor order."""
        if self.stop.is_set(): return
        yield m,roots,largest
        maxp=limit//m
        for i in range(min(index,bisect_right(primes,maxp))-1,-1,-1):
            if self.stop.is_set(): return
            p=primes[i];q=p
            while q<=maxp:
                local=self.roots(n,p,q)
                if not local: break # roots modulo a higher power imply roots below
                yield from self.products(n,limit,primes,i,m*q,self.combine(m,roots,q,local),p if largest==1 else largest)
                q*=p

    def _cofactor_table(self,n,limit):
        primes=self.small_primes(limit)
        rows=sorted(self.products(n,limit,primes,len(primes)))
        return tuple(m for m,_,_ in rows),tuple(r for _,r,_ in rows),tuple(p for _,_,p in rows)

    def for_prime(self,n,p,lo,hi):
        if p==1:
            if lo<=1<=hi and self.local_admissible(n,1): yield 1,(0,)
            return
        if p>hi or (lo+p-1)//p>hi//p: return
        # A bounded table of cofactors is reusable even just below sqrt(hi).
        # The largest-factor column enforces strict ordering for every power.
        if hi//p<=COFACTOR_LIMIT and (p>hi//p or p>=64):
            q=p
            while q<=hi:
                local=self.roots(n,p,q)
                if not local: break
                cap=hi//q
                table_limit=min(COFACTOR_LIMIT,max(1,1<<(cap-1).bit_length()))
                ms,rs,largest=self.cofactor_table(n,table_limit)
                for i in range(bisect_left(ms,(lo+q-1)//q),bisect_right(ms,cap)):
                    if self.stop.is_set(): return
                    if largest[i]>=p: continue
                    m=ms[i];d=m*q
                    if self.local_admissible(n,d): yield d,self.combine(m,rs[i],q,local)
                q*=p
            return
        # All other cases: enumerate p powers then strictly smaller factors.
        q=p
        small_limit=min(p-1,hi//p)
        primes=self.small_primes(small_limit) if small_limit<=BASE_LIMIT else tuple(primes_in(2,small_limit))
        while q<=hi:
            if self.stop.is_set(): return
            local=self.roots(n,p,q)
            if not local: break
            for d,roots,_ in self.products(n,hi,primes,len(primes),q,local,p):
                if d>=lo and self.local_admissible(n,d): yield d,roots
            q*=p
