"""Try individual Espresso functions on top of the previous multilevel MUX network."""
from espresso_pla import model
from symbol_fit import parse, refit, save, Path, sys

def hybrid(m,net,donor,limit,reverse):
    _,_,esp=m.evaluate(donor)
    vals,d,y=m.evaluate(net)
    original=y
    for i in sorted(range(73),key=lambda i:d[f'o{i}'],reverse=reverse):
        if y[i]==esp[i] or i==69:continue
        q=f'o{i}'
        banned={q}
        for w in sorted(net,key=d.get):
            if banned.intersection(net[w][0]):banned.add(w)
        # Leave the exclusive fan-in cone free for removal before trying a tie.
        private={q}
        for w in sorted(net,key=d.get,reverse=True):
            if w not in m.outputs and all(r in private for r,(p,t) in net.items() if w in p):
                private.add(w)
        for avoid in (private,set()):
            pool=[r for r in vals if r not in banned and r not in avoid and d[r]<limit
                  and vals[r] not in (esp[i],m.b.lut(1,(esp[i],)))]
            pool.sort(key=lambda r:(r not in net[q][0],d[r],r))
            alt=refit(m.b,esp[i],1,pool,vals,90)
            if not alt:continue
            trial={**net,q:alt}
            try:v,depth,out=m.evaluate(trial)
            except AssertionError:continue
            if max(depth[f'o{j}'] for j in m.rf)>limit:continue
            if any(out[j]!=y[j] for j in range(73) if j!=i):continue
            net={k:sub for k,sub in trial.items() if k in v}
            vals,d,y=v,depth,out
            print('replaced',q,alt,len(net)+33)
            break
    print('total, RF depth, changed from seed',len(net)+33,max(d[f'o{i}'] for i in m.rf),
          [i for i in range(73) if y[i]!=original[i]])
    return net

if __name__=='__main__':
    seed,donor,dest=map(Path,sys.argv[1:4])
    m=model('all')
    net=hybrid(m,parse(seed),parse(donor),int(sys.argv[4]),bool(int(sys.argv[5])))
    save(net,dest)
