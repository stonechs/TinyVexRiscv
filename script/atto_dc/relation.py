"""Joint endpoint relaxation for the PC13 b300 consumer cut."""
import os
import cut
if os.getenv('ATTO_TRUTH'):
    cut.work = cut.Path(os.environ['ATTO_TRUTH']).resolve()
from native_tables import *
from pysat.formula import WCNF
from pysat.examples.rc2 import RC2

out = cut.root/'build/relation'
out.mkdir(parents=True,exist_ok=True)
allbits = set(bits)
ctl = set(range(54))
protected = {15,115}

def groups_all():
    groups,_ = load_groups()
    for op in range(3,128,4):
        n = 2**25-sum(n for j,c,n,m in groups if 42<=j<83 and int(pins[j]['Y'][-7:],2)==op)
        assert n>=0
        if n:
            groups.append((83+op,[],n,set()))
    assert sum(n for j,c,n,m in groups if j>=42)==2**30
    return groups

def keys_for(s,w,base,groups):
    fallback = s.join([w[0],w[1]]+[-x for x in base[42:]])
    return [s.both(base[j],predicate(s,w,c)) if j<83 else
            s.both(fallback,s.cube(w[:7],format(j-83,'07b'))) for j,c,n,m in groups]

def solve(a,key,domain,seed,edges):
    # Each counterexample forbids every cube containing its changed bits.
    # RC2 maximizes over this relaxation. Feasibility closes the bound.
    for i in sorted(domain-seed):
        if a.unsafe(key,{i}):
            edges.append([i])
    while True:
        f = WCNF()
        for i in sorted(domain):
            f.append([i+1],weight=1)
        for e in edges:
            f.append([-i-1 for i in e])
        with RC2(f) as rc:
            m = {v-1 for v in rc.compute() if v>0}
        if not a.unsafe(key,m):
            assert seed<=domain and len(m)>=len(seed)
            return m
        hit = a.s.selected(a.f)
        assert hit and hit<=m
        for i in sorted(hit):
            if i in hit and a.unsafe(key,hit-{i}):
                hit = a.s.selected(a.f)
        edges.append(sorted(hit))

def run():
    groups = groups_all()
    a = Audit('cadical195')
    keys = keys_for(a.s,a.w,a.keys,groups)
    rows = [dict(base=sorted(m)) for j,c,n,m in groups]
    for step in ['A','B','C','ABC']:
        for (j,c,n,base),key,r in zip(groups,keys,rows):
            assert a.s.sat(key)
            free = base.copy()
            if step=='A' and 42<=j<83:
                for i in range(54,86):
                    if not a.unsafe(key,free|{i}):
                        free.add(i)
            if (step=='B' and j>=83 or step=='C' and j<83 or step=='ABC') and j-83 not in protected:
                if step=='ABC' and j<42:
                    free = set(r['C'])
                    r['ABCproof'] = r['Cproof']
                else:
                    seed0 = set(r['A']+r['B']) if step=='ABC' else free
                    domain0 = allbits if j<42 or step=='ABC' else ctl
                    edges = r[step+'proof'] = []
                    free = solve(a,key,domain0,seed0,edges)
            assert not a.unsafe(key,free)
            r[step] = sorted(free)
        print(step,sum(len(r[step])-len(r['base']) for r in rows),flush=True)
        (out/'steps.json').write_text(json.dumps(rows))

if __name__=='__main__':
    run()
