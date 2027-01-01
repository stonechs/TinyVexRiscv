"""Try merging compatible functions, including output-to-internal sharing."""
from symbol_fit import Symbolic,parse,save,refit,sys,Path

def _conflict(b, a, z, x, y, inv):
    """Decide a & z & (x ^ y ^ inv) without materializing a product BDD."""
    seen = set()

    def visit(a, z, x, y):
        if not a or not z or (x == y and not inv):
            return False
        if a == z == 1:
            return x != y if not inv else b.lut(1, (x,)) != y
        args = (a, z, x, y)
        if args in seen:
            return False
        seen.add(args)
        nodes = [b.nodes[t] for t in args]
        level = min(n[0] for n in nodes)
        for k in (1, 2):
            if visit(*(n[k] if n[0] == level else t for n, t in zip(nodes, args))):
                return True
        return False

    return visit(a, z, x, y)


def merge(m,net,extra,reverse,rf_limit=99):
    b=m.b
    while True:
        vals,depth,y=m.evaluate(net)
        order=sorted(net,key=depth.get)
        up={q:set() for q in m.inputs}
        for w in order:
            up[w]={w}.union(*(up[p] for p in net[w][0]))
        budget={q:rf_limit for q in (f'o{i}' for i in m.rf)}
        for w in reversed(order):
            if w in budget:
                for q in net[w][0]:
                    budget[q]=min(budget.get(q,99),budget[w]-1)
        care={q:m.sensitivity(net,y,q) for q in order}
        tests=0
        def choices():
            for w in order[::reverse]:
                if w in m.outputs:continue
                for q in order:
                    if q in up[w] or w in up[q] or not care[q] or (q=='o69' and not hasattr(m, 'unchanged')):continue
                    sparse = getattr(m, 'bank_cut', False)
                    if not sparse:
                        same=b.lut(8,(care[w],care[q]))
                    for inv in (0,1):
                        if sparse and _conflict(b, care[w], care[q], vals[w], vals[q], inv):
                            continue
                        alt=b.lut(1,(vals[w],)) if inv else vals[w]
                        if not sparse and b.lut(8,(same,b.lut(6,(alt,vals[q])))):continue
                        c=b.lut(14,(care[w],care[q]))
                        target=b.lut(0xca,(vals[q],alt,care[w]))
                        near=set(net[w][0]+net[q][0])
                        pool=[r for r in vals if not {q,w}.intersection(up[r]) and
                              depth[r]<min(max(depth[q],depth[w])+extra,budget.get(q,99),budget.get(w,99))]
                        pool.sort(key=lambda r:(r not in near,r not in m.outputs,depth[r],r))
                        yield w,q,inv,c,target,pool
        for w,q,inv,c,target,pool in choices():
            tests+=1
            fresh=refit(b,target,c,pool,vals,80)
            if not fresh:continue
            trial=net.copy()
            del trial[w]
            trial[q]=fresh
            for r,(p,t) in list(trial.items()):
                if w in p:
                    mask=(1<<p.index(w)) if inv else 0
                    tt=sum((t>>(i^mask)&1)<<i for i in range(1<<len(p)))
                    if q in p:break
                    trial[r]=([q if a==w else a for a in p],tt)
            else:
                try:v,d,new=m.evaluate(trial)
                except AssertionError:continue
                if max(d[f'o{i}'] for i in m.rf)>rf_limit:continue
                net={r:n for r,n in trial.items() if r in v}
                print('share',w,q,inv,'nodes',len(net),flush=True)
                break
        else:
            print('saturated',tests,'nodes',len(net),m.check(y,1))
            return net

if __name__=='__main__':
    ref,table,src,dst=map(Path,sys.argv[1:5])
    m=Symbolic(ref,table)
    net=merge(m,parse(src),*map(int,sys.argv[5:]))
    save(net,dst)
