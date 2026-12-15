"""Checkpoint-based stage completion, independent of the search engine.

Counts modulus/target/strip units (including locally rejected moduli), not
candidate positions or CPU time. A solved target's remaining work is retired.
Only committed prime cursors count. Large intervals use reproducible stratified
samples of largest prime factors; small intervals are counted exactly.
"""
from collections import Counter
from math import isqrt
from random import Random

import numpy as np
from numba import njit

from enumeration import base_primes

SAMPLE_SIZE = 262_144
WINDOW_SIZE = 1024
MAX_SAMPLED_BOUND = 2**63-1
SEGMENTED_SAMPLE_BOUND = 10**12
LARGE_SAMPLE_SIZE = 256
MAX_INTERVALS = 64


@njit(cache=True, nogil=True)
def largest_factors(lo, hi, primes):
    """Segmented factorization, with LPF(1)=1 (the search sentinel)."""
    remaining = np.arange(lo, hi + 1, dtype=np.int64)
    factors = np.ones(hi - lo + 1, dtype=np.int64)
    for p in primes:
        if p > hi // p:
            break
        first = (-lo) % p
        for i in range(first, len(remaining), p):
            if remaining[i] % p == 0:
                factors[i] = p
                while remaining[i] % p == 0:
                    remaining[i] //= p
    for i in range(len(remaining)):
        if remaining[i] > 1:
            factors[i] = remaining[i]
    return factors


class FactorDistribution:
    def __init__(self, lo, hi):
        self.lo, self.hi = lo, hi
        self.size = hi - lo + 1
        if hi > SEGMENTED_SAMPLE_BOUND:
            # At large D, segment factorization would repeatedly traverse an enormous
            # base table. Use independent stratified exact factorisations instead.
            from sympy import factorint
            count=min(self.size,LARGE_SAMPLE_SIZE)
            self.exact=count==self.size
            rng=Random((lo<<64)^hi)
            values=[];weights=[]
            for i in range(count):
                a=lo+self.size*i//count;b=lo+self.size*(i+1)//count
                v=rng.randrange(a,b)
                values.append(max(factorint(v),default=1));weights.append(b-a)
            order=np.argsort(np.asarray(values,dtype=np.int64))
            self.values=np.asarray(values,dtype=np.int64)[order]
            self.cumulative=None if self.exact else np.cumsum(np.asarray(weights,dtype=np.float64)[order])
            return
        self.exact = self.size <= SAMPLE_SIZE
        primes = base_primes(isqrt(hi))
        if self.exact:
            self.values = np.sort(largest_factors(lo, hi, primes))
            self.cumulative = None
            return
        # One random cyclic window per equal-sized stratum. Wrapping makes
        # inclusion probabilities equal even at a stratum's boundaries.
        rng = Random((lo << 64) ^ hi)
        count = SAMPLE_SIZE // WINDOW_SIZE
        values, weights = [], []
        for i in range(count):
            start = lo + self.size * i // count
            end = lo + self.size * (i + 1) // count
            length = end - start
            width = min(WINDOW_SIZE, length)
            offset = rng.randrange(length)
            first = start + offset
            n1 = min(width, end - first)
            parts = [largest_factors(first, first + n1 - 1, primes)]
            if n1 < width:
                parts.append(largest_factors(start, start + width - n1 - 1, primes))
            values.extend(parts)
            weights.append(np.full(width, length / width, dtype=np.float64))
        values = np.concatenate(values)
        weights = np.concatenate(weights)
        order = np.argsort(values)
        self.values = values[order]
        self.cumulative = np.cumsum(weights[order])

    def remaining(self, cursor):
        if cursor <= 0:
            return self.size
        if cursor >= self.hi:
            return 0
        i = int(np.searchsorted(self.values, cursor, side='right'))
        if self.exact:
            return self.size - i
        return max(0.0, min(self.size, self.size - (self.cumulative[i-1] if i else 0)))


def total_slots(record, D, Z):
    """Full stage delta before frozen d-prefixes and prime cursors."""
    return max(0, D - record['d']) + (record['d'] if Z > record['z'] else 0)


def strips(record, D, Z):
    if record['a'] < D and record.get('pa', 0) < D:
        yield record['a'] + 1, D, record.get('pa', 0)
    if Z > record['z'] and record['b'] < record['d'] and record.get('pb', 0) < record['d']:
        yield record['b'] + 1, record['d'], record.get('pb', 0)


class StageProgress:
    def __init__(self, state, unresolved, D, Z, total):
        self.total = total
        intervals = {(lo, hi) for n in unresolved
                     for lo, hi, _ in strips(state['numbers'][str(n)], D, Z)}
        # Avoid unbounded setup time for extreme bounds or unusual heterogeneous
        # checkpoints. The explicitly labeled fallback uses integer prime indices.
        self.index_only = len(intervals) > MAX_INTERVALS or any(hi > MAX_SAMPLED_BOUND for _, hi in intervals)
        self.distributions = {} if self.index_only else {
            key: FactorDistribution(*key) for key in sorted(intervals)
        }
        self.approximate = self.index_only or any(not v.exact for v in self.distributions.values())

    def text(self, state, unresolved, D, Z):
        work = Counter(strip for n in unresolved
                       for strip in strips(state['numbers'][str(n)], D, Z))
        left = 0
        for (lo, hi, cursor), count in work.items():
            if self.index_only:
                remaining = (hi - lo + 1) * (hi - cursor) // hi
            else:
                remaining = self.distributions[lo, hi].remaining(cursor)
            left += count * remaining
        percentage = max(0.0, min(100.0, 100 * (1 - left / self.total))) if self.total else 100.0
        # Never display 100% while any committed strip cursor is incomplete.
        if work:
            percentage = min(99.99, percentage)
        prefix = '~' if self.approximate else ''
        suffix = ' (index)' if self.index_only else ''
        return f'{prefix}{percentage:.2f}%{suffix}'
