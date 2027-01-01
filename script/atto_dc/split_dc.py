"""Disjoint refinements of window_truth. W is the post-swap instruction."""
from refine import *
import json
from itertools import product
from math import prod

# Each clause is (ordered W indices, allowed values, complement flag).
def span(hi,lo):
    return tuple(range(hi,lo-1,-1))

def choices(pos,*values):
    return [(pos,(v,),False) for v in values]+[(pos,values,True)]

def binary(pos,*values):
    return [(pos,values,inv) for inv in (False,True)]

def accepts(v,conds):
    return all((sum((v>>b&1)<<i for i,b in enumerate(reversed(p))) in vals)!=inv
               for p,vals,inv in conds)

def predicate(s,w,conds):
    parts=[]
    for p,vals,inv in conds:
        if vals=='equal':
            term=s.join(-s.xor(w[b],w[b+5]) for b in p)
        else:
            term=-s.join(-s.join(w[b] if v>>i&1 else -w[b]
                                 for i,b in enumerate(reversed(p))) for v in vals)
        parts.append(-term if inv else term)
    return s.join(parts)

def describe(conds):
    def field(p):
        a=f'{p[0]}:{p[-1]}' if len(p)>1 and p==span(p[0],p[-1]) else ','.join(map(str,p))
        return 'W['+a+']'
    return ' & '.join(field(p)+('!=' if inv else '==')+
                      ('W[24:20]' if vals=='equal' else '{'+','.join(map(str,vals))+'}')
                      for p,vals,inv in conds) or 'all'

def c_groups(j):
    r=pins[j]
    axes={
        'C10':[binary((3,),0)],
        'C23':[binary(span(4,2),0,1,2,3,5)],
        'C24':[binary((12,11,10,6,5),0)],
        'C25':[binary((12,6,5,4,3,2),0)],
        'C30':[binary((6,),0)],
        'C31':[binary(span(6,2),*range(17,32))],
        'C32':[binary(span(6,2),*range(17,32))],
        'C35':[binary((12,11,10,6,5),0)],
        'C36':[binary(span(6,2),0),binary(span(12,7),0)]
    }.get(r['组'],[])
    ws=members(j)
    for conds in product(*axes):
        subset=[x for x in ws if accepts(x,conds)]
        if subset:yield conds,subset

def native_groups(j):
    r=pins[j]
    n=int(r['组'][1:])
    rd,a,b=span(11,7),span(19,15),span(24,20)
    total=int(r['W取值数'])
    # Stores/branches use bits 11:7 for the immediate. Only real operands split.
    has_rd=n<=5 or n>=15
    has_a=n<=38
    has_b=6<=n<=14 or 22<=n<=33 or 37<=n<=38
    for dst in (binary(rd,0) if has_rd else [None]):
        axes=[]
        if dst:axes.append([dst])
        if not (dst and not dst[2] and n>=16):
            if has_a:axes.append(binary(a,0))
            if has_b:axes.append(binary(b,0))
            if n<=5 or 15<=n<=21:axes.append(choices(span(31,20),0,1,4095))
            if 6<=n<=8:axes.append(binary(span(31,25)+rd,0))
            if 34<=n<=36:axes.append(choices(b,0,1,16,31))
        for conds in product(*axes):
            used=[i for p,_,_ in conds for i in p]
            assert len(used)==len(set(used)) and all(r['Y'][31-i] not in '01' for i in used)
            count=total//(1<<len(used))*prod((1<<len(p))-len(v) if inv else len(v) for p,v,inv in conds)
            if has_b and {p for p,_,inv in conds if inv}>={a,b}:
                assert count%31==0
                for inv in (False,True):
                    yield conds+((a,'equal',inv),),count//31*(30 if inv else 1)
            else:yield conds,count

def build():
    a=Audit('cadical195')
    ref=json.loads((work/'fine-c.json').read_text())
    lookup={(j,v):set(free) for j,free,ws in ref for v in ws}
    assert len(lookup)==28460
    results=[]
    for j in range(len(pins)):
        start=len(results)
        if j<42:
            for conds,ws in c_groups(j):
                free=lookup[j,ws[0]]
                assert all(lookup[j,x]==free for x in ws),(j,conds)
                results.append((j,conds,len(ws),sorted(free)))
        else:
            for conds,count in native_groups(j):
                key=a.s.both(a.keys[j],predicate(a.s,a.w,conds))
                assert a.s.sat(key)
                free=seed[j].copy()
                for i in range(54):
                    if i not in free and not a.unsafe(key,free|{i}):free.add(i)
                assert not a.unsafe(key,free)
                results.append((j,conds,count,sorted(free)))
        assert sum(t[2] for t in results[start:])==int(pins[j]['W取值数'])
    (work/'fine.json').write_text(json.dumps(results))
    print('subgroups',len(results))

def refined():
    for j,conds,n,free in json.loads((work/'fine.json').read_text()):
        yield j,[(tuple(p),vs,inv) for p,vs,inv in conds],n,set(free)

if __name__=='__main__':build()
