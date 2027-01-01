"""Check the RF abstraction, ISA boundary, projected masks and induction."""
import csv
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/fpga'))
from auto_c_fields import unpack
from dc8_care import WORK, RUNS
from dc8_domain import domain
from dc8_search import setup
from joint8 import physical, metrics
from rtl_d_care import Solver, Diagram, count, yosys
from rtl_d_check import prove_mask


def test_masks():
    for step in 'ABCDE':
        path = WORK/step
        for mode in ('single','joint'):
            b = Diagram()
            model = json.loads((path/(mode+'.json')).read_text())
            roots = unpack(b,model,'care')
            assert len(roots)==57
            prove_mask(path,b,57,412,mode,roots)
            if mode=='single' and step in 'DE':
                continue
            with (path/(mode+'.csv')).open() as f:
                rows = list(csv.DictReader(f))
            assert sorted(int(row['index']) for row in rows)==list(range(57))
            for row in rows:
                i = int(row['index'])
                assert model['names'][i]==row['name']
                assert int(row['dc_words'])==2**32-count(b,roots[i])
        print('independent SMT masks',step,flush=True)


def test_domain():
    path = WORK/'C'
    z = Solver(path,Diagram(),57,412)
    def changes(word,bit):
        return z.query(f'(and (= word (_ bv{word} 32)) (= flips (_ bv{1<<bit} 57)))') is not None
    # ADD x3,x1,x2 needs both reads. A reserved opcode cannot retire.
    assert all(changes(0x002081b3,k) for k in (30,5))
    assert not changes(0x00110093,5)  # ADDI x1,x2,1 does not read x1 as RS2.
    assert changes(0x00110093,30)
    assert not changes(0xffffffff,30)
    z.close()
    with TemporaryDirectory(dir='build') as tmp:
        d = Path(tmp)
        base = (WORK/'A/proof.v').read_text()
        assert domain(base,'C',d) == (path/'proof.v').read_text()
        assert 'SUCCESS!' in (d/'induct.log').read_text()
        # The old RF contents can diverge until the new ID read. The
        # ID transition must be independent of those stale words.
        changed, n = re.subn(r'\(flips\[\d+\](?: \| flips\[\d+\]){4}\) \? other',
                             "1'b1 ? other",base)
        assert n>=64,n
        test = changed.split('    assign bad=')[0]+"""
    assign bad = id && state_diff;
endmodule
"""
        (d/'stale.v').write_text(test)
        yosys(d,'read_verilog stale.v; hierarchy -top check; proc; flatten; opt; '
              'sat -verify -set flips 0 -prove bad 0','stale.log')
        assert 'SUCCESS!' in (d/'stale.log').read_text()
    print('RF positive and negative controls, induction, stale-read independence PASS',flush=True)


def test_outside():
    """Demonstrate why the relaxed variant cannot claim all-encoding equivalence."""
    m,_ = setup('E')
    trial = json.loads((RUNS/'dcShort.json').read_text())
    y = m.evaluate(trial)[2]
    word = 0x0220c1b3  # DIV x3,x1,x2, outside Zmmul
    def value(n):
        while n>1:
            i,lo,hi = m.b.nodes[n]
            n = hi if (word>>i)&1 else lo
        return n
    delta = sum((value(a)^value(b))<<i for i,(a,b) in enumerate(zip(m.y,y,strict=True)))
    z = Solver(WORK/'A',m.b,57,412)
    assert z.query(f'(and (= word (_ bv{word} 32)) (= flips (_ bv{delta} 57)) '
                   '(= phase (_ bv4 6)) (= rsp #b0))') is not None
    z.close()
    print('Unsupported DIV distinguishes Short from c20 in the unrestricted model')


def test_routes(stages):
    for key in stages:
        name = 'dc'+key
        record = json.loads((RUNS/(name+'_score.json')).read_text())
        m,_ = setup(record['mask'])
        net = json.loads((RUNS/(name+'.json')).read_text())
        row = metrics(m,net)
        view = RUNS/name/'audit'
        assert sorted(sum(physical(view), []))==sorted(row['rf'])
        assert row['depth']<=8
        for log in ('sat','export'):
            assert 'no model found: SUCCESS' in (view/(log+'.log')).read_text()
        print('PASS',key,row['luts'],row['depth'],flush=True)


if __name__=='__main__':
    import sys
    if not __debug__:
        raise RuntimeError('Enable assertions')
    test_domain()
    test_masks()
    test_routes(sys.argv[1:] or list('ABCDEF')+['Short'])
    test_outside()
