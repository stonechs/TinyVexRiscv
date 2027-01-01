"""Atto ON/OFF projection over a 32-bit logical window, plus local LUT cuts."""
import csv
from functools import lru_cache
import json
from itertools import combinations

from f2_scope import BASE, RUNS, setup, rank, measure
from dc8_search import compatible, drivers
from symbol_fit import refit


class Projection:
    """32-bit ROBDD counterpart of Atto inputs.py compact() and supports()."""
    def __init__(self,b):
        self.b=b

    @lru_cache(None)
    def drop(self,r,i):
        j,lo,hi=self.b.nodes[r]
        if j>i:
            return r
        if i==j:
            return self.b.lut(14,(lo,hi))
        return self.b.node(j,self.drop(lo,i),self.drop(hi,i))

    def supports(self,on,off):
        b=self.b
        assert not b.lut(8,(on,off))
        # A one-coordinate ON/OFF collision forces this coordinate.
        vars_ = sorted(b.deps(on)&b.deps(off))
        mandatory = [i for i in vars_ if b.lut(8,(self.drop(on,i),self.drop(off,i)))]
        free = [i for i in vars_ if i not in mandatory]
        bound=len(free)+1
        solutions=[]

        def visit(j,a,z,keep):
            nonlocal bound,solutions
            if len(keep)>bound:
                return
            if j==len(free):
                if len(keep)<bound:
                    bound=len(keep)
                    solutions=[]
                solutions.append(tuple(sorted(mandatory+keep)))
                return
            i=free[j]
            x,y=self.drop(a,i),self.drop(z,i)
            if not b.lut(8,(x,y)):
                visit(j+1,x,y,keep)
            if i in b.deps(a) and i in b.deps(z):
                visit(j+1,a,z,keep+[i])

        visit(0,on,off,[])
        assert solutions
        projections=[]
        for choice in sorted(solutions):
            x,y=on,off
            for i in sorted((b.deps(on)|b.deps(off))-set(choice)):
                x,y=self.drop(x,i),self.drop(y,i)
            assert not b.lut(8,(x,y))
            assert b.deps(x)|b.deps(y)<=set(choice)
            projections.append((choice,x,y))
        return projections


def analyze(m,net,out=BASE):
    _,_,y=m.evaluate(net)
    b=m.b
    p=Projection(b)
    result={}
    with (out/'supports.csv').open('w',newline='') as f:
        wr=csv.writer(f)
        wr.writerow(['port','name','domain','before','minimum','solutions','inputs'])
        for i,w in enumerate(m.outputs):
            result[w]={}
            for tag,guard in [('all',1),('short',m.ct),('native',m.nt)]:
                c=b.lut(8,(m.care[i],guard))
                on=b.lut(8,(c,y[i]))
                off=b.lut(2,(c,y[i]))
                sets=p.supports(on,off)
                for keep,a,z in sets:
                    assert not b.lut(8,(a,off)) and not b.lut(8,(z,on))
                    assert not b.lut(2,(on,a)) and not b.lut(2,(off,z))
                result[w][tag]=sets
                wr.writerow([w,m.o[i],tag,len(b.deps(y[i])),len(sets[0][0]),len(sets),
                             ' / '.join(' '.join(map(str,k)) or '-' for k,a,z in sets)])
            print(w,len(b.deps(y[i])),len(result[w]['all'][0][0]),len(result[w]['short'][0][0]),flush=True)
            if b.lut.cache_info().currsize>250000:
                b.lut.cache_clear()
    return result


def read_a():
    m,_=setup('relax')
    net=json.loads((RUNS/'A.json').read_text())
    m.evaluate(net)
    return m,net


def cuts(m,net,v,y,w):
    """Consider the LUT inputs, then absorb each immediate fanin in turn.
    Enumerate reachable ON/OFF rows, including reconvergent don't cares.
    """
    b=m.b
    c=m.sensitivity(net,y,w)
    on,off=b.lut(8,(c,v[w])),b.lut(2,(c,v[w]))
    if not on or not off:
        return
    pins=net[w][0]
    for expand in [None]+[q for q in pins if q in net]:
        leaf=list(dict.fromkeys(k for q in pins for k in (net[q][0] if q==expand else [q])))
        bins=[(on,off)]
        for q in leaf:
            bins=[(b.lut(t,(a,v[q])),b.lut(t,(z,v[q])))
                  for t in (2,8) for a,z in bins]
        ones=[j for j,(a,_) in enumerate(bins) if a]
        zeros=[j for j,(_,z) in enumerate(bins) if z]
        for n in range(1,min(len(leaf),4)+1):
            found=False
            for use in combinations(range(len(leaf)),n):
                mask=sum(1<<i for i in use)
                pos={j&mask for j in ones}
                if any(j&mask in pos for j in zeros):
                    continue
                found=True
                def index(j):
                    return sum(((j>>i)&1)<<k for k,i in enumerate(use))
                lo=sum(1<<index(j) for j in pos)
                hi=((1<<(1<<n))-1)^sum(1<<index(j) for j in {x&mask for x in zeros})
                for truth in dict.fromkeys([lo,hi]):
                    yield [leaf[k] for k in use],truth
            if found:
                break


def project_fit(m,net,sets,out=BASE):
    b=m.b
    score=rank(m,net)
    log=[]
    def accept(w,alternatives,kind):
        nonlocal net,score
        best=None
        for pins,t in alternatives:
            if not pins or (len(pins)==1 and pins[0] not in m.outputs and w in m.outputs and t==2):
                continue
            candidate=compatible(m,{**net,w:(pins,t)},score if best is None else best[0])
            if candidate:
                best=candidate
        if best:
            score,net=best
            log.append((kind,w,net[w],score))
            print(*log[-1],flush=True)
        if b.lut.cache_info().currsize>300000:
            b.lut.cache_clear()

    for w in m.outputs:
        v,d,y=m.evaluate(net)
        skip={w}
        for q in sorted(net,key=d.get):
            if skip.intersection(net[q][0]):
                skip.add(q)
        omit=drivers(m,net)
        if w in omit:
            continue
        def fits():
            # Use the logical word projection, never treat a raw RAM bank
            # as already aligned. The divisor pool includes bank select.
            for keep,a,z in sets[w]['all']:
                if not a or not z:
                    continue
                care=b.lut(14,(a,z))
                pool=[q for q in v if q not in skip|omit and d[q]<=d[w]+1]
                pool.sort(key=lambda q:(len(b.deps(v[q])-set(keep)),d[q],q))
                for avoid in [None,*net[w][0]]:
                    alt=refit(b,a,care,[k for k in pool if k!=avoid],v,140)
                    if alt:
                        yield alt
        accept(w,fits(),'output')
    while True:
        before=score
        for w in sorted(net,key=m.evaluate(net)[1].get,reverse=True):
            if w not in net or w in drivers(m,net):
                continue
            v,d,y=m.evaluate(net)
            accept(w,cuts(m,net,v,y,w),'cut')
        if score==before:
            break
    (out/'rewrites.json').write_text(json.dumps(log,indent=2))
    return net


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Python assertions required')
    m,net=read_a()
    result=project_fit(m,net,analyze(m,net))
    print('projected',rank(m,result),flush=True)
    measure(m,result,'B')
