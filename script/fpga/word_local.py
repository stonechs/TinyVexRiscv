"""Use satisfiable input combinations to refit a fanout before eliminating a shared LUT."""
from itertools import combinations
from word_map import Model,parse,Path,sys,lru_cache

def save(net,path):
    lines=['.model decode','.inputs '+' '.join('b'+str(i) for i in range(32)),
           '.outputs '+' '.join('o'+str(i) for i in range(73))]
    for w,(p,t) in net.items():
        lines.append('.names '+' '.join(p+[w]))
        for j in range(1<<len(p)):
            if t>>j&1:lines.append(format(j,f'0{len(p)}b')[::-1]+' 1')
    path.write_text('\n'.join(lines+['.end','']))

def reduce(m,net,gate,mode,reverse,observe=False,div=False):
    b=m.b
    inputs={f'b{i}':b.lut(8,(v,m.nt)) if gate and i>=16 else v for i,v in enumerate(m.x)}
    outputs=[f'o{i}' for i in range(73)]
    care={w:b.lut(1,(m.dc[i],)) if mode else 1 for i,w in enumerate(outputs)}
    def test(trial,flip=None):
        values=inputs.copy()
        def evaln(w):
            if w not in values:
                p,t=trial[w]
                values[w]=b.lut(t,tuple(evaln(q) for q in p))
                if w==flip:values[w]=b.lut(1,(values[w],))
            return values[w]
        ys=[evaln(w) for w in outputs]
        if flip is None:m.check(ys,mode)
        return values
    values=test(net)
    @lru_cache(150000)
    def overlaps(a,z):
        if not a or not z:return False
        if a==1 or z==1 or a==z:return True
        i,x0,x1=b.nodes[a]
        j,y0,y1=b.nodes[z]
        if i<j:y0=y1=z
        if j<i:x0=x1=a
        return overlaps(x0,y0) or overlaps(x1,y1)

    def refit(y,pool,c,choices=()):
        # Build on- and off-sets of each local cut under the external care mask.
        # A cut is legal iff the projections never intersect.
        if not pool:return None
        off=b.lut(2,(c,y))
        on=b.lut(8,(c,y))
        if not on or not off:return None
        for n in range(min(4,len(pool)),0,-1):
            for p in combinations(pool,n):
                def fit(j,a,z):
                    if not a:return 0
                    if not z:return (1<<(1<<(n-j)))-1
                    if j==n:return None
                    x=values[p[n-1-j]]
                    t0=fit(j+1,b.lut(2,(a,x)),b.lut(2,(z,x)))
                    if t0 is None:return None
                    t1=fit(j+1,b.lut(8,(a,x)),b.lut(8,(z,x)))
                    if t1 is not None:return t0|(t1<<(1<<(n-j-1)))
                t=fit(0,on,off)
                if t is not None:return list(p),t
            # No smaller subset of a failed cut can distinguish on and off.
            break
        if not choices:return
        # Pick a fourth input that separates every remaining conflict.
        for p in combinations(pool,3):
            bins=[(on,off)]
            for q in p:
                bins=[(b.lut(t,(a,values[q])),b.lut(t,(z,values[q])))
                      for t in (2,8) for a,z in bins]
            hard=[(a,z) for a,z in bins if a and z]
            if not hard:continue
            for q in choices:
                if q in pool:continue
                x=values[q]
                for a,z in hard:
                    if overlaps(x,a) and overlaps(x,z):break
                    nx=b.lut(1,(x,))
                    if overlaps(nx,a) and overlaps(nx,z):break
                else:
                    return refit(y,list(p)+[q],c)
    while True:
        start=len(net)
        for w in list(net)[::reverse]:
            if w not in net or w in outputs:continue
            loads=[k for k,(p,t) in net.items() if w in p]
            if observe and len(loads)>1:continue
            trial=net.copy()
            del trial[w]
            for k in loads:
                pool=list(dict.fromkeys([q for q in net[k][0] if q!=w]+net[w][0]))
                c=care.get(k,1)
                if observe:
                    inv=test(net,k)
                    c=0
                    for q in outputs:
                        delta=b.lut(6,(values[q],inv[q]))
                        c=b.lut(14,(c,b.lut(8,(delta,care[q]))))
                choices=[]
                if div:
                    @lru_cache(None)
                    def depth(q):
                        return 0 if q in inputs else 1+max(depth(z) for z in net[q][0])
                    choices=sorted((q for q in values if q!=w and depth(q)<depth(k)),key=depth)
                alt=refit(values[k],pool,c,choices)
                if not alt:break
                trial[k]=alt
            else:
                try:vv=test(trial)
                except AssertionError:continue
                net={q:item for q,item in trial.items() if q in vv}
                values=vv
        if len(net)==start:break
    return net,m.check([values[w] for w in outputs],mode)

def run(ref,table,maps,out,obs=False):
    div=str(obs)=="div"
    out.mkdir(exist_ok=False,parents=True)
    m=Model(ref,table)
    for gate in ([1] if obs else [1,0]):
        for j in ([4,0,2] if div else [0,1,2,3,4]):
            name=f'd0g{gate}l{j}0' if obs else f'd0g{gate}s0{j}'
            net=parse(maps/(name+'.blif'))
            for mode in [0,1]:
                for idx,rev in enumerate([1,-1]):
                    v,changes=reduce(m,net,gate,mode,rev,obs,div)
                    key=f'd{mode}g{gate}'+('x' if div else 'r' if obs else 'l')+f'{j}{idx}'
                    save(v,out/(key+'.blif'))
                    @lru_cache(None)
                    def depth(w):
                        return 0 if w not in v else 1+max(depth(q) for q in v[w][0])
                    print(key,len(v)-1,len(v)+31+2*gate,max(depth(f'o{i}') for i in m.rf),changes,flush=True)

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
