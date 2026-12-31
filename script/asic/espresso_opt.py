"""D. Resubstitute and share LUTs with the same boundary care conditions as the PLA."""
from pathlib import Path
import sys
from espresso_pla import model
from symbol_fit import search, parse, save
from symbol_share import merge

def run(profile,src,dst):
    net=parse(src)
    for key,fn,args in [('fit',search,(-3,1,36)),('again',search,(2,1,48)),('share',merge,(1,1,10))]:
        m=model(profile)
        net=fn(m,net,*args)
        v,d,y=m.evaluate(net)
        out=Path(str(dst)+'_'+key+'.blif')
        save(net,out)
        print('RESULT',out,len(net)+33,max(d.values()),max(d[f'o{i}'] for i in m.rf),
              len(m.check(y,1)),[w for w,(p,t) in net.items() if len(p)==1 and t==2],flush=True)
        m.b.lut.cache_clear()

if __name__=='__main__':
    run(sys.argv[1],*map(Path,sys.argv[2:]))
