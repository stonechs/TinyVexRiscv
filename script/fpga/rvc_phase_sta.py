"""Probe the PC13 IRQ-off F2 timing profile without touching the input build."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess

from rvc_dc_route import GOWIN
from state6_timing import BASE, IR, PC, PNR, RF, SDC, Net, bits, commands, constraints, require
from word_audit import audit
from rvc_compact import read_sites


def profile(view, mhz, skip_pc, sat=None, save=None):
    vo = (view / PNR / 'MuraxV4.vo').read_text()
    # The existing RVC audit checks both clock edges, loader isolation, EX
    # stalls, issue, and the writeback/state boundaries before granting MCPs.
    sdc = constraints(vo, mhz, 'rvc')
    net = Net(vo)
    rf = [p for n, (k, p) in net.cells.items() if n.startswith(RF) and k == 'SDPB']
    for p in rf:
        addr = [w for w in bits(p['ADB']) if w not in ('GND', 'VCC')]
        require(len(addr) == 5 and p['CEB'] not in ('GND', 'VCC'), 'Changed RF port')
    half, = [n for n, (k, p) in net.cells.items()
             if k.startswith('DFF') and re.fullmatch(BASE + r'_1_\w+', n)]
    window = f'{IR}*/DO* {half}/Q'
    # The board build uses the real half-cycle. Keep the historical 20 ns diagnostic for probes.
    budget = 500 / mhz if mhz == 20 else 20.0
    sdc += f'\nset_max_delay -from [get_pins {{{window}}}] -to [get_pins {{{RF}*/ADB*}}] {budget:.3f}\n'
    if skip_pc:
        sdc += '# Diagnostic only. Ignore setup to the NEXT fetch, retain hold and PC enable.\n'
        sdc += f'set_false_path -setup -from [get_pins {{{window}}}] -to [get_pins {{{PC}}}]\n'
    if sat:
        from rvc_sat_sta import generate
        sdc += generate(vo, sat, save)
    return sdc


def flat(sdc):
    def pin(m):
        obj, _, key = m[0].rpartition('/')
        return obj.replace('/', '__H__') + '/' + key
    return re.sub(r'murax/[^\s}]+', pin, sdc)


def placement(ref):
    """Reproduce locations only for the matched comparison, never in the SDC."""
    cells = read_sites(ref / 'audit')
    report = (ref / PNR / 'MuraxV4.tr').read_text()
    banks = {n: loc for loc, n in re.findall(r'(BSRAM_R10\[\d+\])\s+(\S+?)/', report)}
    require(len(banks) == 8, 'Incomplete BSRAM guide')
    cst = (ref / SDC.with_suffix('.cst')).read_text()
    places = {n.replace('/', '__H__'): f'{s}[{p}]' for n, (s, p, k) in cells.items()
              if not k.startswith('MUX')}
    for n, loc in sorted((places | banks).items()):
        line = f'INS_LOC "{n}" {loc};'
        if line not in cst:
            cst += '\n' + line
    return cst + '\n'


def run(ref, out, mhz, skip_pc, gowin, lock, sat=None, route=1, maxfan=None):
    original = ref / 'audit'
    out.mkdir(exist_ok=False, parents=True)
    sdc = profile(original, mhz, skip_pc, sat, out / 'proof')
    shutil.copytree(ref / 'rtl', out / 'rtl')
    for f in ['F2.v', 'gw_jtag.v', 'MuraxV4.8.44.gprj', 'build_gowin.tcl']:
        shutil.copy2(ref / f, out / f)
    if route != 1 or maxfan is not None:
        tcl = out / 'build_gowin.tcl'
        text = tcl.read_text()
        require(text.count('set_option -route_option 1') == 1, 'Unexpected route options')
        options = f'set_option -route_option {route}'
        if maxfan is not None:
            options += f'\nset_option -route_maxfan {maxfan}'
        tcl.write_text(text.replace('set_option -route_option 1', options))
    (out / SDC).write_text(flat(sdc))
    cst = SDC.with_suffix('.cst')
    if lock:
        (out / cst).write_text(placement(ref))
    with (out / 'gowin.log').open('w') as log:
        subprocess.run([gowin, 'build_gowin.tcl'], cwd=out, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    expected = out / 'expected'
    (expected / SDC).parent.mkdir(parents=True)
    (expected / SDC).write_text(sdc)
    (expected / cst).write_text((placement(ref) if lock else (ref / cst).read_text()).replace('__H__', '/'))
    audit(out, expected)


def verify(ref, out, mhz, skip_pc, lock, probe, sat=None):
    original, view = ref / 'audit', out / 'audit'
    sdc = profile(original, mhz, skip_pc, sat)
    require((out / SDC).read_text() == flat(sdc), 'Unexpected timing file')
    for f in ['F2.v', 'gw_jtag.v']:
        require((ref / f).read_bytes() == (out / f).read_bytes(), 'Changed input ' + f)
    def netlist(folder):
        return re.sub(r'//[^\n]*', '', (folder / PNR / 'MuraxV4.vo').read_text())
    require(netlist(ref) == netlist(out), 'Routed logic changed')
    if lock:
        require(read_sites(original) == read_sites(view), 'Logic moved')
    require(profile(view, mhz, skip_pc, sat) == sdc, 'Routed endpoint selection changed')
    report = (view / PNR / 'MuraxV4.tr').read_text()
    active = re.findall(r'TC_\w+\s+Actived\s+((?:set_|create_)[^\n]+)', report)
    require(sorted(commands(sdc)) == sorted(x.strip() for x in active), 'Inactive constraint')
    tables = {}
    for section in re.split(r'Timing Path Constraint\[\d+\]: ', report)[1:]:
        rule, _, body = section.partition('\n')
        tables.setdefault(rule.strip(), body.split('Path Summary:', 2)[1:2])
    for rule in commands(sdc):
        if not rule.startswith(('set_max_delay', 'set_multicycle_path')):
            continue
        rows = tables.get(rule)
        require(rows and 'No timing paths' not in rows[0], 'No active path for ' + rule)
        path = rows[0]
        edges = ''.join(re.findall(r'(?:Launch|Latch) Clk\s*: sys_clk:\[([RF])]', path))
        expect = 'FR' if rule.split('{', 1)[1].startswith((IR, BASE)) else 'RF'
        require(edges == expect, 'Wrong clock edges for ' + rule)
        if 'ADB*' in rule:
            budget = float(rule.split()[-1])
            actual = float(re.search(r'Setup Relationship: ([\d.]+)', path)[1])
            require('/ADB[' in path and abs(actual-budget)<0.005, 'RF budget missing')
        if 'multicycle' in rule:
            hold = ' -hold ' in rule
            tag = 'Hold' if hold else 'Setup'
            actual = float(re.search(tag + r' Relationship: ([-\d.]+)', path)[1])
            target = (-0.5 if hold else 1.5) * 1000 / mhz
            require(abs(actual - target) < 0.005, 'Wrong relationship for ' + rule)
        slack = float(re.search(r'Slack\s*:\s*([-\d.]+)', path)[1])
        require(probe or slack >= 0, 'Negative slack for ' + rule)
    violations = [int(re.search(rf'<Numbers of {k} Violated Endpoints>:(\d+)', report)[1])
                  for k in ('Setup', 'Hold')]
    print(out.name, 'setup/hold violations:', violations)
    require(probe or not any(violations), 'Timing failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--mhz', type=float, required=True)
    parser.add_argument('--skip-pc-setup', action='store_true')
    parser.add_argument('--route', type=int, choices=[1, 2], default=1)
    parser.add_argument('--route-maxfan', type=int, choices=range(5, 16))
    parser.add_argument('--sat', choices=['mux', 'all', 'feedback', 'full'])
    parser.add_argument('--lock', action='store_true')
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--probe', action='store_true', help='Allow negative slack for a diagnostic sweep')
    parser.add_argument('--gowin', default=GOWIN)
    args = parser.parse_args()
    if not 16 <= args.mhz <= 25:
        parser.error('Expected a frequency between 16 and 25 MHz')
    if not args.verify_only:
        run(args.reference, args.output, args.mhz, args.skip_pc_setup, args.gowin, args.lock, args.sat,
            args.route, args.route_maxfan)
    verify(args.reference, args.output, args.mhz, args.skip_pc_setup, args.lock, args.probe, args.sat)
