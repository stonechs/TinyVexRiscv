"""Joint LUT4 resubstitution with exact per-word observability and learned distinguishing pairs."""
from functools import lru_cache
import csv
import json
from pathlib import Path
import sys
from word_net import extract
from word_map import Model,parse
from word_local import save

class Symbolic(Model):
    def __init__(self,ref,table):
        self.v,self.pc,self.g,self.u,self.b,self.fn,self.y=extract(ref)
        self.o=sorted(self.u)
        b=self.b
        self.x=[b.node(i,0,1) for i in range(32)]
        self.nt=b.lut(8,tuple(self.x[:2]))
        self.ct=b.lut(7,tuple(self.x[:2]))
        self.rf=[i for i,w in enumerate(self.o) if any('/ADB' in p for p in self.u[w])]
        data=json.loads(table.read_text())
        @lru_cache(None)
        def move(k):
            if k<2:return k
            i,a,z=data['nodes'][k]
            return b.node(i,move(a),move(z))
        self.care=list(map(move,data['care']))
        self.dc=[b.lut(1,(k,)) for k in self.care]
        assert len(self.care)==73
        self.inputs={f'b{i}':x if i<16 else b.lut(8,(x,self.nt)) for i,x in enumerate(self.x)}
        self.outputs=[f'o{i}' for i in range(73)]

    def evaluate(self,net,flip=None):
        values=self.inputs.copy()
        depth={k:0 for k in values}
        b=self.b
        def val(w):
            if w not in values:
                p,t=net[w]
                args=tuple(val(q) for q in p)
                r=b.lut(t,args)
                values[w]=b.lut(1,(r,)) if flip==w else r
                depth[w]=1+max(depth[q] for q in p)
            return values[w]
        y=list(map(val,self.outputs))
        if flip is None:self.check(y,1)
        return values,depth,y

    def sensitivity(self,net,y,w):
        b=self.b
        inv=self.evaluate(net,w)[2]
        c=0
        for d,a,z in zip(self.care,y,inv):
            if a!=z:c=b.lut(14,(c,b.lut(8,(d,b.lut(6,(a,z))))))
        return c

def choose(conflicts,budget):
    # Select up to four divisors separating every observed ON/OFF pair.
    if not conflicts:return ()
    if not budget or conflicts[0]==0:return None
    mask=conflicts[0]
    while mask:
        q=mask&-mask
        left=[c for c in conflicts if not c&q]
        rest=choose(left,budget-1)
        if rest is not None:return (q.bit_length()-1,)+rest
        mask^=q
    return None

def witness(b,a,z):
    x=y=0
    while a>1 or z>1:
        i,lo,hi=b.nodes[a]
        j,l,h=b.nodes[z]
        if i<j:l=h=z
        if j<i:lo=hi=a
        k=min(i,j)
        if lo and l:a,z=lo,l
        elif hi and h:a,z=hi,h;x|=1<<k;y|=1<<k
        elif hi:a,z=hi,l;x|=1<<k
        else:a,z=lo,h;y|=1<<k
    assert a==z==1
    return x,y

def refit(b,y,care,pool,values,limit):
    # Every failed candidate gives a necessary hitting constraint.
    on=b.lut(8,(care,y))
    off=b.lut(2,(care,y))
    if not on or not off:return
    roots=[values[w] for w in pool]
    @lru_cache(512)
    def pattern(word):
        s=0
        for i,r in enumerate(roots):
            while r>1:
                j,l,h=b.nodes[r]
                r=h if word>>j&1 else l
            s|=r<<i
        return s
    conflicts=[]
    for _ in range(limit):
        sel=choose(conflicts,4)
        if sel is None:return
        bins=[(on,off)]
        for j in sel:
            bins=[(b.lut(t,(a,roots[j])),b.lut(t,(z,roots[j])))
                  for t in (2,8) for a,z in bins]
        valid=True
        for a,z in bins:
            if a and z:
                valid=False
                x,y0=witness(b,a,z)
                d=pattern(x)^pattern(y0)
                if not d:return
                conflicts=[c for c in conflicts if c&d!=d]
                conflicts.append(d)
        if valid:
            return [pool[j] for j in sel],sum(1<<k for k,(a,z) in enumerate(bins) if a)
        conflicts.sort(key=int.bit_count)

def search(m,net,direction,extra,limit):
    b=m.b
    outputs=set(m.outputs)
    vals,depth,y=m.evaluate(net)
    while True:
        start=len(net)
        order=list(net)[::1 if direction>0 else -1]
        if abs(direction)>1:
            order.sort(key=lambda w:sum(w in p for p,t in net.values()),reverse=abs(direction)==2)
        for w in order:
            if w in outputs or w not in net:continue
            loads=[q for q,(p,t) in net.items() if w in p]
            trial=net.copy()
            del trial[w]
            excluded={w,*loads}
            for q in sorted(net,key=depth.get):
                if excluded.intersection(net[q][0]):excluded.add(q)
            for q in loads:
                c=m.sensitivity(net,y,q) if len(loads)==1 or abs(direction)>1 else 1
                near=set(net[w][0]+net[q][0])
                pool=[r for r in vals if r not in excluded and depth[r]<depth[q]+extra]
                if abs(direction)==3:
                    pool.sort(key=lambda r:(r not in outputs,depth[r],r not in near,r))
                else:
                    pool.sort(key=lambda r:(r not in near,depth[r],r))
                alt=refit(b,vals[q],c,pool,vals,limit)
                if not alt:break
                trial[q]=alt
            else:
                try:new=m.evaluate(trial)
                except AssertionError:continue
                vals,depth,y=new
                net={k:sub for k,sub in trial.items() if k in vals}
                print('removed',w,'nodes',len(net),len(b.nodes),flush=True)
            if b.lut.cache_info().currsize>220000:b.lut.cache_clear()
        if len(net)==start:break
    return net

if __name__=='__main__':
    ref,table,src,dst=map(Path,sys.argv[1:5])
    m=Symbolic(ref,table)
    net=search(m,parse(src),*map(int,sys.argv[5:8]))
    v,d,y=m.evaluate(net)
    save(net,dst)
    print(dst,len(net)+33,max(d[f'o{i}'] for i in m.rf),m.check(y,1),len(m.b.nodes))
