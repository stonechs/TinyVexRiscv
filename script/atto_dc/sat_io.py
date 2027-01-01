"""Incremental SAT over Yosys AIG edges. Driver literals are LSB first."""
from cut import *
import csv,re,itertools
sys.path.insert(0,str(work/'vendor'))
from pysat.solvers import Solver
def readcsv(name):
    with (doc/('window_'+name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def save(name,keys,rows):
    with (doc/('window_'+name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow(keys)
        wr.writerows(rows)
class Sat:
    def __init__(self):
        self.n=1
        self.db=Solver(name='cadical195')
        self.db.add_clause([1])
        self.cache={}
    def new(self):
        self.n+=1
        return self.n
    def both(self,a,b):
        if a==1 or a==b:return b
        if b==1:return a
        if a==-1 or b==-1 or a==-b:return -1
        key=tuple(sorted((a,b)))
        if key not in self.cache:
            r=self.new()
            self.db.add_clause([-a,-b,r])
            self.db.add_clause([a,-r])
            self.db.add_clause([b,-r])
            self.cache[key]=r
        return self.cache[key]
    def join(self,lits):
        r=1
        for i in lits:r=self.both(i,r)
        return r
    def mux(self,s,t,f):
        if t==f:return t
        return -self.both(-self.both(s,t),-self.both(-s,f))
    def xor(self,a,b):return self.mux(a,-b,b)
    def load(self,file,bind=None):
        lines=iter((work/(file+'.aag')).read_text().splitlines())
        hdr=next(lines).split()
        m,ni,nl,no,na=map(int,hdr[1:])
        assert nl==0
        data=[int(next(lines)) for _ in range(ni)]
        out=[int(next(lines)) for _ in range(no)]
        gates=[tuple(map(int,next(lines).split())) for _ in range(na)]
        symbols={}
        for l in lines:
            if l=='c':break
            k,v=l.split(' ',1)
            symbols[k]=v
        nodes={0:-1}
        def lit(i):return -nodes[i-1] if i&1 else nodes[i]
        self.ports={}
        for i,u in enumerate(data):
            name=symbols['i'+str(i)]
            nodes[u]=bind[name] if bind and name in bind else self.new()
            self.ports[name]=nodes[u]
        for u,a,b in gates:nodes[u]=self.both(lit(a),lit(b))
        return {symbols['o'+str(i)]:lit(e) for i,e in enumerate(out)}
    def cube(self,bits,pat):
        return self.join(l if c=='1' else -l for l,c in zip(bits,pat[::-1]) if c in '01')
    def allowed(self,bits,ws):
        def rec(i,vals):
            if not vals:return -1
            if len(vals)==1<<(16-i):return 1
            return self.mux(bits[i],rec(i+1,[v for v in vals if v>>i&1]),
                            rec(i+1,[v for v in vals if not v>>i&1]))
        return rec(0,ws)
    def selected(self,ls):
        v=set(self.db.get_model())
        return {i for i,l in enumerate(ls) if l in v}
    def model(self,ls):
        v=set(self.db.get_model())
        return sum(1<<i for i,k in enumerate(ls) if k in v)
    def sat(self,*args):
        return self.db.solve(assumptions=list(args))
labels=[]
for k,n in fields.items():
    labels += [k+('['+str(i)+']' if n>1 else '') for i in reversed(range(n))]
labels.reverse()
bits=range(width)
def textmask(m):return ''.join('X' if i in m else '.' for i in reversed(bits))
def maskvals(s):return {i for i,c in enumerate(s[::-1]) if c=='X'}
def names(v):return ' '.join(labels[i] for i in sorted(v,reverse=True))
def parts(row):
    data=''
    for k,n in list(fields.items())[1:]:
        q=row[k if k!='F3' or k in row else 'BR_F3']
        if q in ('Dnz','Uu','Uj','notR'):q='.'
        assert len(q)==n,(q,k)
        data+=q
    return data
def domain(s,w,normal):
    result=[]
    for j,r in enumerate(readcsv('pins')):
        g=r['组']
        if g[0]=='C':
            subset=[v for v in normal[g] if all(v>>int(i)&1==int(b) for i,b in re.findall(r'W(\d+)=(\d)',r['追加条件']))]
            assert len(subset)==int(r['W取值数'])
            key=s.allowed(w,subset)
        else:key=s.cube(w,r['Y'])
        result.append(key)
    return result
