"""Joint search of projected support alternatives and common LUT implementations."""
from itertools import combinations, product
import json

from dc8_search import compatible, drivers, rank
from f2_project import analyze
from f2_scope import BASE
from symbol_fit import refit


def downstream(net,d,roots):
    skip=set(roots)
    for w in sorted(net,key=d.get):
        if skip.intersection(net[w][0]):
            skip.add(w)
    return skip


def trim(b):
    if b.lut.cache_info().currsize>350000:
        b.lut.cache_clear()


def portfolios(m,net,out):
    """Combine alternate word supports without committing to any one output first."""
    b=m.b
    sets=analyze(m,net,out)
    v,d,y=m.evaluate(net)
    omit=drivers(m,net)
    ports=[w for w in m.outputs if len(sets[w]['all'])>1]
    options={}
    for w in ports:
        options[w]=[]
        for keep,a,z in sets[w]['all']:
            care=b.lut(14,(a,z))
            # Strictly increasing depth prevents cross-choice cycles.
            pool=[q for q in v if d[q]<d[w] and q not in omit]
            pool.sort(key=lambda q:(len(b.deps(v[q])-set(keep)),d[q],q))
            alts=[]
            for avoid in [None,*net[w][0]]:
                alt=refit(b,a,care,[q for q in pool if q!=avoid],v,160)
                if alt and alt not in alts:
                    alts.append(alt)
            options[w].append((keep,alts))
    (out/'options.json').write_text(json.dumps(options,indent=2))
    best=rank(m,net),net
    seen=set()
    groups=legal=0
    for group in product(*(options[w] for w in ports)):
        groups+=1
        for impl in product(*([None,*alts] for _,alts in group)):
            patch={w:a for w,a in zip(ports,impl) if a}
            key=json.dumps(patch)
            if key in seen:
                continue
            seen.add(key)
            test=compatible(m,{**net,**patch},(999,))
            if test:
                legal+=1
                if test[0]<best[0]:
                    best=test
            trim(b)
    print('portfolios',ports,groups,len(seen),legal,best[0],flush=True)
    return best[1]


def merged(net,keep,drop,outputs,inv,fit):
    """Absorb negative polarity in every consuming truth table."""
    sub=net.copy()
    sub[keep]=fit
    if drop in outputs:
        assert not inv and keep in outputs
        sub[drop]=([keep],2)
    else:
        del sub[drop]
    for w,(p,t) in list(sub.items()):
        if drop not in p:
            continue
        leaves=list(dict.fromkeys(keep if q==drop else q for q in p))
        mapping=[(leaves.index(keep if q==drop else q),int(inv and q==drop)) for q in p]
        def idx(x):
            return sum((((x>>k)&1)^flip)<<j for j,(k,flip) in enumerate(mapping))
        sub[w]=(leaves,sum(((t>>idx(x))&1)<<x for x in range(1<<len(leaves))))
    return sub


def joint_care(m,net,u,w,inv):
    # Force the two nodes simultaneously. Where both choices are legal the
    # shared driver is free, even if changing only one node was observable.
    b=m.b
    fail=[]
    for bit in (0,1):
        tmp={**net,u:(['b0'],3*bit),w:(['b0'],3*(bit^inv))}
        values=m.evaluate(tmp,'unchecked')[2]
        bad=0
        for a,z,c in zip(m.y,values,m.care,strict=True):
            if a!=z:
                bad=b.lut(14,(bad,b.lut(8,(c,b.lut(6,(a,z))))))
        fail.append(bad)
    if not b.lut(8,tuple(fail)):
        return fail[0],b.lut(14,tuple(fail))


def coalesce(m,net,*,focus=None):
    b=m.b
    score=rank(m,net)
    v,d,y=m.evaluate(net)
    omit=drivers(m,net)
    care={}
    for w in net:
        if w not in omit:
            care[w]=m.sensitivity(net,y,w)
            trim(b)
    outputs=set(m.outputs)
    pairs=[]
    for u,w in combinations(care,2):
        if focus is not None and u not in focus and w not in focus:
            continue
        if w in outputs and u not in outputs:
            u,w=w,u
        for inv in range(1+int(w not in outputs)):
            both=b.lut(8,(care[u],care[w]))
            if b.lut(8,(both,b.lut(9 if inv else 6,(v[u],v[w])))):
                continue
            pairs.append((u,w,inv))
        trim(b)
    pairs.sort(key=lambda p:(p[1] not in outputs,p[0] not in outputs,-d[p[1]],p))
    print('candidate pairs',len(pairs),flush=True)
    for u,w,inv in pairs:
        if u not in net or w not in net or u in omit or w in omit:
            continue
        trim(b)
        target=joint_care(m,net,u,w,inv)
        if target is None:
            continue
        a,c=target
        skip=downstream(net,d,[u,w])|omit
        local=set(net[u][0]+net[w][0])
        pool=[q for q in v if q not in skip and d[q]<=max(d[u],d[w])+1]
        pool.sort(key=lambda q:(q not in local,d[q],q))
        def fits():
            if not skip.intersection(net[u][0]):
                yield net[u]
            if not skip.intersection(net[w][0]):
                pins,t=net[w]
                yield pins, t^(((1<<(1<<len(pins)))-1) if inv else 0)
            if a and a!=c:
                alt=refit(b,a,c,pool,v,110)
                if alt:
                    yield alt
        for fit in fits():
            trial=compatible(m,merged(net,u,w,outputs,inv,fit),score)
            if trial:
                score,net=trial
                print('coalesce',u,w,inv,score,flush=True)
                v,d,y=m.evaluate(net)
                omit=drivers(m,net)
                break
    return net

def joint(m,net):
    from f2_windows import cascade
    out=BASE/'cde/E'
    out.mkdir(parents=True)
    net=portfolios(m,net,out)
    net=coalesce(m,net)
    (out/'sharing.json').write_text(json.dumps(net))
    print('joint sharing',rank(m,net),flush=True)
    net=cascade(m,net)
    (out/'cascade.json').write_text(json.dumps(net))
    print('joint cascade',rank(m,net),flush=True)
    return net
