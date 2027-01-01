"""Cross-check truth tables, two-colouring and supports against independent enumeration."""
if not __debug__:
    raise RuntimeError("Python assertions required")
import sys,itertools,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'script/asic'))
from f2_windows import factors, supports
r=random.Random(43829)
def p(x,idx):
    return sum(((x>>j)&1)<<i for i,j in enumerate(idx))
def bipartite(rows,a,c):
    graph=[set() for _ in range(16)]
    by={}
    for x,y in rows:
        by.setdefault(p(x,c),[set(),set()])[y].add(p(x,a))
    for lo,hi in by.values():
        for x in lo:
            for y in hi:
                graph[x].add(y);graph[y].add(x)
    color={}
    for i in range(16):
        if i in color:continue
        color[i]=0
        stack=[i]
        while stack:
            x=stack.pop()
            for y in graph[x]:
                if y in color:
                    if color[y]==color[x]:return False
                else:color[y]=1-color[x];stack.append(y)
    return True

cases=0
for n,num in [(1,9),(2,81),(3,6561),(4,500),(5,250),(6,120),(7,60)]:
    if n<=3: tables=itertools.product(range(3),repeat=1<<n)
    else: tables=([r.randrange(3) for _ in range(1<<n)] for _ in range(num))
    for table in tables:
        rows=[(x,t) for x,t in enumerate(table) if t!=2]
        got=list(factors(rows,n))
        for a,c,lo,hi in got:
            for x,y in rows:
                out=(hi>>(p(x,c)|(((lo>>p(x,a))&1)<<len(c)) if a else p(x,c)))&1
                assert out==y,(n,a,c,x,y,out)
        if n>4:
            expected={(a,c) for a in itertools.combinations(range(n),4)
                        for c in itertools.combinations(range(n),3)
                        if len(set(a)|set(c))==n and bipartite(rows,a,c)}
            assert {(a,c) for a,c,lo,hi in got}==expected,(n,rows)
        else:assert len(got)==1
        cases+=1
    print('factors',n,'PASS',flush=True)
print('factor cases',cases,flush=True)
def brute(rows,n,count):
    out=set()
    minimal=[]
    for size in range(1,min(7,n)+1):
        for use in itertools.combinations(range(n),size):
            mask=sum(1<<k for k in use)
            if any(mask&m==m for m in minimal):continue
            def valid(idx):
                by={}
                for x,y,lo,hi in rows:
                    bits=(0,1) if idx is None else tuple(v for v,forbid in ((0,hi),(1,lo)) if not (forbid>>idx&1))
                    for v in bits:
                        key=(x&mask,v)
                        if key in by and by[key]!=y:return False
                        by[key]=y
                return True
            if valid(None):
                minimal.append(mask);out.add((use,None))
            if size<7:
                for i in range(count):
                    if valid(i):out.add((use,i))
    return out
for n in range(1,8):
    for _ in range(100):
        count=5
        rows=[]
        for x in range(1<<n):
            if r.random()<.35:continue
            lo=hi=0
            for i in range(count):
                v=r.randrange(3)
                if v==0:lo|=1<<i
                if v==1:hi|=1<<i
            rows.append((x,r.randrange(2),lo,hi))
        actual=set(supports(rows,n,count))
        expect=brute(rows,n,count)
        assert actual==expect,(n,actual-expect,expect-actual)
    print('supports',n,'PASS',flush=True)

# Construct positive cases with a known two-LUT decomposition.
r=random.Random(19001)
for n in (5,6,7):
    cases=0
    partitions=[(a,c) for a in itertools.combinations(range(n),4)
                for c in itertools.combinations(range(n),3) if len(set(a)|set(c))==n]
    for a,c in partitions:
        for _ in range(5):
            lo=r.getrandbits(16)
            hi=r.getrandbits(16)
            rows=[(x,(hi>>(p(x,c)|(((lo>>p(x,a))&1)<<3)))&1)
                  for x in range(1<<n) if r.random()>.3]
            result=list(factors(rows,n))
            assert (a,c) in [(aa,cc) for aa,cc,l,h in result]
            for aa,cc,l,h in result:
                for x,y in rows:
                    assert (h>>(p(x,cc)|(((l>>p(x,aa))&1)<<3)))&1==y
            cases+=1
    print(n,cases,'generated factorable PASS',flush=True)
