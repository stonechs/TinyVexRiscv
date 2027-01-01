"""Fast projection of a fixed witness. Z3 independently checks all final masks."""
from ctypes import CDLL, c_int, POINTER, byref
from functools import lru_cache
from pathlib import Path


class Engine:
    def __init__(self, ob):
        self.lib = CDLL(str(Path('build/fast.dll').resolve()))
        assert all(t in (1,8) for _,t,_ in ob.order)
        self.size = 1+max([w for w,t,p in ob.order]+[w for arr in ob.ports.values() for w in arr])
        self.count = len(ob.order)
        self.gates = (c_int*(3*self.count))(*(x for w,t,p in ob.order for x in
                      (w,int(p[0]),int(p[1]) if t==8 else -1)))
        self.target = ob.ports['bad'][0]

    def run(self,b,tmp,leaves):
        signals = (c_int*self.size)()
        for q,v in leaves.items():
            signals[int(q)]=v
        n = len(tmp.nodes)
        orig = (c_int*(3*n))(*(i for node in tmp.nodes for i in node))
        out = POINTER(c_int)()
        r = self.lib.calculate(n,orig,self.count,self.gates,self.target,self.size,signals,byref(out))
        if r<0:
            raise RuntimeError('Projection exceeded native arena')
        @lru_cache(None)
        def copy(k):
            if k<2:
                return k
            return b.node(out[3*k],copy(out[3*k+1]),copy(out[3*k+2]))
        value=copy(r)
        copy.cache_clear()
        tmp.lut.cache_clear()
        return value
