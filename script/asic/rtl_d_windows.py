"""D5 bounded multi-node factoring; D6 exact two-LUT cascade synthesis on cuts."""
from itertools import combinations
from collections import defaultdict
import subprocess
from rvc_care import env
from rtl_d_model import *

def windows(m,net,size):
    loads=defaultdict(set)
    for w,(p,_) in net.items():
        for q in p:loads[q].add(w)
    def expand(root,inside):
        leaves=set(q for x in inside for q in net[x][0])-inside
        if len(inside)==size:
            if len(leaves)<=10:yield root,tuple(sorted(inside-{root})),tuple(sorted(leaves))
            return
        for q in sorted(leaves):
            if q in net and q not in m.outputs and loads[q]<=inside:
                yield from expand(root,inside|{q})
    for w in net:yield from dict.fromkeys(expand(w,{w}))

def table(m,v,root,leaves,care):
    b=m.b
    rows=[care]
    for k in leaves:
        rows=[b.lut(t,(a,v[k])) for t in (2,8) for a in rows]
    return [(x,int(bool(b.lut(8,(a,v[root]))))) for x,a in enumerate(rows) if a]

def pack(x,p):
    return sum((x>>j&1)<<i for i,j in enumerate(p))

def supports(n,exact,rows):
    # Any pair with opposite required values needs one distinguishing leaf.
    # Reject entire families of support sets before solving for LUT contents.
    if n<=4:
        yield tuple(range(n)),()
        return
    masks=sorted({i^j for i,v in rows if not v for j,w in rows if w},key=int.bit_count)
    needed=[]
    for mask in masks:
        if not any(m&mask==m for m in needed):needed.append(mask)
    hit=lambda mask:all(mask&m for m in needed)
    for a in combinations(range(n),4):
        allowed=range(n) if exact else tuple(i for i in range(n) if i not in a)
        ma=sum(1<<i for i in a)
        for c in combinations(allowed,min(3,len(allowed))):
            if hit(ma|sum(1<<i for i in c)):yield a,c

def factor(rows,a,c,exact):
    # Opposite outputs with identical direct inputs need different factor values.
    groups=defaultdict(lambda:[set(),set()])
    for x,y in rows:groups[pack(x,c)][y].add(pack(x,a))
    pairs=set()
    for off,on in groups.values():
        if off&on:return
        pairs.update((min(i,j),max(i,j)) for i in off for j in on)
    if not exact:
        # D5: disjoint support decomposition, two distinct cofactor classes.
        columns=defaultdict(dict)
        for x,y in rows:columns[pack(x,a)][pack(x,c)]=y
        kinds=[{},{}]
        tt=0
        for i,t in sorted(columns.items()):
            for j,k in enumerate(kinds):
                if all(k.get(x,v)==v for x,v in t.items()):
                    k.update(t)
                    tt|=j<<i
                    break
            else:return
    else:
        tt=solver.solve(pairs,1<<len(a))
        if tt is None:return
    result={}
    for x,y in rows:
        idx=pack(x,c)|((tt>>pack(x,a)&1)<<len(c))
        assert result.setdefault(idx,y)==y
    return tt,sum(v<<i for i,v in result.items())

class LocalSAT:
    def __init__(self):
        self.p=subprocess.Popen(['z3','-in'],env=env(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        self.n=0
        self.p.stdin.write('(set-logic QF_BV)\n(declare-const t (_ BitVec 16))\n')
    def solve(self,pairs,n):
        self.n+=1
        bit=lambda i:f'((_ extract {i} {i}) t)'
        s=''.join(f'(assert (distinct {bit(i)} {bit(j)}))' for i,j in sorted(pairs))
        self.p.stdin.write('(push 1)'+s+'(check-sat)\n')
        self.p.stdin.flush()
        r=self.p.stdout.readline().strip()
        assert r in ('sat','unsat'),r
        result=None
        if r=='sat':
            self.p.stdin.write('(get-value (t))\n')
            self.p.stdin.flush()
            result=int(re.search('#x([0-9a-f]+)',self.p.stdout.readline())[1],16)&((1<<n)-1)
        self.p.stdin.write('(pop 1)\n')
        return result
    def close(self):
        self.p.stdin.write('(exit)\n')
        self.p.stdin.close()
        assert self.p.wait()==0

def expanded(m,net,size,v,d,limit):
    for w,inside,leaves in windows(m,net,size):
        yield w,inside,leaves
        if not limit:continue
        excluded=set(inside)|{w}
        for q in sorted(net,key=d.get):
            if excluded.intersection(net[q][0]):excluded.add(q)
        seen=set(leaves)
        deps=m.b.deps(v[w])
        local={q for r in leaves if r in net for q in net[r][0]}
        choices=[q for q in v if q not in excluded|seen and d[q]<d[w] and m.b.deps(v[q])<=deps]
        choices.sort(key=lambda q:(q not in local,q not in m.outputs,d[q],q))
        for q in choices[:limit]:
            yield w,inside,leaves+(q,)

def optimize(m,net,exact,limit=0):
    global solver
    if exact:solver=LocalSAT()
    trials=checked=gain=0
    while True:
        v,d,y=m.evaluate(net)
        found=False
        sens={}
        for size in ([5,4,3] if exact else [4,3]):
            for w,inside,leaves in expanded(m,net,size,v,d,limit):
                checked+=1
                if checked%100==0:
                    print('checks',checked,trials,'size',len(net)+len(m.unchanged),flush=True)
                    if m.b.lut.cache_info().currsize>200000:m.b.lut.cache_clear()
                if w not in sens:sens[w]=m.sensitivity(net,y,w)
                rows=table(m,v,w,leaves,sens[w])
                if not rows:continue
                for a,c in supports(len(leaves),exact,rows):
                    trials+=1
                    fit=factor(rows,a,c,exact)
                    if fit is None:continue
                    tmp=net.copy()
                    for k in inside:del tmp[k]
                    u=inside[0]
                    tmp[u]=([leaves[i] for i in a],fit[0])
                    tmp[w]=([leaves[i] for i in c]+[u],fit[1])
                    try:
                        tmp=m.prune(tmp)
                        depth=m.evaluate(tmp)[1]
                    except AssertionError:continue
                    if max(depth[f'o{i}'] for i in m.rf)>max(d[f'o{i}'] for i in m.rf):continue
                    gain+=len(net)-len(tmp)
                    net=tmp
                    print('window',w,inside,len(net)+len(m.unchanged),flush=True)
                    found=True
                    break
                if found:break
            if found:break
        if not found:break
    if exact:solver.close()
    print('windows',checked,'supports',trials,'SAT instances',solver.n if exact else 0,'gain',gain)
    return net

if __name__=='__main__':
    src,dest=sys.argv[1:3]
    m=Cut('mapped','joint')
    result=optimize(m,json.loads(Path('build/'+src+'.json').read_text()),dest.startswith('d6'),int(sys.argv[3]) if len(sys.argv)>3 else 0)
    store('build/'+dest+'.json',result)
