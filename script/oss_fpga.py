"""Synthesize the generated Tang Nano 4K project with Yosys (TinyVexRiscv PR #1)."""
import argparse
from collections import Counter
import json
import os
import re
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TOP = 'murax_tangnano4k_jtag'
RTL = ['MuraxJtag.v', 'gw_jtag.v', 'rtl/jtag_user1_word_loader_ram.v',
       'rtl/jtag_user1_word_loader_sync_ip.v', 'rtl/top.v']


def audit(path):
    modules = json.loads(path.read_bytes())['modules']
    cells = modules[TOP]['cells']
    counts = Counter(c['type'] for c in cells.values())
    for kind, expected in [('GW_JTAG', 1), ('PLLVR', 1), ('MULTALU36X18', 2)]:
        if counts[kind] != expected:
            raise ValueError(f'Expected {expected} {kind} primitives, found {counts[kind]}')
    if sum(counts[k] for k in ('SP', 'SPX9', 'SDP', 'SDPX9B')) != 8:
        raise ValueError('Unexpected RAM mapping, expected 8 BSRAM primitives')
    tap = next(c for c in cells.values() if c['type'] == 'GW_JTAG')
    for port in ('tck_pad_i', 'tms_pad_i', 'tdi_pad_i', 'tdo_pad_o'):
        if port in modules[TOP]['ports'] or tap['connections'].get(port):
            raise ValueError(f'Dedicated TAP pad routed as GPIO: {port}')
    for port in ('tck_o', 'tdi_o', 'update_dr_o', 'shift_dr_capture_dr_o',
                 'enable_er1_o', 'enable_er2_o', 'tdo_er1_i', 'tdo_er2_i'):
        if not any(isinstance(bit, int) for bit in tap['connections'].get(port, [])):
            raise ValueError(f'Disconnected TAP pin {port}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path, help='generated project directory')
    parser.add_argument('--test', type=Path, metavar='PRIM_SIM',
                        help='simulate existing RTL and netlist with the Gowin GW1N primitive models')
    args = parser.parse_args()
    out = args.build.resolve(strict=True)
    suite = os.getenv('OSS_CAD_SUITE')
    if not suite and os.name == 'nt':
        suite = str(Path(os.environ['LOCALAPPDATA']) / 'oss-cad-suite')
    if suite:
        os.environ['PATH'] = os.pathsep.join([str(Path(suite)/s) for s in ('bin', 'lib')] + [os.environ['PATH']])

    def run(log, *cmd):
        exe = shutil.which(cmd[0])
        if not exe:
            raise FileNotFoundError(f'Cannot find {cmd[0]}. Check OSS_CAD_SUITE or PATH.')
        with (out/log).open('w') as stream:
            rc = subprocess.run([exe, *cmd[1:]], cwd=out, stdout=stream, stderr=subprocess.STDOUT).returncode
        if rc:
            raise RuntimeError(f'{cmd[0]} failed ({rc}), see {out/log}')

    if args.test:
        audit(out/'synth.json')
        # Icarus may never schedule this @* block if the stall input starts
        # and stays low. Evaluate it at time zero in a simulation-only copy.
        source = (out/RTL[0]).read_text(encoding='utf-8')
        source, hits = re.subn(r'always @\(\*\)(?= begin\s+execute_arbitration_haltItself =)',
                               'always_comb', source)
        if hits != 1:
            raise ValueError('Recheck Atto stall initialization for this RTL revision')
        sim = 'MuraxJtag.sim.sv'
        (out/sim).write_text(source, encoding='utf-8')
        print('Atto RTL simulation: always_comb for initial EX stall evaluation', flush=True)
        rtl = [sim, *RTL[1:]]
        for name, files in [('stock', rtl), ('oss', ['-DOSS_CAD', *rtl]),
                            ('gate', ['-DGATE', 'gate.v', 'gw_jtag.v'])]:
            run(name+'.compile', 'iverilog', '-g2012', '-DSYNTHESIS', '-s', 'oss_board_tb',
                '-o', name+'.vvp', *files, args.test.resolve(strict=True), ROOT/'tests/oss_board_tb.v')
            run(name+'.log', 'vvp', name+'.vvp')
            if 'PASS USER1' not in (out/(name+'.log')).read_text(errors='replace'):
                raise RuntimeError(f'Incomplete simulation: {name}')
            print(name, 'PASS', flush=True)
        return

    if any((out/name).exists() for name in ('synth.json', 'gate.v')):
        raise FileExistsError(f'Use a fresh output directory: {out}')
    shutil.copyfile(Path(__file__).with_name('oss_mux.v'), out/'oss_mux.v')
    # The board contains explicit shared wide muxes. Restore their logic so
    # the mapper can freely share inputs while retaining the hard DSP blocks.
    run('yosys.log', 'yosys', '-p', 'read_verilog -sv -DOSS_CAD ' + ' '.join(RTL) +
        f'; techmap -map oss_mux.v; synth_gowin -nolutram -nowidelut -top {TOP}; '
        'check -assert; write_json synth.json; write_verilog -noattr -noexpr gate.v')
    audit(out/'synth.json')
    print('Yosys FPGA synthesis complete:', out/'synth.json', out/'gate.v')


if __name__ == '__main__':
    main()
