"""Extract the exact 73 post-swap functions of the ordinary 204 LUT decoder."""
from functools import lru_cache
from pathlib import Path
import csv
import sys
from rvc_dc_route import cone,PNR,CPU
from state6_timing import bits

class Diagram:
    def __init__(self):
        self.nodes=[(99,0,0),(99,1,1)]
        self.index={}

    def node(self,i,a,b):
        if a==b: return a
        k=i,a,b
        if k not in self.index:
            self.index[k]=len(self.nodes)
            self.nodes.append(k)
        return self.index[k]

    @lru_cache(None)
    def lut(self,t,ins):
        i=min(self.nodes[j][0] for j in ins)
        if i==99:
            return (t>>sum(j<<k for k,j in enumerate(ins)))&1
        def step(b):
            return self.lut(t,tuple(self.nodes[j][1+b] if self.nodes[j][0]==i else j for j in ins))
        return self.node(i,step(0),step(1))

    @lru_cache(None)
    def deps(self,n):
        if n<2: return frozenset()
        i,a,b=self.nodes[n]
        return frozenset([i])|self.deps(a)|self.deps(b)

    @lru_cache(None)
    def vector(self,n):
        if n<2: return ALL*n
        i,a,b=self.nodes[n]
        if i>=16: return self.vector(a)
        return (self.vector(a)&~VARS[i])|(self.vector(b)&VARS[i])

ALL=(1<<65536)-1
VARS=[(ALL//((1<<(1<<i))+1))<<(1<<i) for i in range(16)]
NATIVE=VARS[0]&VARS[1]
SHORT=ALL^NATIVE

def extract(ref,b=None,expected=204):
    v,pc,g,users=cone(ref)
    outputs=sorted(users)
    assert (len(g),len(outputs),sum(map(len,users.values())))==(expected,73,278)
    b=b or Diagram()
    vals={f'system_instructionRam_io_loaderRead[{i}]':i for i in range(32)}
    @lru_cache(None)
    def fn(w,half):
        if w==pc: return half
        if w in ('GND','VCC'): return int(w=='VCC')
        if w in vals: return b.node(vals[w]^(16*half),0,1)
        _,args,t=v.logic[w]
        return b.lut(t,tuple(fn(q,half) for q in args))
    roots=[fn(w,0) for w in outputs]
    for i,w in enumerate(outputs):
        assert roots[i]==fn(w,1),w
    short=b.lut(7,(b.node(0,0,1),b.node(1,0,1)))
    assert all(all(k<16 for k in b.deps(b.lut(8,(n,short)))) for n in roots)
    return v,pc,g,users,b,fn,roots


if __name__=='__main__':
    v,pc,g,users,b,fn,y=extract(Path(sys.argv[1]))
    print('nodes',len(b.nodes))
    for i,n in enumerate(y):
        a=b.deps(n)
        if any(k>=16 for k in a):
            print(i, [k for k in sorted(a) if k>=16], 'compressed extra',sorted(k for k in b.deps(b.lut(8,(n,b.lut(7,(b.node(0,0,1),b.node(1,0,1)))))) if k>=16))
