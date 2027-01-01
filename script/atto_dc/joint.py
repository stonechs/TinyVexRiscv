"""Find all inclusion-minimal conflicting flip sets per class."""
from sat_io import *
from tables import normal,ctrl
import json,time
def solve():
    solver=Sat()
    out=solver.load('audit')
    db=solver.db
    flip=[solver.ports[f'flip[{i}]'] for i in bits]
    w=[solver.ports[f'w[{i}]'] for i in range(32)]
    rows=readcsv('pins')
    keys=domain(solver,w,normal)
    req=[dict(zip(readcsv('controls')[0].keys(),r)) for r in ctrl]
    start=time.time()
    for j,(r,key) in enumerate(zip(rows,keys)):
        assert solver.sat(key) and not solver.sat(key,out['bad'],*[-u for u in flip])
        seed=maskvals(parts(req[j]))
        def query(m,unit=False):
            a=[key,out['bad']]+[-flip[i] for i in bits if i not in m]
            if unit:a.extend(flip[i] for i in m)
            if not db.solve(assumptions=a):return None
            return solver.selected(flip)
        def witness():
            return [f'{solver.model(w):08x}',*[f'{solver.model([solver.ports[f"{k}[{i}]"] for i in range(n)]):0{(n+3)//4}x}' for k,n in [('ra',32),('rb',32),('rc',32),('rd',32),('pc',12)]],solver.model([solver.ports['carry']])]
        single={}
        for i in bits:
            if query({i},True):single[i]=witness()
        free=set(bits)-set(single)
        # One selector guards all blocking clauses for this class only.
        guard=solver.new()
        conflicts=[]
        fixed=[-flip[i] for i in single]
        while db.solve(assumptions=[guard,key,out['bad']]+fixed):
            mask=solver.selected(flip)
            for i in sorted(mask):
                if i not in mask:continue
                sub=query(mask-{i})
                if sub is not None:mask=sub
            assert len(mask)>1 and query(mask,True)==mask
            conflicts.append([sorted(mask),witness()])
            db.add_clause([-guard]+[-flip[i] for i in sorted(mask)])
        db.add_clause([-guard])
        # Restrict Y on the native path. Maximize 54 control X's first, then Y.
        edges=[set(m) for m,_ in conflicts]
        assert not seed-free and not any(e<=seed for e in edges)
        assert query(seed) is None
        from functools import lru_cache
        @lru_cache(None)
        def best(todo):
            if not todo:return ()
            e=min(todo,key=lambda i:len(edges[i]-seed))
            def cost(q):
                return (sum(i<54 for i in q),len(q),q)
            return min((tuple(sorted((i,)+best(tuple(k for k in todo if i not in edges[k]))))
                        for i in sorted(edges[e]-seed)),key=cost)
        pool=free if r['组'].startswith('C') else free&set(range(54))
        block=best(tuple(k for k,e in enumerate(edges) if e<=pool))
        keep=pool-set(block)
        assert seed<=keep and query(keep) is None
        record=dict(single=single,conflicts=conflicts,seed=sorted(seed),keep=sorted(keep))
        (work/f'row{j}.json').write_text(json.dumps(record))
        print(j,r['指令'],len(free),len(conflicts),'old unsafe',len(seed-free),round(time.time()-start,1),flush=True)
if __name__=='__main__':solve()
