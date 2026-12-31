"""Recheck saved masks against fresh solver instances, without searching for LUTs."""
from rtl_d_care import Diagram,Solver,Path,json,csv,count
from rtl_d_model import Cut


def prove_mask(out,b,width,other,key,roots):
    assert len(roots)==width
    z=Solver(out,b,width,other)
    if key=='single':
        # At most one output can change. The all-zero vector must also be safe.
        z.send(f'(assert (= (bvand flips (bvsub flips (_ bv1 {width}))) (_ bv0 {width})))')
    for i,root in enumerate(roots):
        z.send(f'(assert (=> (= ((_ extract {i} {i}) flips) #b1) (not {z.expr(root)})))')
    assert z.query('true') is None
    z.close()


def check(stage,width,other,*,out=None):
    out=out or Path('build')/stage
    b=Diagram()
    tables=[]
    for key in ('single','joint'):
        obj=json.loads((out/(key+'.json')).read_text())
        assert obj['names']==json.loads((out/'names.json').read_text())
        ids=[0,1]
        for i,l,h in obj['nodes'][2:]:ids.append(b.node(i,ids[l],ids[h]))
        roots=[ids[x] for x in obj['care']]
        with (out/(key+'.csv')).open() as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==len(roots)==len(obj['names'])==width
        for i,(row,root) in enumerate(zip(rows,roots)):
            assert row['name']==obj['names'][i] and int(row['index'])==i
            assert int(row['dc_words'])==2**32-count(b,root)
        tables.append(roots)
        prove_mask(out,b,width,other,key,roots)
        print(stage,key,'UNSAT',sum(int(row['dc_words']) for row in rows),flush=True)
    assert all(b.lut(2,(x,y))==0 for x,y in zip(*tables))


if __name__=='__main__':
    check('rtl',37,141)
    check('mapped',57,348)
    m=Cut('mapped','joint')
    net=json.loads(Path('build/d6rf5.json').read_text())
    assert len(m.prune(net))==len(net)==137
    assert sum(map(len,m.u.values()))==276
    print('Final changes',m.check(m.evaluate(net)[2]))
