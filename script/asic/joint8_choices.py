"""Compare real syn_keep networks on one set of D6 consumers, in both bank orders."""
from functools import lru_cache
import csv
import json

from joint8 import ROOT, U, context, physical, save
from joint8_search import repair, fold
from rtl_d_mapped import aliases
from rvc_dc_route import cone
from unified_report import digest


def rank(m, net):
    _, d, _ = m.evaluate(net)
    rf = [d[f'o{i}'] for i in m.rf]
    size = len(net)-len(aliases(m, net))
    return (size, max(rf), sum(rf), sum(d[k] for k in m.outputs),
            sum(d[k] for k in net), sum(len(p) for p,t in net.values()))


def index(m, ref):
    """Index electrically connected LUT choices by function, not the name of a Gowin cell."""
    v, pc, g, _ = cone(ref)
    inputs = {f'system_instructionRam_io_loaderRead[{i}]': m.inputs[f'b{i}'] for i in range(32)}
    inputs.update({pc:m.inputs['half'], 'GND':0, 'VCC':1})

    @lru_cache(None)
    def fn(q):
        if q in inputs:
            return inputs[q]
        _, pins, init = v.logic[q]
        return m.b.lut(init, tuple(map(fn, pins)))

    return [(fn(w), tuple(map(fn, v.logic[w][1])), v.logic[w][2]) for w in sorted(g)]


def choices(m, net, cells):
    """Materialize alternative LUTs using existing D6 drivers in either polarity."""
    v, _, _ = m.evaluate(net)
    omit = {m.names[w] for w in aliases(m,net)}
    reverse = {}
    for q,f in v.items():
        if q not in omit:
            reverse[f] = (q, 0)
            reverse[m.b.lut(1, (f,))] = (q, 1)
    for out, pins, t in cells:
        if out not in reverse or not all(f in reverse for f in pins):
            continue
        q, inv = reverse[out]
        if q not in net:
            continue
        args = [reverse[f][0] for f in pins]
        if q in args or len(set(args)) != len(args) or set(args)==set(net[q][0]):
            continue
        mask = sum(reverse[f][1]<<i for i,f in enumerate(pins))
        init = sum((((t >> (j^mask)) & 1)^inv)<<j for j in range(1<<len(args)))
        yield q, args, init


def combine(m, original, cells):
    net = original.copy()
    steps = []
    while True:
        score = rank(m, net)
        best = None
        for k, p, t in choices(m, net, cells):
            try:
                alt = m.prune({**net, k:(p,t)})
            except RecursionError:
                continue
            assert m.evaluate(alt)[2] == m.evaluate(net)[2]
            r = rank(m, alt)
            if r[1] <= 8 and r < score:
                best, score = (alt,k,p,t), r
        if best is None:
            return net, steps
        net,k,p,t = best
        steps.append([k,p,t])


def sweep():
    m, original, _ = context('D2')
    guarded = repair(m, original)
    base = fold(m, guarded)
    fast = json.loads((ROOT/'D2/runs/fast.json').read_text())
    groups = {}
    rows = []
    for path in sorted(U.glob('*/keep.json')):
        source = json.loads(path.read_text())
        name = path.parent.name
        assert source['sha256'] == digest(path.parent/'MuraxJtag.v')
        depth = max(sum(physical(path.parent), []))
        row = dict(source=name, keep=source['keep'], initial=source['pure'], initial_depth=depth,
                   audit=source['audit'])
        rows.append(row)
        if depth > 8 or source['audit'] != 'pass':
            continue
        cells = index(m, path.parent)
        for label,start in [('guard',guarded), ('fold',base), ('fast',fast)]:
            net, steps = combine(m, start, cells)
            score = rank(m, net)
            signature = json.dumps(net, sort_keys=True)
            if signature not in groups:
                groups[signature] = dict(key=f'c{len(groups):02d}', score=score, net=net,
                                         steps=steps, origin=label, sources=[])
            item = groups[signature]
            item['sources'].append([name,label])
            row[label] = item['key']
            row[label+'_luts'] = score[0]
            row[label+'_depth'] = score[1]
            row[label+'_edits'] = len(steps)
        print(row,flush=True)
        m.b.lut.cache_clear()
    with (ROOT/'choices.csv').open('w',newline='') as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    # Try the union of the substitutions. Require whole-vector equivalence
    # after composition, even if each individual replacement was exact.
    pool = {}
    for group in groups.values():
        if group['origin'] == 'fast':
            for k, pins, init in group['steps']:
                pool.setdefault(k, (pins,init))
    combined = m.prune({**fast, **pool})
    assert m.evaluate(combined)[2] == m.evaluate(fast)[2]
    save(m, combined, 'pool', 'D2', pooled=len(pool))
    for item in sorted(groups.values(), key=lambda g:g['score']):
        net = item.pop('net')
        print(item['key'], item['score'], item['sources'][0], len(item['steps']), flush=True)
        save(m,net,item['key'],'D2',detail=item)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    sweep()
