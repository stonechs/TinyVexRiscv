"""Fixed 33-input, 60-output ABC comparison on the ordinary RF25 control build."""
import csv
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess
import sys

from rvc_care import env
from rvc_dc_route import cone, CPU
from rvc_dc import FIELD


def export(ref, path, zero=(), project=False):
    v, pc, g, users = cone(ref)
    assert len(g) == 209 and len(users) == 60
    sources = {f'system_instructionRam_io_loaderRead[{i}]': f'bank{i}' for i in range(32)}
    sources[pc] = 'half'
    outputs = sorted(users)
    names = dict(sources, GND='ZERO', VCC='ONE')
    names.update({w: f'n{i}' for i, w in enumerate(sorted(g))})
    names.update({w: f'out{i}' for i, w in enumerate(outputs)})
    rs = {CPU + FIELD + f'[{i}]' for i in range(15, 20)}
    assert rs <= set(outputs)
    rf = [names[w] for w in outputs if any('/ADB' in sink for sink in users[w])]
    assert len(rf) == 10
    lines = ['.model decode', '.inputs ' + ' '.join(sources.values()),
             '.outputs ' + ' '.join(names[w] for w in outputs), '.names ZERO', '.names ONE', '1']
    # Restrict substitution to RS1 cones. Keep the shared sign for target/other sinks.
    sign = CPU + FIELD + '_15_12'
    assert sign in g
    @lru_cache(None)
    def visit(w, relax):
        if w not in g:
            return names[w]
        if relax and w == sign:
            return 'ZERO'
        _, pins, init = v.logic[w]
        args = [visit(q, relax) for q in pins]
        if relax and args == [names[q] for q in pins]:
            return visit(w, False)
        dst = ('dc' if relax else '') + names[w]
        if w in rs and not relax:
            dst = 'old' + dst
        lines.append('.names ' + ' '.join(args + [dst]))
        for j in range(1 << len(pins)):
            if init >> j & 1:
                lines.append(format(j, f'0{len(pins)}b')[::-1] + ' 1')
        return dst
    if project:
        for i in (0, 1, 13, 14):
            lines += [f'.names bank{i} bank{i+16} half h{i}', '1-0 1', '-11 1']
        lines += ['.names h0 h1 h13 h14 cj', '1010 1']
    for w in outputs:
        q = visit(w, w in rs and int(w.split('[')[1][:-1]) in zero)
        if w in rs:
            lines += [f'.names {q} cj {names[w]}', '10 1'] if project else [f'.names {q} {names[w]}', '1 1']
    lines.append('.end')
    path.write_text('\n'.join(lines)+'\n')
    return rf


def stats(path, rf):
    lines = path.read_text().replace(chr(92)+'\n', ' ').splitlines()
    nodes = {s[-1]: s[1:-1] for l in lines if l.startswith('.names') for s in [l.split()]}
    outputs = next(l.split()[1:] for l in lines if l.startswith('.outputs'))
    assert len(outputs) == 60 and max(map(len, nodes.values())) <= 4
    @lru_cache(None)
    def depth(w):
        return 1 + max(depth(q) for q in nodes[w]) if nodes.get(w) else 0
    @lru_cache(None)
    def reach(w):
        return {w}.union(*(reach(q) for q in nodes[w])) if nodes.get(w) else set()
    def cost(ports):
        return [len(set.union(*(reach(w) for w in ports))), max(map(depth, ports))]
    return cost(outputs) + cost(rf)


def sweep(ref, out):
    out.mkdir(exist_ok=False, parents=True)
    export(ref, out/'gold.blif', project=True)
    abc = shutil.which('yosys-abc')
    def run(cmd, log):
        r = subprocess.run([abc, '-s', '-c', cmd], cwd=out, env=env(), check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        (out/log).write_text(r.stdout)
        if 'Networks are equivalent' not in r.stdout:
            raise ValueError(log)
    flows = {'area': 'dch; if -K 4 -a; mfs2; lutpack',
             'depth': 'dch; if -K 4; mfs2',
             'resub': 'dc2; dch; if -K 4 -a; mfs2; lutpack',
             'balance': 'balance; rewrite; refactor; balance; rewrite -z; balance; if -K 4 -a; mfs2; lutpack'}
    with (out/'results.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['mask', 'flow', 'LUT4', 'depth', 'RF LUT4', 'RF depth'])
        for m in range(32):
            zero = [15+i for i in range(5) if m >> i & 1]
            rf = export(ref, out/f'{m}.blif', zero)
            export(ref, out/f'{m}_care.blif', zero, True)
            run(f'cec gold.blif {m}_care.blif', f'{m}_care.log')
            for key, flow in flows.items():
                name = f'{m}_{key}'
                cmd = f'read_blif {m}.blif; strash; {flow}; write_blif {name}.blif; cec {m}.blif {name}.blif'
                run(cmd, name+'.log')
                w.writerow([m, key, *stats(out/(name+'.blif'), rf)])
            f.flush()


if __name__ == '__main__':
    sweep(*map(Path, sys.argv[1:]))
