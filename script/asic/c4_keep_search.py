"""Bounded, deterministic subset search. Each new subset gets a full Gowin run."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from auto_decode import dump
from c4_keep import Sweep


def score(row):
    # Hard timing gate. Minimize the whole decoder, then annotation count.
    return (row['audit'] != 'pass', row['pure'], row['keep'], row['cpu_lut'], row['lut'], row['name'])


def search(s, jobs):
    seen = {}
    for key, group in s.groups.items():
        row = json.loads((s.u/key/'keep.json').read_text())
        assert set(row['kept']) == group
        seen[frozenset(group)] = row
    history = []
    def batch(label, sets):
        todo = []
        for group in sets:
            frozen = frozenset(group)
            if not frozen or frozen in seen:
                continue
            key = f'E{len(seen)-3:02d}'
            seen[frozen] = None
            todo.append((key, frozen))
        # stats() temporarily captures stdout, so keep workers in separate processes.
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            futures = [pool.submit(s.run, k, g) for k, g in todo]
            for future in futures:
                row = future.result()
                seen[frozenset(row['kept'])] = row
        best = min(seen.values(), key=score)
        history.append(dict(label=label, tried=[k for k, _ in todo], best=best['name']))
        dump(s.root/'keep_search.json', history)
        print('BEST', label, score(best), flush=True)
        return set(best['kept'])

    f, n, m = s.fields, s.inner, s.missing
    shared = {q for q in n if s.fan[q] > 1}
    small = {q for q in n if len(s.nodes[q]['pins']) < 4}
    low = {f'c4_o{i}' for i in range(40, 45)}
    terminal = {q for q in f if not s.fan[q]}
    best = batch('seeds', [f, f|m, f|shared, f|m|shared, f|(n-small), f|(n-m),
                           (f|n)-low, n|(f-terminal)])
    # Relax groups of related declarations from the winning configuration.
    order = list(s.nodes)
    for label, candidates, count in [('internal', n, 6), ('field', f, 5), ('refine', f|n, 8)]:
        group = [q for q in order if q in best & candidates]
        if label == 'refine':
            group.sort(key=lambda q: (q in f, s.fan[q], len(s.nodes[q]['pins'])))
        pieces = [set(group[i*len(group)//count:(i+1)*len(group)//count]) for i in range(count)]
        best = batch(label, [best - part for part in pieces])
    # Split promising relaxations into smaller sets. Try dropping only
    # already recovered internal functions and then short runs of field bits.
    kept = [q for q in order if q in best & (n-m)]
    boundary = [q for q in order if q in best & f]
    best = batch('small', [best-set(kept[i::6]) for i in range(6)] +
                 [best-set(boundary[i:i+4]) for i in range(0, len(boundary), 4)])
    accepted = [g for g, r in seen.items() if r['audit'] == 'pass']
    partners = sorted(accepted, key=lambda g: score(seen[g]))
    batch('intersections', [best & g for g in partners if g-best and best-g][:6])
    return history


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('--jobs', type=int, default=2)
    args = p.parse_args()
    search(Sweep(args.root), args.jobs)
