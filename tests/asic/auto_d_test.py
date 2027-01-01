"""Regression for the PC13 state6 RVC D3-D6 flow on a fresh measured D2."""
import csv
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/fpga'))
from auto_d import Cut, aliases, emit, mapped, yosys, validate_d2
from auto_d_cut import analyze, operands
from rvc_dc_route import PNR, SDC
from phase_stats import stats


def certify(care, work, key):
    # Independent SAT over the exported BDD. No use of the Z3 witness search.
    obj = json.loads((care/(key+'.json')).read_text())
    n = len(obj['names'])
    assert obj['names'] == json.loads((care/'names.json').read_text())
    lines = ['wire [31:0] word=half ? {banks[15:0],banks[31:16]} : banks;',
             f"wire [{len(obj['nodes'])-1}:0] node;", "assign node[1:0]=2'b10;"]
    for k,(i,l,h) in enumerate(obj['nodes'][2:], 2):
        lines.append(f'assign node[{k}]=word[{i}] ? node[{h}] : node[{l}];')
    roots = ','.join(f'node[{i}]' for i in reversed(obj['care']))
    lines.append(f'wire [{n-1}:0] care={{'+roots+'};')
    limit = f" && !(|(flips & (flips - {n}'d1)))" if key == 'single' else ''
    lines.append('assign bad=!(|(flips & care))'+limit+' &&')
    rtl = (care/'mapped.v').read_text()
    assert rtl.count("assign bad=(1'b1) &&") == 1
    (work/(key+'.v')).write_text(rtl.replace("assign bad=(1'b1) &&", '\n'.join(lines)))
    yosys(work, f'read_verilog {key}.v; hierarchy -check -top check; proc; flatten; opt; '
          'check -assert; sat -verify -prove bad 0', key+'.log')
    print(key, 'independent SAT PASS', flush=True)


def test(ref, out):
    validate_d2(ref)
    care = out/'care'
    runs = out/'runs'
    work = Path(tempfile.mkdtemp(prefix='regression_', dir=out))
    orig = Cut('mapped', 'exact', ref=ref)
    bound = json.loads((out/'boundary.json').read_text())
    assert bound == dict(inputs=orig.keys, swap=34, outputs=orig.o, consumers=orig.u, rf=orig.rf)
    assert len(orig.o)==57 and len(orig.rf)==10 and sum(map(len,orig.u.values()))==276
    assert len(set(sum(operands(ref,care),[]))) == 96
    for key in ['single','joint']:
        certify(care, work, key)

    altered = work/'renamed'
    (altered/PNR).mkdir(parents=True)
    vo = (ref/PNR/'MuraxV4.vo').read_text()
    for i,signal in enumerate(sorted({q.split('[')[0] for q in orig.keys})):
        vo = vo.replace(signal, f'murax/system_cpu/test_bus_{i}')
    (altered/PNR/'MuraxV4.vo').write_text(vo)
    other = Cut('mapped','exact',ref=altered)
    assert other.net == orig.net and set(other.keys).isdisjoint(orig.keys)
    print('renamed swap buses PASS')
    stale = work/'stale'
    stale.mkdir()
    (stale/'mapped.v').write_text('stale')
    try:
        analyze(ref, work/'reject', stale)
    except ValueError as e:
        assert 'Incompatible care cache' in str(e)
    else:
        raise AssertionError('Accepted stale care')
    print('stale model rejected')

    joint = Cut('mapped','joint',out=care,ref=ref)
    bad = joint.net.copy()
    w = joint.outputs[joint.rf[0]]
    pins,t = bad[w]
    bad[w] = (pins,t ^ ((1 << (1 << len(pins))) - 1))
    try:
        joint.evaluate(bad)
    except AssertionError:
        print('corrupted RF driver rejected')
    else:
        raise AssertionError('RF change went undetected')

    manifest = json.loads((out/'manifest.json').read_text())
    expected = dict(control=181, d3=180, d4=176, d5=175, d6sat=175, d6=170)
    assert {k:v['luts'] for k,v in manifest.items()} == expected
    with (out/'routed.csv').open() as f:
        rows = {r['name']:r for r in csv.DictReader(f)}
    assert rows['plain']['pure']=='233' and rows['d2']['pure']=='181'
    for key,entry in manifest.items():
        m = orig if key in ('control','d3') else joint
        net = json.loads((runs/(key+'.json')).read_text())
        assert len(m.prune(net)) == len(net)
        assert m.check(m.evaluate(net)[2]) == entry['changed']
        assert aliases(m,net) == entry['aliases']
        for fn, suffix in ((emit,'_decoder.v'),(mapped,'.v')):
            fn(m,net,work/'check.v')
            assert (work/'check.v').read_bytes()==(runs/(key+suffix)).read_bytes()
        folder = runs/key/'audit'
        for name in (SDC, SDC.with_suffix('.cst')):
            assert (folder/name).read_text() == (ref/name).read_text()
        assert (runs/key/'build_gowin.tcl').read_bytes()==(ref/'build_gowin.tcl').read_bytes()
        for name in ('export.log','sat.log'):
            assert 'no model found: SUCCESS' in (folder/name).read_text()
        row = stats(folder)
        assert row[1]==entry['luts'] and row[-1]=='pass'
        assert list(rows[key].values())[1:] == list(map(str,row[1:]))
        print(key, 'PASS', row[1], row[6:10], flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    test(*map(Path,sys.argv[1:]))
