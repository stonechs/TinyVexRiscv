"""Refine the certified rectangular masks without taking back an existing X."""
from collections import defaultdict
from functools import lru_cache
import time
from sat_io import *
from tables import normal,vec

pins=readcsv('pins')
original=readcsv('joint')
seed=[maskvals(r['联合86']) for r in original]
def members(j):
    r=pins[j]
    extra=re.findall(r'W(\d+)=(\d)',r['追加条件'])
    ws=sorted(v for v in normal[r['组']] if all(v>>int(i)&1==int(b) for i,b in extra))
    assert len(ws)==int(r['W取值数'])
    return ws

class Audit:
    def __init__(self,engine):
        s=self.s=Sat()
        s.db.delete()
        s.db=Solver(name=engine,bootstrap_with=[[1]])
        self.bad=s.load('audit')['bad']
        self.w=[s.ports[f'w[{i}]'] for i in range(32)]
        self.f=[s.ports[f'flip[{i}]'] for i in bits]
        # Freeze the circuit before adding domain/assumption clauses.
        self.inputs=list(s.ports.values())
        self.gates=[(a,b,c) for (a,b),c in s.cache.items()]
        self.keys=domain(s,self.w,normal)

    def unsafe(self,key,free):
        return self.s.sat(self.bad,key,*[-v for i,v in enumerate(self.f) if i not in free])

    def replay(self,packed):
        # Evaluate the same SAT witness at all halfwords of this row.
        # A 1 is a concrete counterexample. A 0 must still be queried by SAT.
        model=set(self.s.db.get_model())
        val=[0]*(2*self.s.n+2)
        val[1]=-1
        for x in self.inputs:
            val[x]=-(x in model)
            val[-x]=~val[x]
        for x,column in zip(self.w,packed):
            val[x],val[-x]=column,~column
        for a,b,c in self.gates:
            val[c]=val[a]&val[b]
            val[-c]=~val[c]
        return val[self.bad]

    def compressed(self,j):
        ws=members(j)
        packed=[sum((x>>i&1)<<k for k,x in enumerate(ws)) for i in range(16)]
        full=(1<<len(ws))-1
        @lru_cache(None)
        def domain_for(m):
            if m==full:return self.keys[j]
            return self.s.allowed(self.w,[v for k,v in enumerate(ws) if m>>k&1])
        groups={frozenset(seed[j]):full}
        for i in bits:
            if i in seed[j]:continue
            nxt={}
            for old,scope in groups.items():
                trial=old|{i}
                left=scope
                while left and self.unsafe(domain_for(left),trial):
                    hit=self.replay(packed)&left
                    assert hit
                    left^=hit
                if left:nxt[trial]=left
                if scope!=left:nxt[old]=scope^left
            groups=nxt
        for free,m in groups.items():
            assert not self.unsafe(domain_for(m),free)
            yield free,[x for k,x in enumerate(ws) if m>>k&1]

def search():
    start=time.time()
    a=Audit('cadical195')
    rows=[]
    for j in range(42):
        groups=list(a.compressed(j))
        for free,words in groups:
            rows.append([j,sorted(free),words])
        print(j,len(groups),sum(len(free-seed[j])*len(ws) for free,ws in groups),round(time.time()-start,1),flush=True)
    import json
    (work/'fine-c.json').write_text(json.dumps(rows))
if __name__=='__main__':search()
