"""Pair two independent care witnesses to learn LUT4 supports at physical sinks."""
from phase617_cross import *
from phase617_local import descendants
from phase617_samples import Samples
from time import perf_counter

TOP=WORK/'exact'

def choose(conflicts,budget):
    """Bounded hitting set with bit-sliced cover and dominated columns removed."""
    if not conflicts:return ()
    size=max(map(int.bit_length,conflicts))
    cover=[0]*size
    for i,row in enumerate(conflicts):
        while row:
            bit=row&-row
            cover[bit.bit_length()-1]|=1<<i
            row-=bit
    @lru_cache(None)
    def visit(left,n):
        if not left:return ()
        if n==0:return
        mask=conflicts[(left&-left).bit_length()-1]
        seen=set()
        choices=[]
        while mask:
            bit=mask&-mask
            j=bit.bit_length()-1
            mask-=bit
            rest=left & ~cover[j]
            if not rest:return (j,)
            if n==1 or rest in seen:continue
            seen.add(rest)
            choices.append((rest.bit_count(),j,rest))
        tried=[]
        for _,j,rest in sorted(choices):
            if any(prev & rest == prev for prev in tried):continue
            tried.append(rest)
            tail=visit(rest,n-1)
            if tail is not None:return (j,)+tail
    return visit((1<<len(conflicts))-1,budget)

