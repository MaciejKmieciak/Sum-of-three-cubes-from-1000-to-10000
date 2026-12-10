"""Booker–Sutherland, On a question of Mordell, Definition 3.1 / Lemma 3.2.
Exact local CRT evaluation of all three cubic characters, using modulus 27*n.
No canonical ordering assumption. Zero character is encoded by 3, unity by 0.
"""
from functools import lru_cache
from sympy import factorint, sqrt_mod

@lru_cache(maxsize=16384)
def cube_free_part(n):
    g = 1
    for p, e in factorint(n).items():
        g *= int(p)**(int(e)//3)
    return g, n//g**3

@lru_cache(maxsize=16384)
def prime_data(n):
    if n % 9 not in (3,6) or cube_free_part(n)[0] != 1:
        return None
    factors = []
    for p,e in factorint(n//3).items():
        p,e = int(p),int(e)
        omega = 0
        if p%3 == 1:
            a = 2
            while (omega := pow(a,(p-1)//3,p)) == 1:
                a += 1
        factors.append((p,e,omega))
    return tuple(factors)

def ff_mul(a,b,p):
    x,y = a; u,v = b
    return ((x*u-y*v)%p,(x*v+y*u-y*v)%p)

def ff_pow(a,e,p):
    r = (1,0)
    while e:
        if e&1: r = ff_mul(r,a,p)
        a = ff_mul(a,a,p); e >>= 1
    return r

@lru_cache(maxsize=131072)
def symbol(p,omega,x,y):
    # zeta*x + zeta^2*y = -y + (x-y)*zeta.
    a,b = -y%p,(x-y)%p
    if p%3 == 2:
        r = ff_pow((a,b),(p*p-1)//3,p)
        return {(0,0):3,(1,0):0,(0,1):1,(p-1,p-1):2}[r]
    other = omega*omega%p
    u = pow((a+b*omega)%p,(p-1)//3,p)
    v = pow((a+b*other)%p,(p-1)//3,p)
    if not u or not v: return 3
    return ((0 if u==1 else 1 if u==omega else 2) +
            (0 if v==1 else 1 if v==other else 2))%3

def add_char(a,b):
    return 3 if a==3 or b==3 else (a+b)%3

@lru_cache(maxsize=32768)
def three_options(n243,s,z):
    eps = 1 if n243%9==3 else -1
    if z%3 != eps%3 or s%3 != 2*eps%3: return ()
    out = set()
    for x in range(eps%3,81,3):
        y = (s-x)%81
        if (x**3+y**3+z**3-n243)%243: continue
        out.add(tuple(eps*((b-a)//3)%3 for a,b in ((x,y),(x,z),(y,z))))
    return tuple(sorted(out))

@lru_cache(maxsize=65536)
def prime_options(nmod,p,e,omega,s,z):
    """Possible character triples at p; test existence of lift to p**e."""
    q = p**e
    # F(x)=3s*x^2-3s^2*x+s^3+z^3-n.
    A,B,C = 3*s,-3*s*s,s**3+z**3-nmod
    if p==2 or A%p==0:
        candidates = range(p) if C%p==0 or p==2 else ()
    else:
        disc = (B*B-4*A*C)%p
        roots = sqrt_mod(disc,p,all_roots=True)
        inv = pow(2*A,-1,p)
        candidates = {(int(r)-B)*inv%p for r in roots}
    out = set()
    for x in candidates:
        f = A*x*x+B*x+C
        if f%p: continue
        if e==2 and f%q and (2*A*x+B)%p==0: continue
        y = (s-x)%p; zz=z%p
        chars = tuple(symbol(p,omega,a,b) for a,b in ((x,y),(x,zz),(y,zz)))
        out.add(tuple(3 if c==3 else c*e%3 for c in chars))
        if len(out)==64: break
    return tuple(sorted(out))

def admissible(n,d,z):
    """Full Definition 3.1 on its stated domain; otherwise no restriction.
    x+y is uniquely signed by its residue mod 3. The 3-part of 81*n
    is 243; x,y,z modulo 81 suffice for cubing modulo 243. For each
    p**e | n/3, enumerate possible local characters and combine by CRT.
    """
    factors = prime_data(n)
    if factors is None: return True
    if d%3==0: return False
    eps=1 if n%9==3 else -1
    s = -eps*(1 if d%3==1 else -1)*d
    # Actual sum sign, not just its residue; necessary for noncanonical search.
    if (n-z**3)*s <= 0: return False
    options = three_options(n%243,s%81,z%81)
    if not options: return False
    for p,e,omega in factors:
        q=p**e
        local=prime_options(n%q,p,e,omega,s%q,z%q)
        options={tuple(add_char(a,b) for a,b in zip(u,v)) for u in options for v in local}
        if not options: return False
    return any(all(c in (0,3) for c in v) for v in options)

@lru_cache(maxsize=8192)
def three_mask(n):
    """Cheap necessary 3-adic projection for compiled screening."""
    if prime_data(n) is None:
        return _unrestricted_mask()
    return _three_mask(n%243)

@lru_cache(maxsize=1)
def _unrestricted_mask():
    import numpy as np
    return np.ones((81,81),dtype=np.bool_)

@lru_cache(maxsize=243)
def _three_mask(n):
    import numpy as np
    eps=1 if n%9==3 else -1
    mask=np.zeros((81,81),dtype=np.bool_)
    cubes={}
    for z in range(eps%3,81,3):
        cubes.setdefault(z**3%243,[]).append(z)
    for x in range(eps%3,81,3):
        for y in range(eps%3,81,3):
            s=(x+y)%81
            for z in cubes.get((n-x**3-y**3)%243,()):
                mask[s,z]=mask[-s%81,z]=True
    return mask
