"""Bounded keep/D6 composition on the complete bank-to-register LUT cone."""
import argparse
from functools import lru_cache
from pathlib import Path
import json
import re

from auto_d import prove_export
from bdd_lut import BankCut, emit
from phase_stats import HEADER
from rtl_d_mapped import aliases, mapped, audit, run, verify
from rtl_d_model import Cut, store
from state6_timing import Net, PNR, RF, bits
from unified_report import digest

ROOT = Path('build')
U = ROOT/'unified'


def physical(folder):
    v = Net((folder/PNR/'MuraxV4.vo').read_text())
    pc, = [pp['Q'] for n,(k,pp) in v.cells.items()
           if n.startswith('murax/system_cpu/FazyFetch_base_1_') and k.startswith('DFF')]
    banks = {f'system_instructionRam_io_loaderRead[{i}]' for i in range(32)} | {pc}

    @lru_cache(None)
    def depth(q):
        if q in banks:
            return 0
        driver, pins, init = v.logic[q]
        assert v.cells[driver][0].startswith('LUT') and init is not None
        return 1 + max(map(depth, pins))

    result = [[depth(q) for q in bits(p['ADB']) if q not in ('GND', 'VCC')]
              for n,(k,p) in sorted(v.cells.items()) if k == 'SDPB' and n.startswith(RF)]
    assert list(map(len, result)) == [5, 5]
    return result


def context(base):
    ref = U/base
    out = ROOT/('opt' if base == 'D2' else base)
    m = BankCut('mapped', 'joint', ref=ref, out=out/'care')
    net = json.loads((out/'runs/d6.json').read_text())
    if base == 'D2':
        normalized = Cut('mapped', 'joint', ref=ref, out=out/'care')
        wires = {v:k for k,v in normalized.keys.items()}
        net = {k:m.net[k] for k in sorted(normalized.unchanged)} | {
            k:([wires.get(q,q) for q in pins],t) for k,(pins,t) in net.items()}
    else:
        assert digest(ref/PNR/'MuraxV4.vo') == json.loads((out/'manifest.json').read_text())['vo']
    m.evaluate(net)
    return m, net, out/'care/mapped.v'


def metrics(m, net):
    vals, d, y = m.evaluate(net)
    assert net.keys() <= vals.keys()
    shared = aliases(m, net)
    rf = [d[f'o{i}'] for i in m.rf]
    return dict(luts=len(net)-len(shared), depth=max(rf), rf=rf, changed=m.check(y))


def save(m, net, name, base, **meta):
    dest = ROOT/base/'runs'
    row = metrics(m, net)
    if row['depth'] > 8:
        raise ValueError(f"RF depth {row['depth']} exceeds eight")
    store(dest/(name+'.json'), net)
    store(dest/(name+'_score.json'), dict(**row, **meta))
    emit(m, net, dest/(name+'_decoder.v'))
    mapped(m, net, dest/(name+'.v'))
    print(name, row, flush=True)


def route(base, key):
    m, _, model = context(base)
    runs = ROOT/base/'runs'
    folder = runs/key
    net = json.loads((runs/(key+'.json')).read_text())
    row = metrics(m, net)
    assert row['depth'] <= 8
    if not (folder/PNR/'MuraxV4.vo').exists():
        run(m.ref, folder, runs/(key+'.v'))
    # A recycled run is only meaningful with the same flattened source.
    rtl = re.sub(r'\\\S+', lambda hit: hit[0].replace('/', '__H__'), (runs/(key+'.v')).read_text())
    if (folder/'MuraxJtag.v').read_text() != rtl:
        raise ValueError(f'Stale route for {base}/{key}. Use a new run directory.')
    view = folder/'audit'
    if not (view/'cls.csv').is_file():
        audit(folder, m.ref)
    actual = physical(view)
    assert sorted(sum(actual, [])) == sorted(row['rf'])
    prove_export(m, net, view, runs/(key+'_decoder.v'))
    result = dict(zip(HEADER, verify(m, view, net, model, strict=False), strict=True))
    assert result['pure'] == row['luts'] and result['pure_rf'] == 10
    store(folder/'joint8.json', dict(**result, ports=actual, sha256=digest(folder/'MuraxJtag.v')))
    print('routed', base, key, actual, result['audit'], flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('base')
    p.add_argument('keys', nargs='+')
    args = p.parse_args()
    for key in args.keys:
        route(args.base, key)
