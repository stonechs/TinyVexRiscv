"""Summarize coverage per bit, counting words and distinct compressed encodings separately."""
import csv
import json
from pathlib import Path
import sys
from functools import lru_cache
from symbol_care import count,Solver,Diagram
from symbol_fit import Symbolic,parse
from word_net import SHORT

def report(ref,table,blif,out):
    m=Symbolic(ref,table)
    b=m.b
    actual=m.evaluate(parse(blif))[2]
    data=json.loads(table.read_text())
    @lru_cache(None)
    def transfer(n):
        if n<2:return n
        i,l,h=data['nodes'][n]
        return b.node(i,transfer(l),transfer(h))
    old=Path(__file__).resolve().parents[2]/'docs/asic_reports/asic_v6.1.2_word/outputs.csv'
    prev=list(csv.DictReader(old.open()))
    def parts(n):
        a=b.lut(8,(n,m.ct))
        assert all(i<16 for i in b.deps(a))
        return (b.vector(n)&SHORT).bit_count(),count(b,b.lut(8,(n,m.nt)))
    rows=[]
    with out.open('w',newline='') as f:
        wr=csv.writer(f)
        wr.writerow('index net old_short old_native single_short single_native joint_short joint_native change_short change_native joint_support'.split())
        for i,q in enumerate(m.o):
            assert prev[i]['net']==q
            oldc=int(prev[i]['joint_dc_short_rows'])
            oldn=int(prev[i]['joint_dc_native_low_halfwords'])<<16
            delta=b.lut(6,(m.y[i],actual[i]))
            row=[oldc,oldn,*parts(b.lut(1,(transfer(data['single'][i]),))),*parts(m.dc[i]),*parts(delta)]
            rows.append(row)
            wr.writerow([i,q,*row,' '.join(map(str,sorted(b.deps(m.dc[i]))))])
    print('sums',list(map(sum,zip(*rows))))
    print('changed',[i for i,x in enumerate(rows) if any(x[6:])])
    print('joint upper support',sum(any(k>=16 for k in b.deps(d)) for d in m.dc))
    print('joint conflicts',sum(x[2:4]!=x[4:6] for x in rows))

def compact(folder,table,out):
    # Archive only reachable BDD nodes. Check the full joint relation in a fresh solver.
    data=json.loads(table.read_text())
    b=Diagram()
    @lru_cache(None)
    def transfer(n):
        if n<2:return n
        i,l,h=data['nodes'][n]
        return b.node(i,transfer(l),transfer(h))
    single=list(map(transfer,data['single']))
    care=list(map(transfer,data['care']))
    assert len(single)==len(care)==73
    z=Solver(folder,b)
    for i,n in enumerate(care):
        assert b.lut(2,(single[i],n))==0
        z.send(f'(assert (=> (= ((_ extract {i} {i}) flips) #b1) (not {z.expr(n)})))')
    assert z.query('true') is None
    z.close()
    obj={'nodes':b.nodes,'single':single,'care':care}
    out.write_text(json.dumps(obj,separators=(',',':'))+'\n')
    print('Joint proof UNSAT, BDD nodes',len(b.nodes))

if __name__=='__main__':
    if sys.argv[1]=='controls':
        # The old classifier is used only to measure its marginal effect.
        from word_map import Model
        ref,old,out=map(Path,sys.argv[2:])
        out.mkdir(exist_ok=False,parents=True)
        m=Model(ref,old)
        care=[m.b.lut(1,(d,)) for d in m.dc]
        (out/'classes.json').write_text(json.dumps(dict(nodes=m.b.nodes,care=care)))
        (out/'strict.json').write_text(json.dumps(dict(nodes=[],care=[1]*73)))
    elif sys.argv[1]=='compact':
        compact(*map(Path,sys.argv[2:]))
    else:
        report(*map(Path,sys.argv[1:]))
