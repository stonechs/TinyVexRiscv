"""Symbolic native witness coverage. Signed ROBDD edges use +/-1 for constants."""
from split_dc import *


class Diagram:
    join, mux, xor, cube = Sat.join, Sat.mux, Sat.xor, Sat.cube

    def __init__(self, audit):
        self.audit = audit
        self.nodes = {1:(32,1,1), -1:(32,-1,-1)}
        self.unique = {}
        self.cache = {}
        self.lits = {1:1, -1:-1}
        self.w = [self.node(i,-1,1) for i in range(32)]

    def node(self,i,l,h):
        if l == h:return l
        if h < 0:return -self.node(i,-l,-h)
        key = i,l,h
        if key not in self.unique:
            v = len(self.unique)+2
            self.unique[key] = v
            self.nodes[v] = key
            self.nodes[-v] = i,-l,-h
        return self.unique[key]

    def both(self,x,y):
        if x == 1 or x == y:return y
        if y == 1:return x
        if x == -1 or y == -1 or x == -y:return -1
        if x > y:x,y = y,x
        if (x,y) not in self.cache:
            i,l,h = self.nodes[x]
            j,a,b = self.nodes[y]
            if i < j:a = b = y
            if j < i:l = h = x
            self.cache[x,y] = self.node(min(i,j),self.both(l,a),self.both(h,b))
        return self.cache[x,y]

    def lit(self,x):
        if x not in self.lits:
            i,l,h = self.nodes[x]
            v = self.audit.s.mux(self.audit.w[i],self.lit(h),self.lit(l))
            self.lits[x],self.lits[-x] = v,-v
        return self.lits[x]

    @lru_cache(None)
    def count(self,x,start=0):
        if abs(x)==1:return (1<<(32-start)) if x==1 else 0
        i,l,h = self.nodes[x]
        return (self.count(l,i+1)+self.count(h,i+1))<<(i-start)

    def replay(self,columns):
        a = self.audit
        model = a.s.db.get_model()
        val = [0]*(2*(a.gates[-1][2]+1))
        val[1],val[-1] = 1,-1
        for x in a.inputs:
            assert abs(model[x-1]) == x
            v = 1 if model[x-1]>0 else -1
            val[x],val[-x] = v,-v
        for x,v in zip(a.w,columns):
            val[x],val[-x] = v,-v
        both = self.both
        for x,y,z in a.gates:
            v = both(val[x],val[y])
            val[z],val[-z] = v,-v
        return val[a.bad]

    def search(self,j,c,n,old):
        a = self.audit
        base = self.both(self.cube(self.w,pins[j]['Y']),predicate(self,self.w,c))
        assert self.count(base)==n
        key = a.s.both(a.keys[j],predicate(a.s,a.w,c))
        assert not a.s.sat(key,-self.lit(base)) and not a.s.sat(self.lit(base),-key)
        columns = [1 if self.both(base,-v)==-1 else -1 if self.both(base,v)==-1 else v for v in self.w]
        groups = {frozenset(old):base}
        for i in range(54):
            if i in old:continue
            nxt = {}
            for mask,scope in groups.items():
                trial = mask|{i}
                left = scope
                while left!=-1 and a.unsafe(self.lit(left),trial):
                    hit = self.replay(columns)
                    rest = self.both(left,-hit)
                    assert rest!=left
                    left = rest
                if left!=-1:nxt[trial] = left
                if left!=scope:nxt[mask] = self.both(scope,-left)
            groups = nxt
        for mask,scope in groups.items():
            assert not a.unsafe(self.lit(scope),mask)
        return groups


def infer(b,groups,old):
    base = -b.join(-v for v in groups.values())
    axes = []
    for i in sorted(set().union(*groups)-old):
        target = -b.join(-v for m,v in groups.items() if i in m)
        for side in (target,b.both(base,-target)):
            pat = []
            for k in reversed(range(32)):
                x = b.w[k]
                if b.both(base,x)==-1 or b.both(base,-x)==-1:continue
                if b.both(side,x)==-1:pat.append((k,0))
                if b.both(side,-x)==-1:pat.append((k,1))
            if not pat:continue
            p = tuple(k for k,_ in pat)
            val = int(''.join(str(v) for _,v in pat),2)
            axis = binary(p,val)
            if b.both(base,predicate(b,b.w,[axis[0]]))==side:
                if axis not in axes:axes.append(axis)
                break
        else:raise ValueError(labels[i])
    for extra in product(*axes):
        region = b.both(base,predicate(b,b.w,extra))
        if region==-1:continue
        mask, = [m for m,v in groups.items() if b.both(region,v)!=-1]
        # Drop redundant tests such as rs2==1 & rs2!=2.
        terms = list(extra)
        for term in extra:
            rest = [t for t in terms if t!=term]
            if b.both(base,predicate(b,b.w,rest))==region:
                terms = rest
        yield terms,b.count(region),mask


def generate(engine='cadical195'):
    a = Audit(engine)
    results = []
    for k,(j,c,n,old) in enumerate(refined()):
        if j<42:
            results.append((j,c,n,sorted(old)))
            continue
        b = Diagram(a)
        groups = b.search(j,c,n,old)
        if len(groups)>1:print(k,pins[j]['组'],flush=True)
        rows = list(infer(b,groups,old))
        assert sum(num for _,num,_ in rows)==n
        for extra,num,mask in rows:
            if mask!=old:print(describe(extra),num,names(mask-old),flush=True)
            results.append((j,c+list(extra),num,sorted(mask)))
        b.count.cache_clear()
    return json.dumps(results)


if __name__=='__main__':
    (work/'native-dc.json').write_text(generate())
