"""Automatic search for sums of three cubes.
Simplified Booker-Sutherland method, CRT, Numba, and multiprocessing.
Expands rectangles in d and |z| without rechecking completed regions.
Saves version 2 state in progress_bs_auto.json; imports legacy version 1 state.
Arbitrary precision: compiled modular sieve and exact Python integer verification.
Reports guaranteed coverage and upper bounds on components after each stage.
Uses cached segmented factorization, specialized cube roots, local congruence
rejection, batched targets, and compiled short-progression screening by default.
"""
import argparse
import csv
import json
import math
import multiprocessing as mp
import os
import signal
import time
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import islice, groupby
from pathlib import Path

import numpy as np
from numba import njit
from sympy import factorint
from sympy.ntheory.residue_ntheory import nthroot_mod

# ================= CONFIGURATION =================
N_MIN = 1001
N_MAX = 10000
D_MAX = 10000  # initial D
Z_MAX = 100000  # initial Z
GROWTH_FACTOR = 2
SPF_LIMIT = 100_000_000  # legacy SPF limit; prime-sieve ceiling in segmented mode
SEGMENT_SIZE = 1024
SEGMENT_CACHE_SIZE = 16
MAX_PRIME_SIEVE = 1_000_000  # bound temporary and persistent sieve memory
CANDIDATE_BATCH_SIZE = 100_000
DEFAULT_WORKERS = min(16, max(1, (os.cpu_count() or 2) - 1))
D_BLOCK_SIZE = 250
TARGET_BATCH_SIZE = 8
COMPILED_D_LIMIT = 100_000_000
DIRECT_CUBE_LIMIT = 2_000_000
MAX_SHORT_PROGRESSION = 2048
COMPILED_Z_LIMIT = 100_000_000
COMPILED_N_LIMIT = 10**12
CHECKPOINT_INTERVAL = 20  # completed blocks
DEFAULT_DIRECTORY = Path(__file__).resolve().parent
# =================================================

QR64 = np.array([any(i*i % 64 == j for i in range(64)) for j in range(64)])
QR63 = np.array([any(i*i % 63 == j for i in range(63)) for j in range(63)])
QR65 = np.array([any(i*i % 65 == j for i in range(65)) for j in range(65)])
QR11 = np.array([any(i*i % 11 == j for i in range(11)) for j in range(11)])
QR17 = np.array([any(i*i % 17 == j for i in range(17)) for j in range(17)])
QR19 = np.array([any(i*i % 19 == j for i in range(19)) for j in range(19)])
QR23 = np.array([any(i*i % 23 == j for i in range(23)) for j in range(23)])
QR31 = np.array([any(i*i % 31 == j for i in range(31)) for j in range(31)])
# M is a multiple of all quadratic-residue filter moduli.
# L=3*M allows (v/3) mod M to be calculated without modular division by 3.
M = 64*63*65*11*17*19*23*31
L = 3*M
assert 8*L < 2**63



@njit(cache=True, nogil=True)
def spf_sieve(limit):
    """Smallest prime factor of each integer <= limit (entries 0 and 1 are zero)."""
    spf = np.zeros(limit + 1, dtype=np.int32)
    for i in range(2, limit + 1):
        if spf[i] == 0:
            spf[i] = i
            if i <= limit // i:
                for j in range(i*i, limit + 1, i):
                    if spf[j] == 0:
                        spf[j] = i
    return spf


