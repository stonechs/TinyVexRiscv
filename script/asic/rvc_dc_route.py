"""RF25 PC13/IRQ-off logic experiments. Never add CPU placement directives."""
import argparse
import collections
import csv
from functools import lru_cache
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys

from rvc_dc import compact, equations, variant
from rvc_dc_proof import map_fields, prove
from state6_timing import RF25, Net, PNR, SDC, check, CPU, bits

GOWIN = 'C:/Gowin/Gowin_V1.9.11.03_Education_x64/IDE/bin/gw_sh.exe'
# Generated signal numbers are private to this snapshot. Reject other decoders.
RF25_HASH = 'cc87b6b7f3a5f129f8861b107ce05448e5bab1b07cb55d51c3511853551ead55'


def cone(out):
    v = Net((out/PNR/'MuraxV4.vo').read_text())
    pc, = [pins['Q'] for n, (kind, pins) in v.cells.items()
           if n.startswith(CPU+'FazyFetch_base_1_') and kind.startswith('DFF')]
    src = {f'system_instructionRam_io_loaderRead[{i}]' for i in range(32)} | {pc}

    @lru_cache(None)
    def pure(w):
        if w in src or w in ('GND', 'VCC'):
            return True
        if w not in v.logic:
            return False
        _, pins, init = v.logic[w]
        return init is not None and all(pure(q) for q in pins)

    g = {w: n for w, (n, pins, t) in v.logic.items() if pure(w)}
    internal = set(g.values())
    if not all(v.cells[n][0].startswith('LUT') for n in internal):
        raise ValueError('Non-LUT decoder primitive')
    users = collections.defaultdict(list)
    for n, (kind, pp) in v.cells.items():
        if n in internal:
            continue
        for port, bus in pp.items():
            if port in ('O', 'F', 'Q', 'COUT', 'SUM', 'DO'):
                continue
            for w in bits(bus):
                if w in g:
                    users[w].append(n+'/'+port)
    if sum(any('/ADB' in s for s in sinks) for sinks in users.values()) != 10:
        raise ValueError('Missing RF address endpoints')
    with (out/'decode.csv').open('w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(['net', 'driver', 'type', 'external sinks'])
        for w, n in sorted(g.items()):
            wr.writerow([w, n, v.cells[n][0], ' | '.join(users.get(w, []))])
    return v, pc, g, users


def measure(out):
    v, _, g, users = cone(out)
    rpt = (out/PNR/'MuraxV4.rpt.txt').read_text()
    t = (out/PNR/'MuraxV4.tr').read_text()
    h = (out/PNR/'MuraxV4_tr_content.html').read_text()
    # The PC[1] register suffix can change after remapping.
    rf_pattern = re.escape(RF25).replace('FazyFetch_base_1_s0/', r'FazyFetch_base_1_\w+/')
    rf_section = re.split(r'Timing Path Constraint\[\d+\]: ' + rf_pattern, t, maxsplit=1)[1]
    rf = float(re.search(r'Slack\s+: ([-0-9.]+)', rf_section)[1])
    cpu = collections.Counter(k[:3] for n, (k, p) in v.cells.items() if n.startswith(CPU))
    whole = collections.Counter(k[:3] for n, (k, p) in v.cells.items())
    with (out/'cls.csv').open(encoding='utf-8-sig') as f:
        cls = sum(bool(row[4]) for row in list(csv.reader(f))[1:])
    stats = [out.name, len(g), sum(n.startswith(CPU) for n in g.values()), len(users),
             cpu['LUT'], int(re.search(r'(\d+) LUT,', rpt)[1]), cls,
             int(re.search(r'CLS\s*\|\s*(\d+)', rpt)[1]), cpu['DFF'], cpu['MUX'], whole['MUX'],
             rf, round(500/(20-rf), 3), re.findall(r'([\d.]+)\(MHz\)', h)[1]]
    print(*stats, flush=True)
    with (out/'data.csv').open('w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow('name decoder cpu_decoder outputs cpu_lut lut cpu_cls cls cpu_ff cpu_mux mux rf_slack rf_mhz fmax'.split())
        wr.writerow(stats)
    return stats


def prepare(base, out, rtl):
    if 'INS_LOC "murax/system_cpu/' in (base/SDC.with_suffix('.cst')).read_text():
        raise ValueError('Expected ordinary placement')
    if RF25 in (base/SDC).read_text():
        raise ValueError('Start with the unmodified phase16 SDC')
    out.mkdir(exist_ok=False, parents=True)
    shutil.copytree(base/'rtl', out/'rtl')
    for x in ['build_gowin.tcl', 'MuraxV4.8.44.gprj', 'gw_jtag.v', *[z.name for z in base.glob('MuraxJtag.v*.bin')]]:
        shutil.copy2(base/x, out/x)
    with (out/SDC).open('a') as f:
        f.write('\n'+RF25+'\n')
    (out/'MuraxJtag.v').write_text(rtl)


def build(out, gowin=GOWIN):
    with (out/'gowin.log').open('w') as f:
        subprocess.run([gowin, 'build_gowin.tcl'], cwd=out, stdout=f, stderr=subprocess.STDOUT, check=True)
        assert (out/PNR/'MuraxV4.fs').is_file()
        subprocess.run([sys.executable, '-B', Path(__file__).with_name('cls_audit.py'),
                        out/PNR, out/'cls.csv'], stdout=f, check=True)
    measure(out)
    check(out, 16, 'rvc', True)


def run(base, table, out, name, gowin):
    text = (base/'MuraxJtag.v').read_text()
    if hashlib.sha256(text.replace('\n', '\r\n').encode()).hexdigest() != RF25_HASH:
        raise ValueError('Expected the V6.1.2 RF25 decoder at 155b7ed3')
    expr = list(equations(table))
    render = compact if '_' in name else variant
    prepare(base, out, render(text, expr, name))
    strict = name == 'ref' or bool(re.fullmatch('[abchi]+_ref', name))
    prove(base, out, strict)
    print('Strict' if strict else 'Consumer', 'SAT passed. Semantic port LUT4', map_fields(out))
    build(out, gowin)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path)
    parser.add_argument('care', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('case')
    parser.add_argument('--gowin', default=GOWIN)
    args = parser.parse_args()
    run(args.base, args.care, args.out, args.case, args.gowin)
