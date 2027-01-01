"""Independent checks of both physical halfword positions, masks, files and route metrics."""
import csv
import json
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'script/asic'))
from auto_d_test import certify
from bdd_lut import model, validate, aliases, mapped, emit, stats, HEADER
from rtl_d_check import check
from state6_timing import SDC
from symbol_share import _conflict


def conflict_test(m):
    # Check the short-circuit product test against explicit BDD construction.
    rng = random.Random(614)
    pool = [0, 1, *m.y, *m.care, *m.inputs.values()]
    b = m.b
    for _ in range(1024):
        a, z, x, y = rng.choices(pool, k=4)
        for inv in (0, 1):
            diff = b.lut(9 if inv else 6, (x, y))
            assert _conflict(b, a, z, x, y, inv) == bool(b.lut(8, (b.lut(8, (a, z)), diff)))


def test(root, k, proofs):
    ref = root/'unified'/k
    out = root/k
    care, runs = out/'care', out/'runs'
    manifest = json.loads((out/'manifest.json').read_text())
    assert validate(ref) == manifest['vo']
    orig = model(ref, out, 'control')
    joint = model(ref, out, 'd4')
    assert orig.o == manifest['outputs'] and orig.u == manifest['sinks']
    assert orig.rf == manifest['rf'] and len(orig.rf) == 10
    assert len(orig.g) == len(orig.net) == 211
    work = Path(tempfile.mkdtemp(prefix='regression_', dir=out))
    if proofs:
        ports = json.loads((care/'graph.json').read_text())['modules']['check']['ports']
        check('mapped', len(orig.o), len(ports['other']['bits']), out=care)
        for mode in ('single', 'joint'):
            certify(care, work, mode)
        conflict_test(joint)
        for token in ('half', 'rf'):
            bad = dict(joint.net)
            w = joint.outputs[joint.rf[0]]
            pins, t = bad[w]
            bad[w] = (['half'], 2) if token == 'half' else (pins, t ^ ((1 << (1 << len(pins))) - 1))
            try:
                joint.evaluate(bad)
            except AssertionError:
                print(k, token, 'negative control rejected')
            else:
                raise AssertionError('Missed corrupted output')
        return

    with (out/'routed.csv').open() as f:
        rows = list(csv.reader(f))
    assert rows[0] == HEADER and rows[1] == list(map(str, stats(ref)))
    keys = 'control d3 d4 d5 d6sat d6wide d6'.split()
    assert [r[0] for r in rows[2:]] == keys
    for key, row in zip(keys, rows[2:], strict=True):
        m = orig if key in ('control', 'd3') else joint
        net = json.loads((runs/(key+'.json')).read_text())
        entry = manifest[key]
        assert len(m.prune(net)) == len(net) and aliases(m, net) == entry['aliases']
        assert m.check(m.evaluate(net)[2]) == entry['changed']
        assert len(net) - len(entry['aliases']) == entry['luts']
        for fn, suffix in ((emit, '_decoder.v'), (mapped, '.v')):
            fn(m, net, work/'check.v')
            assert (work/'check.v').read_bytes() == (runs/(key+suffix)).read_bytes()
        folder = runs/key/'audit'
        for name in (SDC, SDC.with_suffix('.cst')):
            assert (folder/name).read_text() == (ref/name).read_text()
        assert (runs/key/'build_gowin.tcl').read_bytes() == (ref/'build_gowin.tcl').read_bytes()
        for name in ('export.log', 'sat.log'):
            assert 'no model found: SUCCESS' in (folder/name).read_text()
        measured = stats(folder)
        assert measured[1] == entry['luts']
        assert row[1:] == list(map(str, measured[1:]))
        print(k, key, 'PASS', row[1], row[6:10], 'timing', row[-1], flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    for stage in 'FG':
        test(Path('build'), stage, '--masks' in sys.argv)