@lru_cache(maxsize=100000)
def reference_cube_roots(a, p, q):
    """All r modulo q=p**e satisfying r**3 == a (mod q)."""
    if q == p and a == 0:
        return (0,)
    if a % p != 0 and p % 3 == 2:
        phi = q - q // p
        return (pow(a, pow(3, -1, phi), q),)
    if p % 3 == 1 and a % p != 0:
        if pow(a, (p-1)//3, p) != 1:
            return ()
    # Also handles p=3 and singular roots (p divides a).
    return tuple(map(int, nthroot_mod(a, 3, q, all_roots=True)))


@lru_cache(maxsize=32768)
def prime_cube_plan(p):
    """For p == 1 mod 3, cache the 3-primary subgroup and inverse exponent."""
    t, order = p-1, 1
    while t % 3 == 0:
        t //= 3
        order *= 3
    nonresidue = 2
    while pow(nonresidue, (p-1)//3, p) == 1:
        nonresidue += 1
    generator = pow(nonresidue, t, p)
    omega = pow(generator, order//3, p)
    u = pow(3, -1, t) if t > 1 else 0
    return t, order, generator, omega, omega*omega % p, u


@lru_cache(maxsize=32768)
def inverse_cube_exponent(p, q):
    return pow(3, -1, q-q//p)


def unit_cube_roots(a, p, q):
    """All roots of a unit modulo a prime power, in ascending order."""
    if p % 3 == 2:
        return (pow(a, inverse_cube_exponent(p, q), q),)
    if p == 3:
        if q == 3:
            return (a % 3,)
        if a % 9 not in (1, 8):
            return ()
        # A root modulo 3**k can be adjusted by a multiple of 3**(k-1)
        # to solve the congruence modulo 3**(k+1). For a unit r, r*r=1 mod 3.
        r = 1 if a % 3 == 1 else 2
        modulus = 9
        while modulus < q:
            digit = ((a-r**3)//modulus) % 3
            r += digit*(modulus//3)
            modulus *= 3
        return (r, r+q//3, r+2*(q//3))

    # First solve in the prime field. The multiplicative group splits into
    # coprime components of orders t and 3**s. Reject noncubes before
    # computing a modulus plan (including a cubic nonresidue).
    a0 = a % p
    if pow(a0, (p-1)//3, p) != 1:
        return ()
    t, order, g, omega, omega2, u = prime_cube_plan(p)
    r = pow(a0, u, p)
    if order > 3:
        # b = a0 / r**3 belongs to the subgroup generated by g and is a cube.
        # Recover log_g(b) one ternary digit at a time, starting at digit 1.
        b = pow(a0, (1-3*u) % (p-1), p)
        logarithm, place = 0, 3
        while place < order and b != 1:
            digit_value = pow(b, order//(3*place), p)
            digit = 0 if digit_value == 1 else (1 if digit_value == omega else 2)
            if digit:
                offset = digit*place
                logarithm += offset
                b = b*pow(g, order-offset, p) % p
            place *= 3
        r = r*pow(g, logarithm//3, p) % p
    roots = (r, r*omega % p, r*omega2 % p)
    if q != p:
        # Simple Hensel roots: the derivative 3*r**2 is invertible mod p.
        lifted = []
        for root in roots:
            inverse = pow(3*root*root, -1, p)
            modulus = p
            while modulus < q:
                digit = ((a-root**3)//modulus)*inverse % p
                root += digit*modulus
                modulus *= p
            lifted.append(root)
        roots = lifted
    return tuple(sorted(roots))


@lru_cache(maxsize=100000)
def prime_power_cube_roots(a, p, q):
    """Exact specialized roots for 0 <= a < q=p**e, with p prime."""
    if a % p:
        return unit_cube_roots(a, p, q)
    if q == p:
        return (0,)
    if a == 0:
        # x**3 == 0 iff v_p(x) >= ceil(e/3).
        step, power = 1, 1
        while power < q:
            power *= p**3
            step *= p
        return tuple(range(0, q, step))
    valuation, unit, reduced = 0, a, q
    while unit % p == 0:
        valuation += 1
        unit //= p
        reduced //= p
    if valuation % 3:
        return ()
    scale = p**(valuation//3)
    roots = unit_cube_roots(unit, p, reduced)
    # Each unit root gives scale**2 lifts. Loop in ascending order to match
    # the reference backend and preserve deterministic first-solution search.
    return tuple(scale*(r+j*reduced) for j in range(scale*scale) for r in roots)


@lru_cache(maxsize=8192)
def factor_large_modulus(d):
    return tuple((int(p), int(e)) for p, e in factorint(d).items())


def modular_cube_roots(n, d, spf, root_solver=prime_power_cube_roots):
    """Cube roots via prime powers and CRT, with no int32 limit on d."""
    if d < len(spf):
        remaining = d
        factors = []
        while remaining > 1:
            p = int(spf[remaining])
            e = 0
            while remaining % p == 0:
                remaining //= p
                e += 1
            factors.append((p, e))
    else:
        factors = factor_large_modulus(d)
    m = 1
    roots = [0]
    for p, e in factors:
        q = p**e
        local_roots = root_solver(n % q, p, q)
        if not local_roots:
            return []
        inverse = pow(m, -1, q)
        roots = [r + m * (((s-r)*inverse) % q)
                 for r in roots for s in local_roots]
        m *= q
    return roots


def crt_plan(factors):
    """Prepare modulus-dependent CRT coefficients once, using Python integers."""
    modulus = 1
    plan = []
    for p, e in factors:
        q = p**e
        plan.append((p, q, modulus, pow(modulus, -1, q)))
        modulus *= q
    return tuple(plan)


def cube_roots_from_plan(n, plan, root_solver=prime_power_cube_roots):
    """Combine all prime-power roots using a previously computed CRT plan."""
    roots = [0]
    for p, q, modulus, inverse in plan:
        local_roots = root_solver(n % q, p, q)
        if not local_roots:
            return []
        roots = [r + modulus * (((s-r)*inverse) % q)
                 for r in roots for s in local_roots]
    return roots


@njit(cache=True, nogil=True)
def compose_crt_int64(roots, local, modulus, inverse, q):
    """Ordered CRT product. Caller guarantees d <= 2**31-1."""
    result = np.empty(len(roots)*len(local), dtype=np.int64)
    i = 0
    for r in roots:
        for t in local:
            result[i] = r + modulus * (((t-r)*inverse) % q)
            i += 1
    return result


def optimized_roots_from_plan(n, plan, root_solver=prime_power_cube_roots, search_filter=False):
    """Reject nonresidues before forming CRT products; preserve root order."""
    if not plan:
        return [0]
    local = []
    for p, q, modulus, inverse in plan:
        roots = root_solver(n % q, p, q)
        if search_filter and p == 3:
            # If 3 divides d, 3d divides x^3+y^3. Cubing any lift
            # of r modulo q gives the same residue modulo 3q.
            # Filter before CRT; the surviving root order is unchanged.
            roots = tuple(r for r in roots if pow(r, 3, 3*q) == n % (3*q))
        if not roots:
            return []
        local.append(roots)
    roots = list(local[0])
    safe = plan[-1][1]*plan[-1][2] <= 2**31-1
    for (_, q, modulus, inverse), values in zip(plan[1:], local[1:]):
        if safe and len(roots)*len(values) >= 128:
            roots = compose_crt_int64(np.asarray(roots, dtype=np.int64),
                                      np.asarray(values, dtype=np.int64),
                                      modulus, inverse, q).tolist()
        else:
            roots = [r + modulus * (((t-r)*inverse) % q)
                     for r in roots for t in values]
    return roots


# If x+y = +/-d, enumerate all possible sums modulo 27 exactly.
# Rows indexed by n % 27, stored as bitmasks of allowed d residues.
def local_masks(modulus):
    cubes = [pow(x, 3, modulus) for x in range(modulus)]
    masks = [0]*modulus
    for d in range(modulus):
        pair_sums = {(cubes[x]+cubes[(sign*d-x) % modulus]) % modulus
                     for x in range(modulus) for sign in (-1, 1)}
        for a in pair_sums:
            for z in set(cubes):
                masks[(a+z) % modulus] |= 1 << d
    return tuple(masks)


LOCAL_MASKS = local_masks(27)
EMPTY_INT64 = np.empty(0, dtype=np.int64)


def local_admissible(n, d):
    return bool(LOCAL_MASKS[n % 27] & (1 << (d % 27)))


class SegmentedFactorization:
    """Per-worker bounded cache of exact factorizations and CRT plans.

    Factor aligned consecutive intervals once, then reuse their plans across
    targets and jobs. Only a small, lazily grown prime sieve is needed.
    All segment arithmetic uses Python integers, including very large d.
    """

    def __init__(self, spf_limit, segment_size=SEGMENT_SIZE,
                 cache_size=SEGMENT_CACHE_SIZE, root_solver=prime_power_cube_roots):
        self.root_solver = root_solver
        self.prime_ceiling = min(spf_limit, MAX_PRIME_SIEVE)
        self.prime_limit = 1
        self.primes = ()
        self.segment_size = segment_size
        self.get_segment = lru_cache(maxsize=cache_size)(self._factor_segment)
        self.get_large_plan = lru_cache(maxsize=segment_size*cache_size)(
            self._factor_single)

    def _ensure_primes(self, required):
        target = min(required, self.prime_ceiling)
        if target <= self.prime_limit:
            return
        limit = min(self.prime_ceiling, max(target, 32, 2*self.prime_limit))
        spf = spf_sieve(limit)
        self.primes = tuple(map(int, np.flatnonzero(
            spf[2:] == np.arange(2, limit+1, dtype=np.int32)) + 2))
        self.prime_limit = limit

    def _factor_segment(self, start):
        end = start + self.segment_size - 1
        required = math.isqrt(end)
        self._ensure_primes(required)
        remaining = list(range(start, end+1))
        factors = [[] for _ in remaining]
        for p in self.primes:
            if p*p > end:
                break
            for i in range((-start) % p, self.segment_size, p):
                value = remaining[i]
                exponent = 0
                while value % p == 0:
                    value //= p
                    exponent += 1
                if exponent:
                    factors[i].append((p, exponent))
                    remaining[i] = value
        plans = []
        for known, residual in zip(factors, remaining):
            if residual > 1:
                if self.prime_limit >= required or residual <= self.prime_limit**2:
                    # No untested prime can divide a composite this small.
                    known.append((residual, 1))
                else:
                    # The bounded sieve may not reach sqrt(end). Factor the
                    # residual exactly; never assume that it is prime.
                    known.extend(sorted(factor_large_modulus(residual)))
            plans.append(crt_plan(known))
        return tuple(plans)

    @staticmethod
    def _factor_single(d):
        return crt_plan(sorted(factor_large_modulus(d)))

    def plan(self, d):
        if d < 1:
            raise ValueError('The modulus must be positive')
        offset = (d-1) % self.segment_size
        start = d-offset
        if start+self.segment_size-1 > MAX_PRIME_SIEVE**2:
            # At extreme bounds, avoid eagerly factoring many potentially
            # difficult neighbors before the requested modulus is searched.
            return self.get_large_plan(d)
        return self.get_segment(start)[offset]

    def roots(self, n, d):
        return cube_roots_from_plan(n, self.plan(d), self.root_solver)


@njit(cache=True, nogil=True)
def search_d_numba(n, d, zlo, zhi, roots):
    """Fast int64 path, called only when the bounds are safe."""
    for i in range(len(roots)):
        r = roots[i]
        z0 = zlo + (r - zlo) % d
        for z in range(z0, zhi + 1, d):
            s3 = n - z*z*z
            if s3 == 0:
                continue
            # d divides s3 because of the chosen residue class.
            v = 4*(abs(s3)//d) - d*d
            if v < 0 or v % 3:
                continue
            q = v//3
            if not (QR64[q % 64] and QR63[q % 63] and QR65[q % 65]):
                continue
            t = int(math.sqrt(q))
            # sqrt is approximate; the final check uses integer arithmetic.
            while (t+1)*(t+1) <= q:
                t += 1
            while t*t > q:
                t -= 1
            if t*t != q:
                continue
            s = d if s3 > 0 else -d
            if (s+t) % 2:
                continue
            return True, (s+t)//2, (s-t)//2, z
    return False, 0, 0, 0


@njit(cache=True, nogil=True)
def large_integer_sieve(w, delta1, delta2, delta3, d2, parity, sign, count):
    """Sieve for z=z0+k*d. All modular arguments fit in int64.

    w = (n-z**3)/d mod L; successive differences are finite differences
    of a cubic polynomial. Returns candidate indices, NEVER final solutions.
    """
    hits = np.empty(count, dtype=np.int64)
    used = 0
    for k in range(count):
        # v = 4*abs((n-z**3)/d)-d**2. The sign is constant within this batch.
        v = (4*sign*w-d2) % L
        if v % 3 == 0:
            q = v//3
            if (q % 4 == parity and QR64[q % 64] and QR63[q % 63]
                    and QR65[q % 65] and QR11[q % 11] and QR17[q % 17]
                    and QR19[q % 19] and QR23[q % 23] and QR31[q % 31]):
                hits[used] = k
                used += 1
        # All residues are in [0,L); addition never overflows int64.
        w += delta1
        if w >= L:
            w -= L
        delta1 += delta2
        if delta1 >= L:
            delta1 -= L
        delta2 += delta3
        if delta2 >= L:
            delta2 -= L
    return hits[:used]


def floor_cube_root(n):
    """Exact floor(cbrt(n)), including negative and arbitrarily large integers."""
    if n < 0:
        t = floor_cube_root(-n)
        return -t if t**3 == -n else -t-1
    if n < 2:
        return n
    lo, hi = 0, 1 << ((n.bit_length()+2)//3)
    while lo < hi:
        mid = (lo+hi+1)//2
        if mid**3 <= n:
            lo = mid
        else:
            hi = mid-1
    return lo


def sieve_parameters(n, d, z0):
    # Use Python integers once per batch; do not pass large z or d to Numba.
    w, rem = divmod(n-z0**3, d)
    if rem:
        raise ArithmeticError('Invalid residue class')
    # Finite differences of the polynomial w(k)=(n-(z0+k*d)**3)/d.
    zr, dr = z0 % L, d % L
    return (w % L, (-3*zr*zr-3*zr*dr-dr*dr) % L,
            (-6*zr*dr-6*dr*dr) % L, (-6*dr*dr) % L,
            (dr*dr) % L, d % 2)


def search_d_hybrid(n, d, zlo, zhi, r, cube_root, stop=None):
    """Arbitrary precision: Numba tests residues; Python checks only candidates.

    Preserves full coverage of the class z == r (mod d). In each interval,
    the sign of n-z**3 is constant. For d>0, n-z**3=0 yields no solution.
    """
    # Necessary condition |n-z**3| >= ceil(d**3/4) from nonnegative v.
    threshold = (d**3+3)//4
    # Exact root bounds, without floating-point arithmetic or overflow.
    # For small d, the threshold sometimes leaves the interval unchanged.
    pos_hi = min(zhi, cube_root)
    neg_lo = max(zlo, cube_root+1)
    if zlo <= pos_hi and n-pos_hi**3 < threshold:
        pos_hi = min(pos_hi, floor_cube_root(n-threshold))
    if neg_lo <= zhi and neg_lo**3-n < threshold:
        neg_lo = max(neg_lo, -floor_cube_root(-n-threshold))
    for lo, hi, sign in ((zlo, pos_hi, 1), (neg_lo, zhi, -1)):
        if lo > hi:
            continue
        first = lo + (r-lo) % d
        for z0 in range(first, hi+1, d*CANDIDATE_BATCH_SIZE):
            if stop is not None and stop.is_set():
                return False,0,0,0
            count = min(CANDIDATE_BATCH_SIZE, (hi-z0)//d+1)
            if count <= 0:
                continue
            hits = large_integer_sieve(*sieve_parameters(n,d,z0),sign,count)
            for k in hits:
                z = z0+int(k)*d
                s3 = n-z**3
                if not s3:
                    continue
                v = 4*(abs(s3)//d)-d*d
                if v < 0 or v % 3:
                    continue
                q = v//3
                t = math.isqrt(q)
                s = d if s3 > 0 else -d
                if t*t == q and (s+t) % 2 == 0:
                    return True,(s+t)//2,(s-t)//2,z
    return False,0,0,0


@njit(cache=True, nogil=True, inline='always')
def mul_residue_by_k(a, k):
    """a in [0,L), |k| <= 100000001. Split k to avoid int64 overflow."""
    if -4_000_000 <= k <= 4_000_000:
        return (a*k) % L
    # Base 1024: both products are < L*100000, far below int64 max.
    return (((a*(k//1024)) % L)*1024 + a*(k % 1024)) % L


@njit(cache=True, nogil=True)
def compiled_hybrid_candidates(n, d, zmin, zmax, roots, cube_root, capacity, initial_w):
    """Screen short progressions in one call per (n,d), in original order.

    Preconditions: 1 <= d <= 1e8, |n| <= 1e12, 0 <= zmin <= zmax <= 1e8,
    canonical cube roots, and capacity >= candidate count. For d > 2e6,
    initial_w contains exact Python-computed quotient residues. All later
    cubes are evaluated through residues of
    the quotient polynomial, not by cubing z. Exact Python verifies hits.
    """
    hits = np.empty(capacity, dtype=np.int64)
    used = 0
    d2 = d*d
    delta3 = (-6*d2) % L
    parity = d % 2
    for i in range(len(roots)):
        r = roots[i]
        w0 = ((n-r*r*r)//d) % L if d <= DIRECT_CUBE_LIMIT else initial_w[i]
        c1 = (-3*r*r) % L
        c2 = (-3*r*d) % L
        c3 = (-d2) % L
        for interval in range(1 if zmin == 0 else 2):
            lo = -zmax if interval == 0 else zmin
            hi = (zmax if zmin == 0 else -zmin) if interval == 0 else zmax
            z = lo + (r-lo) % d
            if z > hi:
                continue
            k = (z-r)//d
            w = (mul_residue_by_k((mul_residue_by_k((mul_residue_by_k(c3,k)+c2) % L,k)+c1) % L,k)+w0) % L
            delta1 = (-3*z*z-3*z*d-d2) % L
            delta2 = (-6*z*d-6*d2) % L
            while z <= hi:
                sign = 1 if z <= cube_root else -1
                v = (4*sign*w-d2) % L
                if v % 3 == 0:
                    q = v//3
                    if (q % 4 == parity and QR64[q % 64] and QR63[q % 63]
                            and QR65[q % 65] and QR11[q % 11] and QR17[q % 17]
                            and QR19[q % 19] and QR23[q % 23] and QR31[q % 31]):
                        hits[used] = z
                        used += 1
                w += delta1
                if w >= L:
                    w -= L
                delta1 += delta2
                if delta1 >= L:
                    delta1 -= L
                delta2 += delta3
                if delta2 >= L:
                    delta2 -= L
                z += d
    return hits[:used]


def verify_candidate(n, d, z):
    """Reconstruct one candidate using only exact Python integers."""
    a = n-z**3
    if not a:
        return None
    quotient, remainder = divmod(abs(a), d)
    v = 4*quotient-d*d
    if remainder or v < 0 or v % 3:
        return None
    q = v//3
    t = math.isqrt(q)
    s = d if a > 0 else -d
    if t*t != q or (s+t) % 2:
        return None
    xyz = ((s+t)//2, (s-t)//2, z)
    if sum(value**3 for value in xyz) != n:
        raise ArithmeticError(f'Invalid result: {n}, {xyz}')
    return xyz


def is_int64_safe(n, dmax, zmax):
    return 4*(abs(n)+zmax**3)+dmax**2 <= 2**63-1


def coverage_bounds(D,Z,N):
    """(B_full, B_xy, B_total), computed using exact integer arithmetic.

    N >= |n|, D>=1, Z>=0; for d=0 the report concerns only
    the existence of a representation, not enumeration of all triples.
    B_full is a guaranteed lower bound on complete coverage, not always tight.
    B_xy bounds all reconstructed x and y values for d>=1.
    """
    if D < 1 or Z < 0 or N < 1:
        raise ValueError('Invalid coverage report bounds')
    # For small D, use a safe guarantee without relying on the equation.
    if D < 2*floor_cube_root(N):
        B = min(D//2,Z)
    else:
        # If the two largest components have the same sign, |x|^3<=N,
        # so d <= 2*floor(cbrt(N)) <= D. For opposite signs
        # and d>=D+1, |x|^3-2*(|x|-D-1)^3 <= |n|.
        # F first increases, then decreases; F(D+1)>N, so search for the threshold.
        lo,hi = min(D,Z),Z
        while lo < hi:
            mid = (lo+hi+1)//2
            if mid <= D or mid**3-2*(mid-D-1)**3 > N:
                lo = mid
            else:
                hi = mid-1
        B = lo
    # For d>=1, A=|n-z^3| >= 3*X^2-3*X+1 where X=max(|x|,|y|).
    # This bound also covers components of the same sign.
    A = N+Z**3
    Bxy = (3+math.isqrt(12*A-3))//6
    return B,Bxy,max(Z,Bxy)


def report_coverage(D,Z,N,label):
    if D < 1 or Z < 0:
        print(f'[COVERAGE: {label}] No common completed rectangle.',flush=True)
        return
    B, Bxy, Btotal = coverage_bounds(D,Z,N)
    print(f'[COVERAGE: {label}] D={D:,}, Z={Z:,}, |n|<={N:,}',flush=True)
    print(f'  Complete coverage for existence: max(|x|,|y|,|z|) <= {B:,}',flush=True)
    print(f'  Upper bound on reconstructed |x|,|y| (d>=1): {Bxy:,}',flush=True)
    print(f'  Upper bound on any component (d>=1): {Btotal:,}',flush=True)
    print('  The upper bound does not imply complete coverage up to that value.',flush=True)


def report_common_coverage(state,unresolved,label):
    if not unresolved:
        print(f'[COVERAGE: {label}] All admissible integers have representations.',flush=True)
        return
    # Previous rectangles are complete. Omit partial strips from the report
    # to avoid overstating coverage; they are still retained in checkpoints.
    records = [state['numbers'][str(n)] for n in unresolved]
    D = min(r['d'] for r in records)
    Z = min(r['z'] for r in records)
    report_coverage(D,Z,max(unresolved),label)


def load_csv(path):
    solutions = {}
    if not path.exists() or path.stat().st_size == 0:
        return solutions, False
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ['n', 'x', 'y', 'z']:
            raise ValueError(f'Invalid header in {path}')
        for row in reader:
            try:
                n, x, y, z = (int(row[k]) for k in ('n','x','y','z'))
                if x**3+y**3+z**3 != n:
                    raise ValueError('Incorrect sum of cubes')
            except (ValueError, KeyError, TypeError) as e:
                raise ValueError(f'Invalid CSV row: {row}. Correct the file before resuming.') from e
            solutions[n] = (x,y,z)
    return solutions, True


def write_atomic(path, text):
    tmp = path.with_suffix(path.suffix + '.tmp')
    for i in range(10):
        try:
            with tmp.open('w', encoding='utf-8') as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            return True
        except PermissionError:
            time.sleep(0.1*(i+1))
    print(f'WARNING: Windows is locking {path.name}. The previous saved file remains unchanged.')
    return False


def exact_cube_root(n, zmax):
    # For d=0, x=-y and n=z**3; (0,0,z) is sufficient.
    lo, hi = 0, min(n, zmax)
    while lo <= hi:
        m = (lo+hi)//2
        if m**3 == n:
            return m
        if m**3 < n:
            lo = m+1
        else:
            hi = m-1
    return None



def z_intervals(zmin, zmax):
    """Disjoint z intervals satisfying zmin <= |z| <= zmax."""
    if zmin > zmax:
        return ()
    if zmin == 0:
        return ((-zmax, zmax),)
    return ((-zmax, -zmin), (zmin, zmax))


def init_worker(stop, spf_limit, factorization, cube_roots="specialized", engine="optimized"):
    global SPF, STOP, FACTORIZATION, ROOT_SOLVER, ENGINE
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    STOP = stop
    ENGINE = engine
    ROOT_SOLVER = prime_power_cube_roots if cube_roots == "specialized" else reference_cube_roots
    if factorization == 'legacy':
        SPF = spf_sieve(spf_limit)
        FACTORIZATION = None
    else:
        SPF = None
        FACTORIZATION = SegmentedFactorization(spf_limit, root_solver=ROOT_SOLVER)



def search_modulus(n, d, zmin, zmax, roots, use_fast_path, cube_root):
    """Search one modulus; optimized short hybrid calls have an exact fallback."""
    if not roots:
        return None
    progression_bound = 2*((zmax-zmin)//d+1)+2
    capacity = len(roots)*progression_bound
    if (ENGINE == 'optimized' and not use_fast_path and d <= COMPILED_D_LIMIT
            and zmax <= COMPILED_Z_LIMIT and abs(n) <= COMPILED_N_LIMIT
            and progression_bound <= MAX_SHORT_PROGRESSION
            and capacity <= CANDIDATE_BATCH_SIZE):
        initial_w = (EMPTY_INT64 if d <= DIRECT_CUBE_LIMIT else
                     np.asarray([((n-r**3)//d) % L for r in roots], dtype=np.int64))
        hits = compiled_hybrid_candidates(n, d, zmin, zmax,
                                           np.asarray(roots, dtype=np.int64),
                                           cube_root, capacity, initial_w)
        for z in hits:
            xyz = verify_candidate(n, d, int(z))
            if xyz is not None:
                return xyz
        return None
    # Usually the entire interval is small; a single compiled pass
    # eliminates allocations and Numba calls for individual roots.
    if use_fast_path and capacity <= CANDIDATE_BATCH_SIZE:
        rr = np.asarray(roots,dtype=np.int64)
        for lo,hi in z_intervals(zmin,zmax):
            ok,x,y,z = search_d_numba(n,d,lo,hi,rr)
            if ok:
                xyz = tuple(map(int,(x,y,z)))
                if sum(t**3 for t in xyz)!=n:
                    raise ArithmeticError(f'Invalid result: {n}, {xyz}')
                return xyz
        return None
    for r in roots:
        rr = np.array([r], dtype=np.int64) if use_fast_path else None
        for lo, hi in z_intervals(zmin, zmax):
            if not use_fast_path:
                ok,x,y,z = search_d_hybrid(n,d,lo,hi,r,cube_root,STOP)
                if STOP.is_set():
                    return None
                if ok:
                    xyz = tuple(map(int,(x,y,z)))
                    if sum(t**3 for t in xyz)!=n:
                        raise ArithmeticError(f'Invalid result: {n}, {xyz}')
                    return xyz
                continue
            # Split long progressions into batches to respond to Ctrl+C.
            first = lo + (r-lo) % d
            for left in range(first, hi+1, d*CANDIDATE_BATCH_SIZE):
                if STOP.is_set():
                    return None
                right = min(hi, left+d*(CANDIDATE_BATCH_SIZE-1))
                ok, x, y, z = search_d_numba(n, d, left, right, rr)
                if ok:
                    xyz = tuple(map(int, (x, y, z)))
                    if sum(t**3 for t in xyz) != n:
                        raise ArithmeticError(f'Invalid result: {n}, {xyz}')
                    return xyz

    return None


def previous_worker(job):
    n, phase, a, b, zmin, zmax = job
    use_fast_path = is_int64_safe(n, b, zmax)
    cube_root = floor_cube_root(n) if not use_fast_path else 0
    for d in range(a, b+1):
        if STOP.is_set():
            return job, None, False
        roots = (modular_cube_roots(n, d, SPF, ROOT_SOLVER) if FACTORIZATION is None
                 else FACTORIZATION.roots(n, d))
        if not roots:
            continue
        # Usually the entire interval is small; a single compiled pass
        # eliminates allocations and Numba calls for individual roots.
        if use_fast_path and len(roots)*(2*((zmax-zmin)//d+1)+2) <= CANDIDATE_BATCH_SIZE:
            rr = np.asarray(roots,dtype=np.int64)
            for lo,hi in z_intervals(zmin,zmax):
                ok,x,y,z = search_d_numba(n,d,lo,hi,rr)
                if ok:
                    xyz = tuple(map(int,(x,y,z)))
                    if sum(t**3 for t in xyz)!=n:
                        raise ArithmeticError(f'Invalid result: {n}, {xyz}')
                    return job,xyz,True
            continue
        for r in roots:
            rr = np.array([r], dtype=np.int64) if use_fast_path else None
            for lo, hi in z_intervals(zmin, zmax):
                if not use_fast_path:
                    ok,x,y,z = search_d_hybrid(n,d,lo,hi,r,cube_root,STOP)
                    if STOP.is_set():
                        return job,None,False
                    if ok:
                        xyz = tuple(map(int,(x,y,z)))
                        if sum(t**3 for t in xyz)!=n:
                            raise ArithmeticError(f'Invalid result: {n}, {xyz}')
                        return job,xyz,True
                    continue
                # Split long progressions into batches to respond to Ctrl+C.
                first = lo + (r-lo) % d
                for left in range(first, hi+1, d*CANDIDATE_BATCH_SIZE):
                    if STOP.is_set():
                        return job, None, False
                    right = min(hi, left+d*(CANDIDATE_BATCH_SIZE-1))
                    ok, x, y, z = search_d_numba(n, d, left, right, rr)
                    if ok:
                        xyz = tuple(map(int, (x, y, z)))
                        if sum(t**3 for t in xyz) != n:
                            raise ArithmeticError(f'Invalid result: {n}, {xyz}')
                        return job, xyz, True
    return job, None, True


def worker(job):
    return worker_batch((job,))[0]


def worker_batch(jobs):
    """Search matching rectangles d-major, sharing one modulus plan.

    Return each original block result in submission order, even if the
    calculations were interleaved. Incomplete blocks never advance coverage.
    """
    if ENGINE == "previous":
        return [previous_worker(job) for job in jobs]
    results = []
    for _, group in groupby(jobs, key=lambda j: j[1:]):
        group = list(group)
        _, phase, a, b, zmin, zmax = group[0]
        active = {i: (job, is_int64_safe(job[0], b, zmax), floor_cube_root(job[0]))
                  for i, job in enumerate(group)}
        completed = {}
        for d in range(a, b+1):
            if not active or STOP.is_set():
                break
            plan = None
            for i, (job, fast, cube_root) in list(active.items()):
                if STOP.is_set():
                    break
                n = job[0]
                if ENGINE == 'optimized' and not local_admissible(n, d):
                    continue
                if FACTORIZATION is None:
                    roots = modular_cube_roots(n, d, SPF, ROOT_SOLVER)
                    if d % 3 == 0:
                        roots = [r for r in roots if pow(r, 3, 3*d) == n % (3*d)]
                else:
                    if plan is None:
                        plan = FACTORIZATION.plan(d)
                    roots = optimized_roots_from_plan(n, plan, ROOT_SOLVER, search_filter=True)
                if not roots:
                    continue
                xyz = search_modulus(n, d, zmin, zmax, roots, fast, cube_root)
                if STOP.is_set():
                    break
                if xyz is not None:
                    completed[i] = (job, xyz, True)
                    del active[i]
        for i, (job, _, _) in active.items():
            completed[i] = (job, None, not STOP.is_set())
        results.extend(completed[i] for i in range(len(group)))
    return results


def empty_record():
    return {'d': 0, 'z': -1, 'a': 0, 'b': 0}


def load_state(path, old_path, csv_ok):
    state = {'version': 2, 'last': None, 'target': None, 'scope': None, 'numbers': {}}
    if not csv_ok:
        if path.exists() or old_path.exists():
            print('No valid CSV: ignoring the previous state.')
        return state
    if path.exists():
        try:
            state = json.loads(path.read_text(encoding='utf-8'))
            if state['version'] != 2 or not isinstance(state['numbers'], dict):
                raise ValueError('Unknown format')
            for k in ('last', 'target'):
                t = state[k]
                if t is not None and (len(t) != 2 or not all(type(v) is int for v in t) or t[0]<1 or t[1]<0):
                    raise ValueError('Invalid bounds')
            for key, r in state['numbers'].items():
                if int(key) < 1 or any(type(r[k]) is not int for k in ('d','z','a','b')):
                    raise ValueError('Invalid record')
                d,z,a,b = (r[k] for k in ('d','z','a','b'))
                if d < 0 or z < -1 or (d>0 and z<0) or not (a>=d and 0<=b<=d):
                    raise ValueError('Invalid progress')
                if state['target'] is None:
                    if a!=d or b!=0:
                        raise ValueError('Invalid stage state')
                elif a>state['target'][0] or z>state['target'][1]:
                    raise ValueError('Invalid stage state')
            return state
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:
            raise ValueError(f'Cannot read {path}. Keep a backup; delete the file only if you intend to repeat the computations.') from e
    if old_path.exists():
        try:
            old = json.loads(old_path.read_text(encoding='utf-8'))
            if old['version'] != 1 or type(old['zmax']) is not int or old['zmax']<0:
                raise ValueError('Unknown format')
            z = old['zmax']
            for n,d in old['done'].items():
                if int(n)<1 or type(d) is not int or d<0:
                    raise ValueError('Invalid record')
                if d:
                    state['numbers'][str(int(n))] = {'d':d, 'z':z, 'a':d, 'b':0}
            print(f'Imported legacy state for {len(state["numbers"])} integers (Z={z:,}).')
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:
            raise ValueError(f'Cannot import {old_path}.') from e
    return state


def choose_target(state, args):
    # Include all records, even those outside the current range of n.
    # This prevents coverage bounds from decreasing when the range changes.
    max_d = max((r['d'] for r in state['numbers'].values()), default=0)
    max_z = max((r['z'] for r in state['numbers'].values()), default=-1)
    last = state['last']
    if last is None:
        d,z = max(args.d_max,max_d), max(args.z_max,max_z)
    else:
        d = max(args.d_max,max_d,last[0]*args.growth)
        z = max(args.z_max,max_z,max(1,last[1])*args.z_growth)
    if args.d_limit is not None:
        d = min(d, args.d_limit)
    if args.z_limit is not None:
        z = min(z, args.z_limit)
    if d < max_d or z < max_z:
        raise ValueError('The limit is smaller than the saved search region. Use a separate directory or increase the limit.')
    if getattr(args, 'stage_policy', 'fixed') == 'coverage':
        # Preserve the fixed stage's complete-height guarantee for every positive n.
        # N=1 gives a conservative upper envelope for the reported bounds.
        z = max(max_z, min(z, args.z_max), coverage_bounds(d, z, 1)[0])
    return [d,z]


def stage_complete(r, D, Z):
    return r['a'] >= D and (Z <= r['z'] or r['b'] >= r['d'])


def jobs_for_stage(state, unresolved, D, Z, block):
    # Snapshot the progress markers so the generator is independent of checkpoint updates.
    snapshot = {n: dict(state['numbers'][str(n)]) for n in sorted(unresolved)}
    # A: new d, all z. B: old d, only new |z|.
    for phase in ('a','b'):
        if phase == 'a':
            ranges = {n:(r['a']+1,D,0,Z) for n,r in snapshot.items()}
        else:
            ranges = {n:(r['b']+1,r['d'],r['z']+1,Z)
                      for n,r in snapshot.items() if r['z'] < Z}
        ranges = {n:t for n,t in ranges.items() if t[0]<=t[1] and t[2]<=t[3]}
        if not ranges:
            continue
        first = min(t[0] for t in ranges.values())
        last = max(t[1] for t in ranges.values())
        for left in range(first,last+1,block):
            right = left+block-1
            for n,(a,b,zmin,zmax) in ranges.items():
                if n not in unresolved:
                    continue
                lo,hi = max(left,a),min(right,b)
                if lo <= hi:
                    yield n,phase,lo,hi,zmin,zmax


def migrate_legacy_filenames(folder):
    """Rename files from earlier releases without overwriting existing files."""
    # The original filenames are retained only as compatibility aliases.
    legacy_names = (
        ('rozwiazania.csv', 'solutions.csv'),
        ('postep_bs_auto.json', 'progress_bs_auto.json'),
        ('postep_bs.json', 'progress_bs.json'),
        ('nierozwiazane.txt', 'unresolved.txt'),
    )
    renames = [(folder / old, folder / new) for old, new in legacy_names
               if (folder / old).exists()]
    # Check every destination before renaming anything.
    for old_path, new_path in renames:
        if new_path.exists():
            raise FileExistsError(
                f'Both {old_path.name} and {new_path.name} exist. '
                'Back up and reconcile these files before running the search.'
            )
    for old_path, new_path in renames:
        old_path.rename(new_path)
        print(f'Migrated {old_path.name} -> {new_path.name}', flush=True)


def main(args):
    if args.z_growth is None:
        args.z_growth = args.growth
    if not (1<=args.n_min<=args.n_max and args.d_max>=1 and args.z_max>=0
            and args.growth>=1 and args.z_growth>=1 and args.workers>=1 and args.block>=1
            and 1<=args.spf_limit<=2**31-1 and args.checkpoint_blocks>=1 and args.target_batch>=1
            and (args.stages is None or args.stages>=1)
            and (args.d_limit is None or args.d_limit>=1)
            and (args.z_limit is None or args.z_limit>=0)):
        raise ValueError('Invalid configuration.')
    workers = min(args.workers,61) if os.name=='nt' else args.workers
    folder = args.directory.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    migrate_legacy_filenames(folder)
    csv_path = folder/'solutions.csv'
    state_path = folder/'progress_bs_auto.json'
    old_path = folder/'progress_bs.json'
    missing_path = folder/'unresolved.txt'
    solutions,csv_ok = load_csv(csv_path)
    state = load_state(state_path, old_path, csv_ok)
    targets = {n for n in range(args.n_min,args.n_max+1) if n%9 not in (4,5)}
    unresolved = targets-solutions.keys()
    # Solved integers no longer require search state.
    if state['target'] is not None and state.get('scope') != [args.n_min,args.n_max]:
        raise ValueError('The active stage has a different range of n. Complete it using the previous range or use a separate directory.')
    for n in solutions:
        state['numbers'].pop(str(n),None)
    for n in unresolved:
        state['numbers'].setdefault(str(n),empty_record())
    new_solutions = 0
    start = time.perf_counter()
    stages = 0
    blocks = 0
    print(f'Range n={args.n_min}..{args.n_max}; workers={workers}; known={len(targets)-len(unresolved)}/{len(targets)}',flush=True)
    if args.factorization == 'segmented':
        print(f'Factorization: segmented, {SEGMENT_SIZE:,} moduli per segment, '
              f'{SEGMENT_CACHE_SIZE} cached segments per worker, '
              f'prime sieve ceiling={min(args.spf_limit, MAX_PRIME_SIEVE):,}', flush=True)
    else:
        print(f'Factorization: legacy, SPF limit={args.spf_limit:,} per worker', flush=True)
    print(f"Cube roots: {args.cube_roots}; engine: {args.engine}; target batch: {args.target_batch}; stage policy: {args.stage_policy}", flush=True)
    report_common_coverage(state,unresolved,"START / COMPLETED")
    if csv_ok:
        with csv_path.open('rb') as r:
            r.seek(-1,os.SEEK_END)
            separator = r.read(1) not in (b'\n',b'\r')
    else:
        separator = False
    ctx = mp.get_context('spawn')
    stop = ctx.Event()
    pool = None
    pending = deque()
    with csv_path.open('a',encoding='utf-8',newline='') as f:
        writer = csv.writer(f)
        if not csv_ok:
            writer.writerow(['n','x','y','z'])
        elif separator:
            f.write('\n')
        f.flush()

        def add_solution(n,xyz):
            nonlocal new_solutions
            if n not in unresolved:
                return
            if sum(t**3 for t in xyz)!=n:
                raise ArithmeticError('Invalid representation')
            writer.writerow([n,*xyz])
            f.flush()
            solutions[n]=xyz
            unresolved.remove(n)
            state['numbers'].pop(str(n),None)
            new_solutions+=1
            print(f'[NEW SOLUTION] {n} = ({xyz[0]})^3 + ({xyz[1]})^3 + ({xyz[2]})^3',flush=True)

        def checkpoint():
            # Persist the CSV before the state so a crash cannot skip a result.
            f.flush()
            os.fsync(f.fileno())
            ok=write_atomic(state_path,json.dumps(state,separators=(',',':')))
            write_atomic(missing_path,''.join(f'{n}\n' for n in sorted(unresolved)))
            return ok

        try:
            while unresolved and (args.stages is None or stages<args.stages):
                if state['target'] is None:
                    target=choose_target(state,args)
                    # Stop if the limit has been reached and all current integers have been searched.
                    if all(state['numbers'][str(n)]['d']>=target[0] and
                           state['numbers'][str(n)]['z']>=target[1] for n in unresolved):
                        print('Configured bounds reached.',flush=True)
                        break
                    state['scope']=[args.n_min,args.n_max]
                    state['target']=target
                    checkpoint()
                D,Z=state['target']
                # Resuming the previous stage takes precedence over new limits.
                if ((args.d_limit is not None and D>args.d_limit) or
                    (args.z_limit is not None and Z>args.z_limit)):
                    print('The saved active stage exceeds the new limit. Increase the limit to complete it.',flush=True)
                    break
                stage_start=time.perf_counter()
                stage_new=new_solutions
                stage_blocks=0
                print(f'\n[STAGE {stages+1}] D={D:,}, Z={Z:,}, Z/D~{Z//D:,}, unresolved={len(unresolved):,}',flush=True)
                print('int64/Numba mode' if is_int64_safe(args.n_max,D,Z) else 'Large bounds: Numba modular sieve + exact Python integer verification',flush=True)
                for n in sorted(unresolved):
                    z=exact_cube_root(n,Z)
                    if z is not None:
                        add_solution(n,(0,0,z))
                it=iter(jobs_for_stage(state,unresolved,D,Z,args.block))
                batch_size = min(args.target_batch, max(1, (len(unresolved)+workers-1)//workers)) if args.engine == "optimized" else 1
                def next_batch():
                    return tuple(islice(it, batch_size))
                first=next_batch()
                if first:
                    if pool is None:
                        spf_sieve(2)
                        search_d_numba(1,1,-1,1,np.array([0],dtype=np.int64))
                        large_integer_sieve(0,0,0,0,0,0,1,1)
                        if args.engine == "optimized":
                            compiled_hybrid_candidates(1,1,0,1,np.array([0],dtype=np.int64),1,4,EMPTY_INT64)
                            compose_crt_int64(np.array([0],dtype=np.int64),np.array([0],dtype=np.int64),1,1,2)
                        pool=ProcessPoolExecutor(max_workers=workers,mp_context=ctx,
                                                 initializer=init_worker,initargs=(stop,args.spf_limit,args.factorization,args.cube_roots,args.engine))
                    pending.append(pool.submit(worker_batch,first))
                    for _ in range(2*workers-1):
                        batch=next_batch()
                        if not batch: break
                        pending.append(pool.submit(worker_batch,batch))
                    last_save=time.monotonic()
                    while pending:
                        # Submission-order results ensure contiguous checkpoints for each strip.
                        results=pending[0].result()
                        pending.popleft()
                        for job,xyz,complete in results:
                            n,phase,a,b,_,_=job
                            if not complete:
                                raise RuntimeError('Incomplete block outside the shutdown procedure.')
                            if n in unresolved:
                                if xyz is not None:
                                    add_solution(n,xyz)
                                else:
                                    r=state['numbers'][str(n)]
                                    if a!=r[phase]+1:
                                        raise RuntimeError(f'Checkpoint gap: n={n}, region={phase}, d={a}')
                                    r[phase]=b
                            blocks+=1
                            stage_blocks+=1
                            if blocks%args.checkpoint_blocks==0 or time.monotonic()-last_save>=10:
                                checkpoint()
                                last_save=time.monotonic()
                                print(f'[PROGRESS] blocks={stage_blocks:,}, new={new_solutions-stage_new:,}, unresolved={len(unresolved):,}, stage time={time.perf_counter()-stage_start:.1f}s',flush=True)
                        batch=next_batch()
                        if batch:
                            pending.append(pool.submit(worker_batch,batch))
                for n in unresolved:
                    if not stage_complete(state['numbers'][str(n)],D,Z):
                        raise RuntimeError(f'Incomplete stage for n={n}')
                # Other n may remain in an earlier stage after the range changes.
                # Discarding partial progress markers could repeat work,
                # so range changes during an active stage are handled by the range check.
                for key,r in state['numbers'].items():
                    if stage_complete(r,D,Z):
                        r.update(d=D,z=Z,a=D,b=0)
                    else:
                        # Keep the previous complete rectangle. During normal operation
                        # (with the same range of n), this branch is never needed.
                        r.update(a=r['d'],b=0)
                state['last']=[D,Z]
                state['target']=None
                state['scope']=None
                stages+=1
                checkpoint()
                sec=time.perf_counter()-stage_start
                print(f'[COMPLETED] D={D:,}, Z={Z:,}; new={new_solutions-stage_new:,}; time={sec:.1f}s',flush=True)
                report_common_coverage(state,unresolved,'COMPLETED STAGE')
        except KeyboardInterrupt:
            print('\nCtrl+C: saving completed blocks. Incomplete or unreceived blocks will be repeated.',flush=True)
        finally:
            stop.set()
            for fut in pending:
                fut.cancel()
            try:
                checkpoint()
            finally:
                if pool is not None:
                    pool.shutdown(wait=True,cancel_futures=True)
    print(f'\nSolved: {len(targets)-len(unresolved)}/{len(targets)}; new: {new_solutions}; unresolved: {len(unresolved)}')
    print(f'Stages completed in this run: {stages}; time: {time.perf_counter()-start:.1f}s')
    report_common_coverage(state,unresolved,'SUMMARY')
    print(f'Solutions: {csv_path}\nState: {state_path}')


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--n-min',type=int,default=N_MIN)
    p.add_argument('--n-max',type=int,default=N_MAX)
    p.add_argument('--d-max',type=int,default=D_MAX,help='Initial/minimum stage D')
    p.add_argument('--z-max',type=int,default=Z_MAX,help='Initial/minimum stage Z')
    p.add_argument('--growth',type=int,default=GROWTH_FACTOR,help='D growth factor (>=1)')
    p.add_argument('--z-growth',type=int,default=None,help='Z growth factor; defaults to the D growth factor')
    p.add_argument('--stages',type=int,default=None,help='Number of stages in this run; unlimited by default')
    p.add_argument('--d-limit',type=int,default=None,help='Hard limit on D')
    p.add_argument('--z-limit',type=int,default=None,help='Hard limit on Z')
    p.add_argument('--workers',type=int,default=DEFAULT_WORKERS)
    p.add_argument('--block',type=int,default=D_BLOCK_SIZE)
    p.add_argument('--factorization', choices=('segmented', 'legacy'), default='segmented',
                   help='Cached segmented factorization (default) or original SPF backend')
    p.add_argument('--cube-roots', choices=('specialized', 'reference'), default='specialized',
                   help='Exact specialized cube roots (default) or previous SymPy-based solver')
    p.add_argument('--engine', choices=('optimized','previous'), default='optimized',
                   help='Batched search and compiled hybrid screening, or previous single-target algorithms')
    p.add_argument('--target-batch', type=int, default=TARGET_BATCH_SIZE,
                   help='Maximum targets grouped per task (default: 8)')
    p.add_argument('--stage-policy', choices=('fixed','coverage'), default='fixed',
                   help='Fixed growth (default), or reduce Z while retaining the complete-height guarantee')
    p.add_argument('--spf-limit',type=int,default=SPF_LIMIT,
                   help='Legacy SPF size; in segmented mode, caps the small prime sieve '
                        'at min(this value, 1000000), with exact residual factorization')
    p.add_argument('--checkpoint-blocks',type=int,default=CHECKPOINT_INTERVAL)
    p.add_argument('--directory',type=Path,default=DEFAULT_DIRECTORY)
    main(p.parse_args())


if __name__=='__main__':
    mp.freeze_support()
    cli()
