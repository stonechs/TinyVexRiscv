"""Joint search with a hard bound from either RAM bank or PC to all RF bits."""
import argparse

from joint8 import ROOT, context, metrics, save
from rtl_d_mapped import aliases
from symbol_fit import refit


def repair(m, net):
    """Undo the smallest D6 sharing cone lying on an over-depth path."""
    _, d, _ = m.evaluate(net)
    if max(d[f'o{i}'] for i in m.rf) <= 8:
        return net
    path = {f'o{i}' for i in m.rf if d[f'o{i}'] > 8}
    for k in sorted(net, key=d.get, reverse=True):
        if k in path:
            path.update(q for q in net[k][0] if d[q] == d[k]-1)
    options = []
    for k in sorted(path & net.keys()):
        if net[k] == m.net[k]:
            continue
        trial = {**m.net, **net, k:m.net[k]}
        try:
            trial = m.prune(trial)
        except (AssertionError, RecursionError):
            continue
        row = metrics(m, trial)
        if row['depth'] <= 8:
            options.append(((row['luts'], sum(row['rf']), k), trial))
    if not options:
        raise ValueError('No depth-safe cut')
    return min(options, key=lambda z:z[0])[1]


def fold(m, net):
    """One LUT selects the other half and gates it with the existing short flag."""
    v, _, y = m.evaluate(net)
    inv = {x:k for k,x in v.items()}
    short = inv[m.ct]
    trial = net.copy()
    for i in range(16, 32):
        high = m.b.lut(8, (m.x[i], m.nt))
        for value, init in ((high, 0xca), (m.b.lut(1, (high,)), 0xff35)):
            q = inv.get(value)
            if q and len(net[q][0]) == 4:
                trial[q] = ([f'b{i}', f'b{i-16}', 'half', short], init)
    trial = m.prune(trial)
    assert m.evaluate(trial)[2] == y
    return trial


def faster(m, net):
    """Resynthesize RF fan-in at lower depth under the proven joint masks."""
    _, d, _ = m.evaluate(net)
    live = {f'o{i}' for i in m.rf}
    for q in sorted(net, key=d.get, reverse=True):
        if q in live:
            live.update(net[q][0])
    for k in sorted(live & net.keys(), key=lambda q:(-d[q], q)):
        v, dep, y = m.evaluate(net)
        if k not in net or dep[k] < 3:
            continue
        alias = {m.names[w] for w in aliases(m, net)}
        pool = sorted((q for q in v if dep[q] < dep[k]-1 and q not in alias),
                      key=lambda q:(dep[q], q))
        alt = refit(m.b, v[k], m.sensitivity(net, y, k), pool, v, 160)
        if alt:
            trial = m.prune({**net, k:alt})
            if metrics(m, trial)['depth'] <= 8:
                net = trial
                print('shorten', k, alt, flush=True)
        if m.b.lut.cache_info().currsize > 180000:
            m.b.lut.cache_clear()
    return net


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('base')
    args = p.parse_args()
    base = args.base
    m, start, _ = context(base)
    (ROOT/base/'runs').mkdir(parents=True, exist_ok=True)
    guard = repair(m, start)
    for name, trial in [('guard', guard), ('fold', fold(m, guard))]:
        print(name, metrics(m, trial), flush=True)
        if metrics(m, trial)['depth'] <= 8:
            save(m, trial, name, base)
    save(m, faster(m, fold(m, guard)), 'fast', base)
