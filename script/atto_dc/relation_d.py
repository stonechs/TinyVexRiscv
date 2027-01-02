"""Bounded non-rectangular flip search around the ABC maximum cube."""
from relation import *
from collections import Counter

def candidates(kept):
    yield from itertools.combinations(sorted(kept),2)
    def select(fields):
        return sorted(i for i in kept if labels[i].split('[')[0] in fields.split())
    control = select('SRC1 SRC2 ZERO UNS SUB BR F3 SHIFT MUL SLT LOGIC DSP MEM STORE SIZE LOAD RS PC IM MOP LEFT ARITH WE MW')
    yield from itertools.combinations(control,3)
    seen = set()
    for cone in ['SRC1 SRC2 ZERO RS PC IM SUB','SHIFT MUL DSP MOP LEFT ARITH SLT',
                 'BR F3 UNS SUB SLT LOGIC','MEM STORE SIZE LOAD WE MW','LO IM MOP LEFT ARITH',
                 'P1 SRC1 ZERO RS','P2 SRC2 IM','WA WE MW']:
        ids = select(cone)
        for size in range(4,len(ids)+1):
            for t in itertools.combinations(ids,size):
                if t not in seen:
                    seen.add(t)
                    yield t

def unsafe_flip(a,key,free,t):
    return a.s.sat(key,a.bad,*[x if i in t else -x for i,x in enumerate(a.f) if i not in free])

def search():
    groups = groups_all()
    rows = json.loads((out/'steps.json').read_text())
    a = Audit('cadical195')
    tests,hits = Counter(),Counter()
    for k,(key,r,g) in enumerate(zip(keys_for(a.s,a.w,a.keys,groups),rows,groups)):
        free = set(r['ABC'])
        r['D'] = []
        if g[0]-83 in protected:
            continue
        for t in candidates(allbits-free):
            tests[len(t)] += 1
            if not unsafe_flip(a,key,free,t):
                r['D'].append(t)
                hits[len(t)] += 1
        if k%100==0:print(k,tests,hits,flush=True)
    print(tests,hits)
    (out/'d.json').write_text(json.dumps(rows))
if __name__=='__main__':
    search()