class Oracle:
    def __init__(self,v,raw,folder,targets,signals):
        self.trace=sorted(signals)
        self.ids={q:i for i,q in enumerate(self.trace)}
        self.probe={q:i for i,q in enumerate(sorted(targets))}
        self.calls=0
        prove(v,Net(raw),folder,probes=self.probe,trace=self.trace)
        self.samples=Samples(folder,self.ids,self.probe)
        self.p=subprocess.Popen(['z3','-in'],env=env(),cwd=folder,text=True,
                                stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.send('(set-option :produce-models true)\n(set-logic QF_BV)\n'+(folder/'trace.smt2').read_text())
        size=len(self.trace)
        for i in (0,1):
            self.send(f'(declare-fun s{i} () |compare_s|)(assert (|compare_h| s{i}))(assert (|compare_n bad| s{i}))')
            self.send(f'(define-fun t{i} () (_ BitVec {size}) (|compare_n taps| s{i}))')
        self.send(f'(define-fun diff () (_ BitVec {size}) (bvxor t0 t1))')
        self.send('(push 1)(assert (= (|compare_n probe| s0) (_ bv1023 10)))')
        assert not self.sat()
        self.send('(pop 1)')
    def send(self,s):
        self.p.stdin.write(s+'\n')
    def read(self):
        self.p.stdin.flush()
        s=self.p.stdout.readline().strip()
        assert s and not s.startswith('(error'),s
        return s
    def sat(self):
        self.calls+=1
        self.send('(check-sat)')
        r=self.read()
        assert r in ('sat','unsat'),r
        return r=='sat'
    def bit(self,w,t,val):
        j=self.ids[w]
        return f'(assert (= ((_ extract {j} {j}) {t}) #b{val}))'
    def fit(self,q,pool,limit):
        self.send('(push 1)')
        try:
            for k in (0,1):
                self.send(f'(assert (= (|compare_n probe| s{k}) (_ bv{self.probe[q]} 10)))')
                self.send(self.bit(q,f't{k}',k))
            conflict=[]
            for _ in range(limit):
                indices=choose(conflict,4)
                if indices is None:return
                pins=[pool[j] for j in indices]
                negative=self.samples.conflict(q,pins,pool)
                if negative:
                    for d in negative:
                        if not d:return
                        conflict=[c for c in conflict if (c&d)!=d]
                        conflict.append(d)
                    conflict.sort(key=int.bit_count)
                    continue
                self.send('(push 1)')
                for w in pins:self.send(self.bit(w,'diff',0))
                if not self.sat():
                    self.send('(pop 1)')
                    # Enumerate rows with a care-ON witness. ON and OFF
                    # projections on these pins have just proved disjoint.
                    self.send('(pop 1)(push 1)')
                    self.send(f'(assert (= (|compare_n probe| s1) (_ bv{self.probe[q]} 10)))')
                    self.send(self.bit(q,'t1',1))
                    if not pins:pins=[pool[0]]
                    t=0
                    for i in range(1<<len(pins)):
                        self.send('(push 1)')
                        for j,w in enumerate(pins):self.send(self.bit(w,'t1',(i>>j)&1))
                        if self.sat():t|=1<<i
                        self.send('(pop 1)')
                    return pins,t
                self.send('(get-value (diff))')
                result=self.read()
                while result.count('(')!=result.count(')'):result+=self.read()
                self.send('(pop 1)')
                token=re.search(r'#([bx])([a-fA-F0-9]+)',result)
                assert token,result[:100]
                diff=int(token[2],2 if token[1]=='b' else 16)
                d=sum(1<<i for i,w in enumerate(pool) if diff>>self.ids[w]&1)
                if not d:return
                conflict=[c for c in conflict if (c&d)!=d]
                conflict.append(d)
                conflict.sort(key=int.bit_count)
        finally:
            self.send('(pop 1)')
    def close(self):
        self.send('(exit)')
        self.p.stdin.close()
        assert self.p.wait()==0

def setup(raw,folder):
    v=Net(raw)
    uses=load_map(v)
    locked=protected(v)
    # Exclude loader logic and all controls that feed a non-LUT primitive.
    candidates={w for w,(n,p,t) in v.logic.items() if n.startswith(CPU) and
                v.cells[n][0].startswith('LUT') and w not in locked and uses[w]
                and None not in uses[w] and not locked.intersection(uses[w])
                and not any(x.startswith('loader') for x in p)}
    targets={q for w in candidates for q in uses[w]}
    _,pc,_,_=expanded(REF/'audit')
    signals=set(BANKS+[pc,RSP]+v.q)
    for w,(n,p,t) in v.logic.items():
        if n.startswith(CPU) and v.cells[n][0].startswith('LUT'):
            signals.add(w)
        if w in candidates or w in targets:signals.update(p)
    signals.update(targets)
    signals-={'GND','VCC'}
    print('oracle',len(candidates),len(targets),len(signals),flush=True)
    return v,uses,candidates,Oracle(v,raw,folder,targets,signals)

def search(base,key,limit=50,focused=False,extended=False):
    folder=TOP/key
    if (RUN/key).exists() or folder.exists():
        raise FileExistsError(f'Use a fresh experiment name: {key}')
    raw=(RUN/base/'F2.v').read_text().replace('__H__','/')
    golden=expanded(REF/'audit')[0]
    v,uses,candidates,sat=setup(raw,folder)
    start=perf_counter()
    # Full combinational fanout includes dedicated muxes and carry logic.
    graph=defaultdict(set)
    for w,(_,p,_) in v.logic.items():
        for a in p:graph[a].add(w)
    @lru_cache(None)
    def depth(q):
        if q not in v.logic:return 0
        return 1+max(map(depth,v.logic[q][1]))
    @lru_cache(None)
    def neighborhood(q):
        if q not in v.logic:return frozenset([q])
        return frozenset([q]).union(*(neighborhood(x) for x in v.logic[q][1]))
    order=sorted(candidates,key=lambda w:(len(set(uses[w])),depth(w),w))
    controls=set()
    if extended:
        controls=set(expanded(RUN/base/'audit')[2])
        order=[w for w in order if w in controls]
    plans=[]
    for i,w in enumerate(order):
        if i%10==0:print('search',i,len(plans),sat.calls,round(perf_counter()-start,1),flush=True)
        edits={w:None}
        skip=descendants(graph,w)
        for q in sorted(set(uses[w])):
            local=set(v.logic[w][1]+v.logic[q][1])
            pool=[x for x in sat.trace if x not in skip and not x.startswith('loader')
                  and (x in local or (extended and x in controls and depth(x)<=depth(q)+2) or (depth(x)<=depth(q)+1 and
                  (x.startswith(CPU) or x in BANKS or x in v.q)))]
            if focused:
                # Rank by overlap of local fanins and transitive cones.
                def cost(x):
                    p=set(v.logic[x][1]) if x in v.logic else {x}
                    a,b=neighborhood(x),neighborhood(q)
                    if extended:
                        return (x not in local,-len(a&b)/len(a|b),-len(p&local),depth(x),x)
                    return (x not in local,-len(p&local),-len(a&b)/len(a|b),depth(x),x)
                pool.sort(key=cost)
                pool=pool[:40 if extended else 26]
            else:
                pool.sort(key=lambda x:(x not in local,depth(x),x))
                pool=pool[:125]
            fit=sat.fit(q,pool,limit)
            if not fit:break
            edits[q]=fit
        else:
            print('plan',w,len(edits)-1,flush=True)
            plans.append(edits)
    sat.close()
    (folder/'plans.json').write_text(json.dumps(plans,indent=1))
    print('searched',len(order),len(plans),sat.calls,round(perf_counter()-start,1),flush=True)
    apply(raw,plans,folder,key,golden)

def apply(raw,plans,folder,key,golden):
    changed=set()
    used=set()
    for i,edits in enumerate(plans):
        w=next(iter(edits))
        inputs={x for fit in edits.values() if fit for x in fit[0]}
        if changed.intersection(edits) or inputs.intersection(changed) or w in used:continue
        trial=write_candidate(raw,Net(raw),edits)
        d=folder/str(i)
        try:prove(golden,Net(trial),d)
        except subprocess.CalledProcessError:
            if 'proof did fail' not in (d/'sinks.log').read_text():raise
            print('rejected',w,flush=True)
            continue
        changed.update(edits)
        used.update(inputs)
        raw=trial
        print('accepted',w,flush=True)
        (d/'edits.json').write_text(json.dumps(edits))
    export(key,raw)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    search(*sys.argv[1:3],int(sys.argv[3]) if len(sys.argv)>3 else 50,
           '--focused' in sys.argv or '--extended' in sys.argv,'--extended' in sys.argv)
