"""Experimental AsicNano PC13 FPGA flow adapted from tansiret's TinyVexRiscv PR #1."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BOARD = ROOT / 'src/board/tangnano4k'
TOP = 'murax_tangnano4k_jtag'
DEVICE = 'GW1NSR-LV4CQN48PC6/I5'
FAMILY = 'GW1NS-4'


def prepare(raw, out):
    out.mkdir(parents=True, exist_ok=False)
    for f in [raw/'MuraxJtag.v', *raw.glob('MuraxJtag.v*.bin'), BOARD/'gw_jtag.v',
              Path(__file__).with_name('oss_mux.v')]:
        shutil.copy2(f, out/f.name)
    shutil.copytree(BOARD/'rtl', out/'rtl')
    # Match the official IRQ-off profile. Do not pass Gowin INS_LOC or
    # port-specific SDC exceptions to a different technology mapper.
    top = out/'rtl/top.v'
    text = top.read_text(encoding='utf-8')
    for old, new in [('    input wire irq_pin,\n', ''), ('.io_gpioA_read(irq_pin)', ".io_gpioA_read(1'b0)")]:
        if text.count(old) != 1:
            raise ValueError('Review IRQ-off board wrapper')
        text = text.replace(old, new)
    top.write_text(text, encoding='utf-8')
    pins = (out/'rtl'/f'{TOP}.cst').read_text().splitlines()
    (out/'board.cst').write_text(''.join(x+'\n' for x in pins if x.startswith('IO_') and 'irq_pin' not in x))


def audit(out):
    cells = json.loads((out/'pnr.json').read_text())['modules']['top']['cells']
    counts = Counter(c['type'] for c in cells.values())
    for kind, expected in dict(GW_JTAG=1, PLLVR=1, SP=6, SDP=2, IBUF=2, OBUF=1).items():
        if counts[kind] != expected:
            raise ValueError(f'Unexpected {kind} count: {counts[kind]}')
    tap = next(c for c in cells.values() if c['type'] == 'GW_JTAG')
    if not tap['attributes']['NEXTPNR_BEL'].endswith('/GW_JTAG'):
        raise ValueError('Unplaced TAP')
    for port in ['tck_o','tdi_o','update_dr_o','shift_dr_capture_dr_o',
                 'enable_er1_o','enable_er2_o','tdo_er1_i','tdo_er2_i']:
        if not tap['connections'].get(port):
            raise ValueError('Disconnected TAP pin: ' + port)
    print('Placed TAP:', tap['attributes']['NEXTPNR_BEL'])
    print('SoC:', dict(counts))
    print('CPU prefix only:', dict(Counter(c['type'] for n,c in cells.items()
                                          if n.startswith('murax.system_cpu.'))))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw', type=Path, help='PC13 no-IRQ Scala RTL directory containing MuraxJtag.v')
    p.add_argument('out', type=Path, help='new output directory')
    p.add_argument('--route', action='store_true', help='run nextpnr and require 27 MHz before packing')
    p.add_argument('--diagnostic', action='store_true', help='pack a timing-failed route, still exit nonzero')
    p.add_argument('--sim', type=Path, metavar='PRIM_SIM', help='Gowin prim_sim.v for optional Icarus regression')
    args = p.parse_args()
    if args.diagnostic and not args.route:
        p.error('--diagnostic requires --route')
    suite = os.getenv('OSS_CAD_SUITE')
    if not suite and os.name == 'nt':
        suite = str(Path(os.environ['LOCALAPPDATA'])/'oss-cad-suite')
    if suite:
        os.environ['PATH'] = os.pathsep.join([str(Path(suite)/s) for s in ('bin','lib')] + [os.environ['PATH']])
    out = args.out.resolve()
    prepare(args.raw.resolve(), out)

    def run(log, *cmd, check=True):
        exe = shutil.which(cmd[0])
        if not exe:
            raise FileNotFoundError(cmd[0])
        with (out/log).open('w') as f:
            rc = subprocess.run([exe, *cmd[1:]], cwd=out, stdout=f, stderr=subprocess.STDOUT).returncode
        if check and rc:
            raise RuntimeError(f'{cmd[0]} failed ({rc}), see {out/log}')
        return rc

    rtl = ['MuraxJtag.v', 'gw_jtag.v', 'rtl/jtag_user1_word_loader_ram.v',
           'rtl/jtag_user1_word_loader_sync_ip.v', 'rtl/top.v']
    run('yosys.log', 'yosys', '-p', 'read_verilog -sv -DOSS_CAD ' + ' '.join(rtl) +
        f'; techmap -map oss_mux.v; synth_gowin -nolutram -nowidelut -top {TOP} -json synth.json; check -assert')
    run('export.log', 'yosys', '-p', 'read_json synth.json; write_verilog -noattr -noexpr gate.v')
    print('Yosys FPGA synthesis complete:', out/'synth.json', out/'gate.v', flush=True)
    if args.sim:
        for name, files in [('stock', rtl), ('oss', ['-DOSS_CAD',*rtl]), ('gate', ['-DGATE','gate.v','gw_jtag.v'])]:
            run(name+'.compile','iverilog','-g2012','-DSYNTHESIS','-s','oss_board_tb','-o',name+'.vvp',
                *files, args.sim.resolve(), ROOT/'tests/asic/oss_board_tb.v')
            run(name+'.log','vvp',name+'.vvp')
            if 'PASS USER1' not in (out/(name+'.log')).read_text():
                raise RuntimeError(f'Incomplete simulation: {name}')
            print(name, 'USER1 and USER2 PASS', flush=True)
    if not args.route:
        return 0
    rc = run('pnr.log','nextpnr-himbaechel','--json','synth.json','--write','pnr.json',
             '--device',DEVICE,'--vopt','family='+FAMILY,'--vopt','cst=board.cst',
             '--freq','27','--report','report.json',check=False)
    log = (out/'pnr.log').read_text(errors='replace')
    errors = [s for s in log.splitlines() if s.startswith('ERROR:')]
    if (rc and not errors) or any(not s.startswith(('ERROR: Max frequency','ERROR: Hold/min time')) for s in errors):
        raise RuntimeError(f'Routing failed, see {out}/pnr.log')
    audit(out)
    clocks = json.loads((out/'report.json').read_text())['fmax']
    print('Clock checks:', clocks, 'errors:', len(errors))
    failed = rc or errors or not clocks or any(c['achieved'] < 27 for c in clocks.values())
    if not failed or args.diagnostic:
        image = 'TIMING_FAILED.fs' if failed else 'AsicNano.fs'
        run('pack.log','gowin_pack','-d',FAMILY,'-o',image,'pnr.json')
        if not (out/image).stat().st_size:
            raise RuntimeError('Empty bitstream')
        print('Packed', image)
    if failed:
        print('FAIL: 27 MHz timing. See', out/'pnr.log')
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
