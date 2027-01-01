"""Reproject small exclusive windows onto local inputs and an optional shared divisor."""
from itertools import combinations
from functools import lru_cache

from dc8_search import compatible, drivers, rank
from rtl_d_windows import windows, pack


@lru_cache(None)
def partitions(n):
    # Every solution using all n variables can be padded to four lower and
    # three upper inputs. The direct pins may overlap the lower LUT.
    return [(a,c) for a in combinations(range(n),4) for c in combinations(range(n),3)
            if len(set(a)|set(c))==n]


def factors(rows,n):
    """Find two-colourings of the inner truth table for each 4+3 support."""
    if n<=4:
        yield (),tuple(range(n)),0,sum(y<<x for x,y in rows)
        return
    for a,c in partitions(n):
        # For any upper address requiring both outputs the lower bit
        # has to equal the target or its inverse throughout that group.
        on,off=[0]*8,[0]*8
        for x,y in rows:
            j=pack(x,c)
            k=1<<pack(x,a)
            if (off if y else on)[j]&k:
                break
            (on if y else off)[j]|=k
        else:
            groups=[(p,q) for p,q in zip(on,off) if p and q]
            def color(i,one,zero):
                if i==len(groups):
                    return one
                p,q=groups[i]
                for hi,lo in ((p,q),(q,p)):
                    if hi&zero or lo&one:
                        continue
                    value=color(i+1,one|hi,zero|lo)
                    if value is not None:
                        return value
                return None
            low=color(0,0,0)
            if low is not None:
                high=0
                for j,p in enumerate(on):
                    if p&low:
                        high|=1<<(j+8)
                    if p&~low:
                        high|=1<<j
                yield a,c,low,high


def supports(rows,n,count):
    """Each row carries bitsets of the candidate signals fixed low/high on it.
    A single additional signal must separate every opposite projected pair.
    """
    all_bits=(1<<count)-1
    passed=[]
    for size in range(1,min(7,n)+1):
        for use in combinations(range(n),size):
            mask=sum(1<<k for k in use)
            if any(mask&t==t for t in passed):
                continue
            by={}
            possible=all_bits if size<7 else 0
            for x,y,lo,hi in rows:
                group=by.setdefault(x&mask,[None,None])
                if group[y] is None:
                    group[y]=[lo,hi]
                else:
                    group[y][0]&=lo
                    group[y][1]&=hi
                if group[1-y] is not None:
                    (p,q),(r,s)=group
                    possible&=(p&s)|(q&r)
                    if not possible:
                        break
            else:
                if all(None in g for g in by.values()):
                    passed.append(mask)
                    yield use,None
                while possible:
                    bit=possible&-possible
                    yield use,bit.bit_length()-1
                    possible-=bit


def synthesize(m,net,root,inside,leaves,v,d,y,omit):
    b=m.b
    care=m.sensitivity(net,y,root)
    if not care:
        return
    skip={root,*inside}
    for q in sorted(net,key=d.get):
        if skip.intersection(net[q][0]):
            skip.add(q)
    skip.update(omit)
    skip.update(leaves)
    relevant=b.deps(v[root])|b.deps(care)
    pool=sorted((w for w in v if w not in skip and d[w]<=d[root]+1
                 and b.deps(v[w])<=relevant),key=lambda w:(d[w],w))
    bins=[(0,care)]
    for j,w in enumerate(leaves):
        bins=[(x|(bit<<j),s) for x,r in bins for bit,t in enumerate((2,8))
              if (s:=b.lut(t,(r,v[w])))]
    rows=[]
    for x,r in bins:
        lo=hi=0
        for i,q in enumerate(pool):
            if not b.lut(8,(r,v[q])):
                lo|=1<<i
            elif not b.lut(2,(r,v[q])):
                hi|=1<<i
        rows.append((x,int(bool(b.lut(8,(r,v[root])))),lo,hi))
        if b.lut.cache_info().currsize>360000:
            b.lut.cache_clear()
    for use,index in supports(rows,len(leaves),len(pool)):
        pins=[leaves[i] for i in use]
        if index is not None:
            pins.append(pool[index])
        reduced=set()
        for x,t,lo,hi in rows:
            pat=pack(x,use)
            if index is None or not hi>>index&1:
                reduced.add((pat,t))
            if index is not None and not lo>>index&1:
                reduced.add((pat|(1<<len(use)),t))
        assert len(dict(reduced))==len(reduced)
        for a,c,low,high in factors(sorted(reduced),len(pins)):
            trial=net.copy()
            direct=[pins[i] for i in c]
            if a:
                trial[inside[0]]=([pins[i] for i in a],low)
                direct.append(inside[0])
            trial[root]=(direct,high)
            yield trial


def cascade(m,net,*,focus=None):
    score=rank(m,net)
    while True:
        v,d,y=m.evaluate(net)
        omit=drivers(m,net)
        for root,inside,leaves in windows(m,net,3):
            if focus is not None and root not in focus:
                continue
            if root in omit:
                continue
            for tmp in synthesize(m,net,root,inside,leaves,v,d,y,omit):
                result=compatible(m,tmp,score)
                if result:
                    score,net=result
                    print('cascade',root,inside,score,flush=True)
                    break
            else:
                continue
            break
        else:
            return net
