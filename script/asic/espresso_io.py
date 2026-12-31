"""Re-express ABC buffer aliases as LUTs while preserving all observed bits."""
from espresso_pla import model
from symbol_fit import parse, refit, save, Path, sys

def restore(m,net):
    for w,(p,t) in list(net.items()):
        if len(p)!=1 or t!=2:continue
        vals,d,y=m.evaluate(net)
        ban={vals[w],m.b.lut(1,(vals[w],))}
        pool=[r for r in vals if vals[r] not in ban and d[r]<d[w]]
        pool.sort(key=lambda r:(d[r],r))
        alt=refit(m.b,vals[w],1,pool,vals,120)
        if not alt and p[0] in m.inputs:
            # A swap input can itself implement the relaxed function. Forward it
            # internally, and reconstruct the original pin for external loads.
            i=int(w[1:])
            net={r:([p[0] if a==w else a for a in pins],tt) for r,(pins,tt) in net.items()}
            pool=sorted((r for r in vals if r!=w),key=lambda r:(d[r],r))
            alt=refit(m.b,m.y[i],1,pool,vals,120)
            y[i]=m.y[i]
        assert alt,(w,p)
        print(w,p,alt)
        net[w]=alt
        new,_,yy=m.evaluate(net)
        assert y==yy
        net={r:q for r,q in net.items() if r in new}
    return net

if __name__=='__main__':
    m=model(sys.argv[1])
    for path in map(Path,sys.argv[2:]):
        net=restore(m,parse(path))
        save(net,path.with_name(path.stem+'_io.blif'))
        print(path,len(net)+33)
