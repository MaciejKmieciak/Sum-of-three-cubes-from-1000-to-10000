"""Small checkpoint-backed history in coordinator receipt order."""
from datetime import datetime, timezone
from campaign import H, best, TARGETS, family_label

def total(s):
    return sum(len(r['hits']) for k,r in s['records'].items() if int(k) in TARGETS)

def totals(s):
    count=total(s)
    pairs=sum(bool(family_label(t)) for k in range(11,22)
              for t in s['records'].get(str(k**3),{}).get('hits',[]))
    small=sum(len(r['hits']) for k,r in s['records'].items() if int(k)<=1000)
    return f'{count} (excluding cube families {count-pairs}) | 1-1000: {small} | combined: {count+small}'

def remember(s,n,before,after,mode,source=None):
    if len(before['hits'])==len(after['hits']):
        return 0
    known=set(map(tuple,before['hits']))
    new=[t for t in after['hits'] if tuple(t) not in known]
    recent=s.setdefault('recent',[])
    timestamp=datetime.now(timezone.utc).strftime('%F %T UTC')
    origin=f' via n={source}' if source else ''
    for t in new[-5:]:
        if not known and t==best(after):
            kind='FIRST'
        elif t==best(after) and H(t)<H(best(before) or t):
            kind='SMALLER'
        elif t==best(after,'p') and not best(before,'p'):
            kind='FIRST PRIMITIVE'
        else:
            kind='ADDITIONAL'
        recent.append(f'{timestamp} M{mode} {kind} n={n} H={H(t)} {tuple(t)}{origin}')
    del recent[:-5]
    return len(new)

def summary(s):
    print('Recent discoveries (newest first)',flush=True)
    for line in reversed(s.get('recent',[])):
        print('  ',line,flush=True)
    if not s.get('recent'):
        print('   No discoveries logged in this checkpoint.',flush=True)
